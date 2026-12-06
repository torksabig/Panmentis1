import json
import os
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from zoneinfo import ZoneInfo


SOURCES = {
    "deals": "7c57c5ac-29af-4234-bc73-16fa24811c1d",
    "pipelines": "91df9a73-779f-4c52-bdbc-5ff0a750dac5",
    "stages": "79bd4513-9234-4504-866b-8f6fa0cdbfc5",
}
FIELDS = {
    "deals": {"Deal": "title", "Deal status": "status", "Primary owner": "people",
              "Next action": "rich_text", "Next action date": "date", "Company": "relation",
              "Sales pipeline": "relation", "Pipeline stage": "relation"},
    "pipelines": {"Sales pipeline": "title", "Status": "select"},
    "stages": {"Pipeline stage": "title", "Sales pipeline": "relation", "Reporting status": "select"},
}


class CRMError(Exception):
    pass


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, file_pointer, code, message, headers, new_url):
        return None


class NotionReader:
    def __init__(self, token):
        self.token = token
        self.opener = urllib.request.build_opener(NoRedirect())

    def request(self, source_id, payload, deadline):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise CRMError("Refresh exceeded its 90-second limit. Previous snapshot kept.")
        path = "/v1/data_sources/" + source_id + ("/query" if payload is not None else "")
        if payload is not None:
            source_name = next(name for name, identifier in SOURCES.items() if identifier == source_id)
            path += "?" + urllib.parse.urlencode({"filter_properties[]": list(FIELDS[source_name])}, doseq=True)
        request = urllib.request.Request(
            "https://api.notion.com" + path,
            data=json.dumps(payload).encode() if payload is not None else None,
            headers={"Authorization": "Bearer " + self.token, "Notion-Version": "2025-09-03",
                     "Content-Type": "application/json"},
            method="POST" if payload is not None else "GET",
        )
        try:
            with self.opener.open(request, timeout=min(15, remaining)) as response:
                raw = response.read(8 * 1024 * 1024 + 1)
            if len(raw) > 8 * 1024 * 1024:
                raise CRMError("Notion response exceeded the size limit. Previous snapshot kept.")
            return json.loads(raw)
        except urllib.error.HTTPError as error:
            messages = {401: "Notion rejected the dashboard token (401). Replace it locally and restart the app.",
                        403: "The dashboard integration lacks read access to this CRM (403).",
                        404: "CRM data source not found or not shared with the dashboard integration (404).",
                        429: "Notion rate limit reached. Try refreshing later."}
            raise CRMError(messages.get(error.code, "Notion refresh failed. Previous snapshot kept.")) from None
        except (urllib.error.URLError, TimeoutError, OSError, ValueError):
            raise CRMError("Notion could not be read. Check connectivity and try again.") from None


def text_value(property_value):
    return "".join(part.get("plain_text", "") for part in
                   property_value.get(property_value.get("type"), []))


def relations(property_value):
    return [item["id"] for item in property_value.get("relation", [])]


def classify(records, now):
    pipelines = {record["id"]: text_value(record["properties"]["Sales pipeline"])
                 for record in records["pipelines"]}
    stages = {record["id"]: record["properties"] for record in records["stages"]}
    deals = []
    for record in records["deals"]:
        properties = record["properties"]
        status = (properties["Deal status"].get("status") or {}).get("name", "Unknown")
        action = text_value(properties["Next action"]).strip()
        owners = [person.get("name") or "Unnamed owner" for person in properties["Primary owner"].get("people", [])]
        pipeline_ids = relations(properties["Sales pipeline"])
        stage_ids = relations(properties["Pipeline stage"])
        missing = []
        overdue = False
        date_value = (properties["Next action date"].get("date") or {}).get("start")
        closed = status in ("Closed won", "Closed lost")
        if not closed:
            for absent, label in ((not action, "Next action"), (not date_value, "Next action date"),
                                  (not owners, "Owner"), (not pipeline_ids, "Sales pipeline"),
                                  (not stage_ids, "Pipeline stage"),
                                  (not relations(properties["Company"]), "Company")):
                if absent:
                    missing.append(label)
            if status not in ("Open", "On hold"):
                missing.append("Recognized deal status")
            if date_value:
                try:
                    if len(date_value) == 10:
                        overdue = datetime.strptime(date_value, "%Y-%m-%d").date() < now.date()
                    else:
                        due = datetime.fromisoformat(date_value.replace("Z", "+00:00"))
                        if due.tzinfo is None:
                            raise ValueError()
                        overdue = due < now
                except ValueError:
                    missing.append("Valid next action date")
            if len(pipeline_ids) > 1 or any(identifier not in pipelines for identifier in pipeline_ids):
                missing.append("Valid sales pipeline")
            if len(stage_ids) > 1:
                missing.append("Single pipeline stage")
            for stage_id in stage_ids:
                stage = stages.get(stage_id)
                if not stage or relations(stage["Sales pipeline"]) != pipeline_ids:
                    missing.append("Stage / pipeline match")
                elif (stage["Reporting status"].get("select") or {}).get("name") != status:
                    missing.append("Stage / status match")
        deals.append({"id": record["id"], "url": record.get("url", ""),
                      "title": text_value(properties["Deal"]) or "Untitled deal", "status": status,
                      "owners": owners, "next_action": action, "due": date_value,
                      "pipeline": ", ".join(pipelines.get(identifier, "Unknown pipeline") for identifier in pipeline_ids),
                      "stage": ", ".join(text_value(stages[identifier]["Pipeline stage"])
                                         for identifier in stage_ids if identifier in stages),
                      "missing": list(dict.fromkeys(missing)), "overdue": overdue and status == "Open"})
    return deals


class CRM:
    def __init__(self, store, reader=None, token=None):
        self.store = store
        self.token = os.environ.get("NOTION_TOKEN", "") if token is None else token
        self.reader = reader or NotionReader(self.token)
        self.lock = threading.Lock()
        with store.transaction() as connection:
            if store.settings.database_url:
                from company_brain.store import SCHEMA_LOCK_ID

                connection.execute("SELECT pg_advisory_xact_lock(?)", (SCHEMA_LOCK_ID,))
            connection.execute("CREATE TABLE IF NOT EXISTS crm_cache (id INTEGER PRIMARY KEY CHECK(id=1), snapshot TEXT, refreshed_at REAL, attempted_at REAL, error TEXT)")
            connection.execute("INSERT OR IGNORE INTO crm_cache(id) VALUES(1)")

    def state(self):
        with self.store.connection() as connection:
            cache = dict(connection.execute("SELECT * FROM crm_cache WHERE id=1").fetchone())
        snapshot = json.loads(cache["snapshot"]) if cache["snapshot"] else None
        return {"read_only": True, "configured": bool(self.token), "has_snapshot": snapshot is not None,
                "refreshed_at": cache["refreshed_at"], "attempted_at": cache["attempted_at"],
                "error": cache["error"], "stale": snapshot is not None and
                (bool(cache["error"]) or time.time() - cache["refreshed_at"] > 86400),
                "sources": SOURCES, "deals": classify(snapshot, datetime.now(ZoneInfo("Europe/Helsinki")))
                if snapshot is not None else None}

    def read_source(self, name, source_id, deadline):
        time.sleep(0.35)
        schema = self.reader.request(source_id, None, deadline)
        actual = schema.get("properties", {})
        if any(actual.get(field, {}).get("type") != kind for field, kind in FIELDS[name].items()):
            raise CRMError("CRM schema changed: " + name + ". Review the mapping before refreshing.")
        records = []
        cursor = None
        seen_cursors = set()
        for page in range(50):
            if time.monotonic() + 0.35 >= deadline:
                raise CRMError("Refresh exceeded its 90-second limit. Previous snapshot kept.")
            time.sleep(0.35)
            payload = {"page_size": 100}
            if cursor:
                payload["start_cursor"] = cursor
            response = self.reader.request(source_id, payload, deadline)
            if response.get("request_status", {}).get("type") == "incomplete":
                raise CRMError("Notion returned a capped query. Previous snapshot kept.")
            for record in response["results"]:
                properties = record["properties"]
                if any(properties.get(field, {}).get("type") != kind for field, kind in FIELDS[name].items()):
                    raise CRMError("Incomplete CRM properties. Previous snapshot kept.")
                if any(properties[field].get("has_more") for field in FIELDS[name]):
                    raise CRMError("A CRM property is truncated. Previous snapshot kept.")
                records.append({"id": record["id"], "url": record.get("url", ""),
                                "properties": {field: properties[field] for field in FIELDS[name]}})
            if not response["has_more"]:
                return records
            cursor = response.get("next_cursor")
            if not cursor or cursor in seen_cursors:
                raise CRMError("Invalid CRM pagination. Previous snapshot kept.")
            seen_cursors.add(cursor)
        raise CRMError("CRM exceeds the 5,000-record per-source limit. Previous snapshot kept.")

    def refresh(self):
        if not self.lock.acquire(blocking=False):
            return self.state(), 409
        try:
            try:
                if not self.token:
                    raise CRMError("Set NOTION_TOKEN locally with read access to CRM — Databases, then restart the app.")
                deadline = time.monotonic() + 90
                snapshot = {name: self.read_source(name, source_id, deadline) for name, source_id in SOURCES.items()}
                classify(snapshot, datetime.now(ZoneInfo("Europe/Helsinki")))
                if time.monotonic() > deadline:
                    raise CRMError("Refresh exceeded its 90-second limit. Previous snapshot kept.")
                with self.store.transaction() as connection:
                    connection.execute("UPDATE crm_cache SET snapshot=?,refreshed_at=?,attempted_at=?,error=NULL WHERE id=1",
                                       (json.dumps(snapshot), time.time(), time.time()))
                return self.state(), 200
            except (CRMError, KeyError, TypeError, ValueError, AttributeError) as error:
                message = str(error) if isinstance(error, CRMError) else "Invalid CRM response. Previous snapshot kept."
                with self.store.transaction() as connection:
                    connection.execute("UPDATE crm_cache SET attempted_at=?,error=? WHERE id=1", (time.time(), message))
                return self.state(), 503
        finally:
            self.lock.release()
