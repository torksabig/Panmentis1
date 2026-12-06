# Read-only Twenty connector

The Panmentis backend can fetch company records from a Twenty workspace through
Twenty's REST API. It does not write to Twenty, read its database directly, or
copy Twenty source code.

## Configure

Set these values in the Panmentis server's private `.env` or secret manager:

```dotenv
TWENTY_BASE_URL=http://localhost:3001
TWENTY_API_KEY=replace_with_a_read_only_twenty_api_key
```

For a remote workspace, use its HTTPS origin, for example
`https://crm.example.com`. Plain HTTP is accepted only for localhost addresses.
The API key is sent only from the Python server and is never returned by the
endpoint. Do not commit the real key or put it in browser code.

In Twenty, create an API key in **Settings → Developers → API Keys** and assign
a role that can read Companies. Keep the key's permissions limited to the data
the connector needs. Twenty shows a newly created key only once; store it in the
host's secret manager or protected environment file.

## Read companies

Start the Panmentis web app and open:

```text
http://127.0.0.1:5000/api/twenty/companies
```

The endpoint performs paginated `GET /rest/companies` requests and returns only
`id`, `name`, `domainName`, `createdAt`, and `updatedAt`. It reads up to 5,000
companies, 200 per page, with an 8 MiB response limit per page. It does not fetch
people or custom company values, and it has no create, update, or delete route.

## Inspect the Companies layout

Open the Panmentis field viewer:

```text
http://127.0.0.1:5000/twenty/schema
```

Choose English or Suomi in the page header. The viewer reads the workspace's
metadata API and shows the Companies object with field names, localized labels,
types, system/custom status, and select options. The key must be allowed to read
metadata as well as company records. This helps prepare an import mapping; it does
not create fields or records. The read-only JSON endpoint is also available at
`/api/twenty/company-schema?locale=en` or `?locale=fi-FI`.

To grant Company Brain tasks the bounded Twenty name/domain search tool, set
`BRAIN_ALLOWED_TOOLS=calculate,save_document,search_twenty_companies` in the worker
environment. In the AWS stack this tool is added automatically when the optional
Twenty API-key secret is configured, unless `BRAIN_ALLOWED_TOOLS` is explicitly
overridden. The model can ask for a search, but the server performs a read-only
Twenty API request and returns at most five allowlisted company records. It cannot
write to Twenty.

Each read has a 90-second overall limit, a 15-second per-request timeout, and an
8 MiB response limit per page. API and network errors are returned without
including the API key or raw response body.

This connector is read-only and does not provide imports or a full CRM screen.
Local Panmentis mode is loopback-only. The AWS stack defines online access, but has
not been deployed or verified for employee use. See [the workspace plan](open-source-workspace-plan.md)
and [issue #3](https://github.com/torksabig/Panmentis1/issues/3) for its remaining
deployment checks.

Twenty exposes workspace-specific REST and metadata APIs. See its
[API documentation](https://docs.twenty.com/developers/extend/api) for fields,
roles, rate limits, and key management.
