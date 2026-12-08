# Panmentis Prospecting for Twenty

An open-source Twenty app for researching B2B prospects, checking duplicates, and updating Companies and People with sourced decision-maker details.

## How it works

1. A user sends a prospecting request in the Twenty app.
2. The app calls a Streamable HTTP MCP server's `prospect_research` tool.
3. The MCP returns company, contact, phone, and source data.
4. The Twenty agent checks Companies and People for duplicates, then creates or updates records under a restricted role.

The app does not send emails, call prospects, or delete CRM records. The MCP result is treated as untrusted evidence, and missing facts must not be guessed.

## Configure the MCP connection

See [MCP_SETUP.md](MCP_SETUP.md) for the endpoint and tool contract. The Twenty backend needs these server-side environment variables:

- `PROSPECTING_MCP_URL` — reachable Streamable HTTP endpoint
- `PROSPECTING_MCP_TOKEN` — optional bearer token
- `PROSPECTING_MCP_TOOL` — optional tool name; defaults to `prospect_research`

The Kimi MCP tools available inside Codex are not automatically reachable from the Twenty backend. They must be exposed through an authenticated HTTP MCP endpoint that can provide prospect research.

OpenRouter is configured separately under **Twenty → Settings → Admin Panel → AI → Custom Providers**. Do not put model or MCP secrets in this repository. OpenRouter model calls must be verified in the target workspace before relying on them.

## Develop and publish

Install dependencies with Yarn 4, then use the Twenty CLI to authenticate to a workspace and apply the app. Follow [SETUP.md](SETUP.md) for local setup and [Twenty's app documentation](https://docs.twenty.com/developers/extend/apps/getting-started/quick-start) for the CLI workflow.

The app uses Twenty SDK 2.67.0. Build and type-check it before applying it to a workspace.
