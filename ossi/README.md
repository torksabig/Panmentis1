# Ossi CRM

Ossi is the Panmentis sales workspace at `/app/ossi/crm`. The SolidJS frontend follows the Macro-inspired navigation and visual system. Its Flask API provides company, contact, activity, follow-up, pipeline, pilot, import, and report workflows. The API routes currently run inside the workspace's parent `app.py`, so this is a dedicated Ossi page/container build rather than a separately versioned backend repository.

## Local development

Start the API from the workspace root with its localhost-only demo identity:

```sh
OSSI_SEED_DEMO_DATA=true ./.venv/bin/python app.py
```

In another terminal:

```sh
cd ossi
npm ci
npm run dev
```

Open [http://127.0.0.1:5174/app/ossi/crm/](http://127.0.0.1:5174/app/ossi/crm/). The API proxy points to port 5000. The demo identity is only for localhost development.

## Production build

The root Dockerfile builds and type-checks this frontend, then packages the output with the Flask API. Build and run locally with:

```sh
docker build -t ossi-crm:local .
docker run --rm -p 5000:5000 --env-file .env.ossi ossi-crm:local
```

Production requires `OSSI_AUTH_MODE=password`, HTTPS, a strong random `OSSI_SESSION_SECRET`, `OSSI_ALLOW_REMOTE=true`, `OSSI_COOKIE_SECURE=true`, and PostgreSQL through `OSSI_DATABASE_URL`. Copy [../.env.ossi.example](../.env.ossi.example) into a secret manager and provide real values there. Do not commit the populated file.

The first active administrator can be bootstrapped with `OSSI_BOOTSTRAP_ADMIN_EMAIL`, `OSSI_BOOTSTRAP_ADMIN_PASSWORD`, and `OSSI_BOOTSTRAP_ADMIN_NAME`. Because ECS reads these values on task startup, keep the referenced secret available and rotate its password after first sign-in instead of deleting the secret. Administrators can add and deactivate team members through the versioned `/api/ossi/v1/team/members` endpoints. Passwords require at least 12 characters and are stored as PBKDF2-SHA256 hashes. Sessions expire after eight hours, are revalidated against active roster state on each API request, and are invalidated after a password or roster change.

Signed-in users can change their own password from the account header. Ossi verifies the current password, enforces a 12-character minimum, clears the current session, and requires a fresh login.

Remote deployment must put Ossi behind HTTPS and a rate-limiting edge such as AWS WAF. Do not use trusted identity headers directly from browsers. If `OSSI_AUTH_MODE=trusted` is selected instead, only a gateway that strips incoming `X-Ossi-*` values and injects verified identity headers is an acceptable boundary.

## Checks

From the workspace root:

```sh
./.venv/bin/python -m unittest discover -s tests -v
cd ossi && npm run type-check && npm run build
```

Run the local read-only desktop/mobile browser checks from the workspace root with a
test-only Ossi login configured in the environment. The account configuration file under
`web-agent-testers/` contains environment-variable names only and is ignored by Git.

```sh
cd web-agent-testers
OSSI_TEST_EMAIL="$OSSI_TEST_EMAIL" OSSI_TEST_PASSWORD="$OSSI_TEST_PASSWORD" npm test
```

The checks cover the Finnish eight-column company table, search, opening company details,
mobile card layout, and drawer width. They do not create or edit CRM records.

## Company workspace preview

Open /app/ossi/home for personal work or /app/ossi/crm for sales. CRM subpages use URL fragments. Team is under Settings for administrators. Home matches the signed-in display name against the current owner text. Matching names are a convenience filter. The API enforces organization and role access.

From a clean checkout, install requirements.txt in a virtual environment and run npm ci, npm run type-check and npm run build in ossi. Install the web-agent-testers dependencies with npm ci and install Chromium with npx playwright install chromium. Set OSSI_TEST_EMAIL and OSSI_TEST_PASSWORD to disposable test values in both terminals. From the repository root run the following command.

    OSSI_FIXTURE_PORT=5098 python -m web-agent-testers.ux_fixture

From web-agent-testers run BASE_URL=http://127.0.0.1:5098 npm test. Restart the fixture to reset its synthetic SQLite data. The separate ratings test requires its own isolated fixture on 5095 and OSSI_SYNTHETIC=1. For backend tests point OSSI_TEST_POSTGRES_URL at a disposable PostgreSQL 16 database before running python -m unittest discover -s tests -v. Never use a shared database for these checks.
