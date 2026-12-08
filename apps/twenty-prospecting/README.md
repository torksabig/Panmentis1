# Panmentis Prospecting for Twenty

This Twenty app adds a prospecting agent to the workspace AI area. It uses
Twenty's own agent runtime and live web-search capability, checks existing
Companies and People records for duplicates, and can create or update only
those two object types. The app cannot delete CRM records or send messages.

## Search configuration

The app asks Twenty's configured AI model for web search. Select a model that
supports web search in **Settings → AI → Models**. The internal Kimi MCP route
available to Panmentis currently provides model inference but no live web-search
tool, so it cannot by itself verify current prospect data. The app does not send
prospect data to a separate search vendor.

## Develop locally

```bash
yarn install
twenty auth login --url http://localhost:3001 --name local
twenty remote use local
twenty app dev
```

The CLI will sync the app into the signed-in workspace. In Twenty, open **AI**
and select **Panmentis Prospecting Agent**. Ask it to prospect a segment. Verified results are saved to Companies during
that run; ask for preview only to skip writes. The workspace must already have
the Companies text fields **Toimiala selitettynä** and **Soittosyy**, and the
**Lead notes** field. Show those first two fields in your Companies view. The
agent leaves unverified and ambiguous candidates out of CRM. It adds or updates
People only when explicitly requested. GitHub does not deploy this app to a
local Twenty instance or automatically trigger it from the separate Codex agent.

The role is limited to reading, creating, and updating Companies and People.
It has no delete permission. The agent does not send emails or contact prospects.
