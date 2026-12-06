"""Read-only client for a self-hosted or hosted Twenty workspace."""

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request


MAX_RESPONSE_BYTES = 8 * 1024 * 1024
MAX_COMPANIES = 5000
MAX_READ_SECONDS = 90
PAGE_SIZE = 200
COMPANY_FIELDS = ("id", "name", "domainName", "createdAt", "updatedAt")


class TwentyError(Exception):
    """Safe-to-display errors from the Twenty API connector."""


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, file_pointer, code, message, headers, new_url):
        return None


class TwentyReader:
    def __init__(self, base_url, api_key, opener=None):
        self.base_url = self._validate_base_url(base_url)
        self.api_key = api_key
        self.opener = opener or urllib.request.build_opener(NoRedirect())

    @staticmethod
    def _validate_base_url(value):
        if not isinstance(value, str) or not value.strip():
            raise TwentyError("TWENTY_BASE_URL must be configured.")
        if any(character.isspace() or ord(character) < 0x20 for character in value):
            raise TwentyError("TWENTY_BASE_URL contains invalid whitespace.")
        try:
            parsed = urllib.parse.urlsplit(value.strip())
            _ = parsed.port  # Force validation of malformed port numbers.
        except ValueError:
            raise TwentyError("TWENTY_BASE_URL is not a valid URL.") from None
        if (parsed.scheme not in ("http", "https") or not parsed.hostname
                or parsed.username or parsed.password or parsed.query or parsed.fragment):
            raise TwentyError("TWENTY_BASE_URL must be an HTTP(S) origin with an optional path prefix.")
        if parsed.scheme == "http" and parsed.hostname.lower() not in ("localhost", "127.0.0.1", "::1"):
            raise TwentyError("Use HTTPS for a remote Twenty workspace; plain HTTP is allowed only on localhost.")
        return value.strip().rstrip("/")

    @classmethod
    def from_env(cls):
        base_url = os.getenv("TWENTY_BASE_URL", "http://localhost:3001").strip()
        api_key = os.getenv("TWENTY_API_KEY", "").strip()
        if not api_key:
            raise TwentyError("Set TWENTY_API_KEY in the server's private environment to enable Twenty reads.")
        if not api_key.isascii() or any(not character.isprintable() or character.isspace()
                                        for character in api_key):
            raise TwentyError("TWENTY_API_KEY contains invalid characters.")
        return cls(base_url, api_key)

    def _get_page(self, path, query, cursor, deadline, accept_language=None):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TwentyError(f"Twenty read exceeded its {MAX_READ_SECONDS}-second limit.")
        query = {**query, "limit": str(PAGE_SIZE)}
        if cursor:
            query["starting_after"] = cursor
        url = self.base_url + path + "?" + urllib.parse.urlencode(query)
        headers = {"Authorization": "Bearer " + self.api_key, "Accept": "application/json"}
        if accept_language:
            headers["Accept-Language"] = accept_language
        request = urllib.request.Request(url, headers=headers, method="GET")
        try:
            with self.opener.open(request, timeout=min(15, remaining)) as response:
                raw = response.read(MAX_RESPONSE_BYTES + 1)
            if len(raw) > MAX_RESPONSE_BYTES:
                raise TwentyError("Twenty response exceeded the size limit.")
            payload = json.loads(raw)
        except urllib.error.HTTPError as error:
            messages = {
                401: "Twenty rejected the API key. Check it in the server environment.",
                403: "The Twenty API key's role cannot read the requested records or metadata.",
                404: "The Twenty REST API endpoint was not found. Check TWENTY_BASE_URL.",
                429: "Twenty rate limit reached. Try refreshing later.",
            }
            raise TwentyError(messages.get(error.code, f"Twenty API request failed ({error.code}).")) from None
        except (urllib.error.URLError, TimeoutError, OSError):
            raise TwentyError("Could not reach the configured Twenty workspace.") from None
        except (json.JSONDecodeError, UnicodeDecodeError):
            raise TwentyError("Twenty returned an invalid JSON response.") from None

        if not isinstance(payload, dict):
            raise TwentyError("Twenty returned an unexpected API response.")
        data = payload.get("data")
        if isinstance(data, dict):
            data = data.get("objects", data.get("companies"))
        if not isinstance(data, list):
            raise TwentyError("Twenty returned an unexpected list response.")
        page_info = payload.get("pageInfo")
        if not isinstance(page_info, dict) or type(page_info.get("hasNextPage")) is not bool:
            raise TwentyError("Twenty returned invalid pagination metadata.")
        end_cursor = page_info.get("endCursor")
        if page_info["hasNextPage"] and (not isinstance(end_cursor, str) or not end_cursor):
            raise TwentyError("Twenty returned an invalid page cursor.")
        if any(not isinstance(item, dict) for item in data):
            raise TwentyError("Twenty returned an invalid record.")
        return data, page_info["hasNextPage"], end_cursor

    def list_companies(self):
        companies = []
        cursor = None
        seen_cursors = set()
        deadline = time.monotonic() + MAX_READ_SECONDS
        while True:
            page, has_next_page, end_cursor = self._get_page(
                "/rest/companies", {"fields": ",".join(COMPANY_FIELDS)}, cursor, deadline)
            companies.extend({field: item.get(field) for field in COMPANY_FIELDS if field in item}
                             for item in page)
            if len(companies) > MAX_COMPANIES:
                raise TwentyError(f"Twenty workspace exceeds the {MAX_COMPANIES:,}-company read limit.")
            if not has_next_page:
                return companies
            if end_cursor in seen_cursors:
                raise TwentyError("Twenty returned a repeated page cursor.")
            seen_cursors.add(end_cursor)
            cursor = end_cursor

    def get_company_schema(self, locale="en"):
        if locale not in ("en", "fi-FI"):
            raise TwentyError("Twenty schema locale must be en or fi-FI.")
        objects = []
        cursor = None
        seen_cursors = set()
        deadline = time.monotonic() + MAX_READ_SECONDS
        while True:
            page, has_next_page, end_cursor = self._get_page(
                "/rest/metadata/objects", {}, cursor, deadline, locale)
            objects.extend(page)
            if len(objects) > 1000:
                raise TwentyError("Twenty workspace metadata exceeds the 1,000-object read limit.")
            if not has_next_page:
                break
            if end_cursor in seen_cursors:
                raise TwentyError("Twenty returned a repeated metadata cursor.")
            seen_cursors.add(end_cursor)
            cursor = end_cursor

        matches = [item for item in objects
                   if (isinstance(item.get("nameSingular"), str)
                       and item["nameSingular"].casefold() == "company")
                   or (isinstance(item.get("namePlural"), str)
                       and item["namePlural"].casefold() == "companies")]
        if len(matches) != 1:
            raise TwentyError("Twenty Companies object metadata was not found or was ambiguous.")
        company = matches[0]
        fields = company.get("fields")
        if not isinstance(fields, list):
            raise TwentyError("Twenty returned invalid Companies field metadata.")
        if any(not isinstance(field, dict) for field in fields):
            raise TwentyError("Twenty returned an invalid Companies field entry.")
        allowed_field_keys = ("id", "name", "label", "type", "description", "isSystem",
                              "isActive", "isNullable", "isUnique", "isSearchable",
                              "isUIEditable", "options")
        safe_fields = [{key: field[key] for key in allowed_field_keys if key in field}
                       for field in fields]
        allowed_object_keys = ("id", "nameSingular", "namePlural", "labelSingular", "labelPlural")
        return {**{key: company[key] for key in allowed_object_keys if key in company},
                "fields": safe_fields}
