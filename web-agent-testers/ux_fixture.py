"""Run from the repo root using python -m web-agent-testers.ux_fixture."""
import os
import secrets
import tempfile

with tempfile.TemporaryDirectory() as directory:
    for key in ("OSSI_DATABASE_URL", "OSSI_DB_HOST"):
        os.environ[key] = ""
    os.environ.update(BRAIN_DATABASE=f"{directory}/ux.sqlite3", OSSI_AUTH_MODE="password",
                      OSSI_SESSION_SECRET=secrets.token_hex(32), OSSI_COOKIE_SECURE="false",
                      OSSI_ALLOW_REMOTE="false", OSSI_ORGANIZATION_ID="panmentis",
                      OSSI_BOOTSTRAP_ADMIN_EMAIL=os.environ["OSSI_TEST_EMAIL"],
                      OSSI_BOOTSTRAP_ADMIN_PASSWORD=os.environ["OSSI_TEST_PASSWORD"])
    from app import app
    repo = app.extensions["ossi_customer_repository"]
    org = "panmentis"
    repo.create_customer(dict(name="Marioff Corporation Oy", contact="Juha Kuivalainen"), org)
    cid = repo.create_customer(dict(name="Example Oy", owner="Ossi Administrator", phone="+3580000000", contact="Alex Example"), org)
    repo.create_contact(cid, dict(name="Sam Sample", email="sam@example.test"), org)
    for title, due in [("Early", "2024-01-02"), ("Later", "2032-01-02")]:
        repo.create_follow_up(cid, dict(title=title, due_date=due, owner="Ossi Administrator" if title=="Early" else "Test"), org)
    for outcome in ["Vastasi", "Ei vastausta"]:
        repo.add_activity(cid, dict(type="call", summary=outcome, stage=outcome), org)
    app.run(host="127.0.0.1", port=int(os.getenv("OSSI_FIXTURE_PORT","5097")))
