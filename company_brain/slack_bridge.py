"""Small, auditable Slack Events API pilot.

The bridge intentionally does not perform arbitrary AI work. It authenticates
Slack, filters approved channels, deduplicates event deliveries, and records a
structured action. A separate worker or an explicitly enabled Slack reply can
be added after this path is verified.
"""

import hashlib
import hmac
import json
import os
import re
import time
import urllib.error
import urllib.request
import uuid

from flask import Flask, jsonify, request

from company_brain.config import Settings
from company_brain.store import Store


def _allowed_channels():
    return {value.strip() for value in os.getenv("SLACK_ALLOWED_CHANNEL_IDS", "").split(",") if value.strip()}


def verify_signature(body, timestamp, signature, secret, now=None):
    if not timestamp or not signature or not secret:
        return False
    try:
        timestamp_int = int(timestamp)
    except (TypeError, ValueError):
        return False
    current = int(time.time() if now is None else now)
    if abs(current - timestamp_int) > 300:
        return False
    basestring = f"v0:{timestamp}:{body}".encode("utf-8")
    expected = "v0=" + hmac.new(secret.encode("utf-8"), basestring, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature)


def _field(text, name):
    match = re.search(rf"(?:^|\s){re.escape(name)}\s*:\s*([^\n]+)", text, re.IGNORECASE)
    return match.group(1).strip() if match else None


def parse_action(text):
    action = _field(text, "action")
    if not action:
        # App mentions without the structured action fields are still valid
        # requests. Store the natural-language request for Kimi to interpret.
        action = re.sub(r"<@[^>]+>", "", text).strip()
    if not action:
        return None
    return {
        "action": action[:2000],
        "owner": _field(text, "owner"),
        "due_date": _field(text, "due"),
    }


def _source_url(team_id, channel_id, message_ts):
    if not team_id or not channel_id or not message_ts:
        return None
    return f"https://app.slack.com/client/{team_id}/{channel_id}/p{message_ts.replace('.', '')}"


def _reply(channel_id, thread_ts, text):
    token = os.getenv("SLACK_BOT_TOKEN")
    if os.getenv("SLACK_SEND_REPLIES", "0") != "1" or not token:
        return {"sent": False, "reason": "reply_disabled_or_token_missing"}
    payload = json.dumps({"channel": channel_id, "thread_ts": thread_ts, "text": text}).encode("utf-8")
    request_ = urllib.request.Request(
        "https://slack.com/api/chat.postMessage", data=payload,
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request_, timeout=10) as response:
            result = json.loads(response.read().decode("utf-8"))
        if not result.get("ok"):
            raise RuntimeError(result.get("error", "Slack reply failed"))
        return {"sent": True}
    except (urllib.error.URLError, ValueError, RuntimeError) as error:
        return {"sent": False, "reason": str(error)[:300]}


def create_slack_app(settings=None):
    application = Flask(__name__)
    store = Store(settings or Settings.from_env())

    @application.get("/health/slack")
    def health():
        return jsonify({
            "ok": True,
            "allowed_channels_configured": bool(_allowed_channels()),
            "replies_enabled": os.getenv("SLACK_SEND_REPLIES", "0") == "1",
        })

    @application.post("/slack/events")
    def events():
        body = request.get_data(as_text=True)
        if not verify_signature(body, request.headers.get("X-Slack-Request-Timestamp"),
                                request.headers.get("X-Slack-Signature"),
                                os.getenv("SLACK_SIGNING_SECRET", "")):
            return jsonify({"error": "invalid Slack signature"}), 401
        payload = request.get_json(silent=True) or {}
        if payload.get("type") == "url_verification":
            return jsonify({"challenge": payload.get("challenge", "")})
        if payload.get("type") != "event_callback":
            return jsonify({"ok": True, "ignored": True})

        event = payload.get("event") or {}
        event_id = payload.get("event_id")
        if not event_id:
            return jsonify({"error": "event_id is required"}), 400
        if event.get("bot_id") or event.get("subtype") == "bot_message":
            return jsonify({"ok": True, "ignored": "bot_event"})
        channel_id = event.get("channel")
        if _allowed_channels() and channel_id not in _allowed_channels():
            return jsonify({"ok": True, "ignored": "channel_not_allowed"})
        text = event.get("text", "")
        parsed = parse_action(text)
        now = time.time()
        with store.transaction() as connection:
            existing = connection.execute("SELECT status FROM slack_events WHERE event_id=?", (event_id,)).fetchone()
            if existing:
                return jsonify({"ok": True, "duplicate": True, "status": existing["status"]})
            connection.execute(
                "INSERT INTO slack_events(event_id,event_type,channel_id,user_id,message_ts,payload,status,received_at) "
                "VALUES(?,?,?,?,?,?,?,?)",
                (event_id, event.get("type", "unknown"), channel_id, event.get("user"), event.get("ts"), body, "received", now),
            )
            if parsed:
                action_id = str(uuid.uuid4())
                connection.execute(
                    "INSERT INTO slack_actions(id,event_id,channel_id,message_ts,source_url,action,owner,due_date,status,created_at,updated_at) "
                    "VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                    (action_id, event_id, channel_id, event.get("ts"),
                     _source_url(payload.get("team_id"), channel_id, event.get("ts")),
                     parsed["action"], parsed["owner"], parsed["due_date"], "queued", now, now),
                )
            connection.execute("UPDATE slack_events SET status='processed',processed_at=? WHERE event_id=?", (now, event_id))
        reply = None
        if parsed and event.get("type") in {"app_mention", "message"}:
            reply = _reply(channel_id, event.get("thread_ts") or event.get("ts"),
                           "Got it — I’m working on that and will reply in this thread.")
        return jsonify({"ok": True, "action_recorded": bool(parsed), "acknowledged": bool(reply and reply.get("sent")), "reply": reply})

    return application


app = create_slack_app()


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.getenv("SLACK_BRIDGE_PORT", "5051")))
