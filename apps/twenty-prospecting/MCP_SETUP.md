# Prospecting MCP connection

The Twenty app sends the prospect request to an MCP server over Streamable HTTP. The MCP server performs the research and returns evidence; the Twenty agent then checks for duplicates and writes approved facts to Companies and People.

Configure these values in the Twenty server environment:

- `PROSPECTING_MCP_URL`: Streamable HTTP MCP endpoint reachable by the Twenty backend.
- `PROSPECTING_MCP_TOKEN`: optional bearer token for that endpoint.
- `PROSPECTING_MCP_TOOL`: optional tool name; defaults to `prospect_research`.

The selected MCP tool must accept `{ "request": "...", "limit": 10 }`. It should return structured content, or text containing the research results. Include a source URL for every company and person, distinguish direct phone numbers from switchboard numbers, and never invent missing details. The app limits each request to ten companies.

The internal Kimi MCP currently available to Codex is not itself a network endpoint for the Twenty server. It must be exposed through an authenticated Streamable HTTP MCP endpoint, and that endpoint must provide the `prospect_research` tool (or a compatible tool configured with `PROSPECTING_MCP_TOOL`).

OpenRouter's model/API key is configured separately under **Settings → Admin Panel → AI → Custom Providers**. Keep provider keys in Twenty's secured settings or server secrets; do not put them in this project or commit them.
