type JsonRpcResponse<T> = {
  result?: T;
  error?: { message?: string };
};

type McpToolResult = {
  isError?: boolean;
  structuredContent?: unknown;
  content?: Array<{ text?: string; type?: string }>;
};

const MCP_PROTOCOL_VERSION = '2025-03-26';
const MCP_TIMEOUT_MS = 120_000;

const readJsonRpcResponse = async <T>(response: Response): Promise<T | null> => {
  const body = await response.text();

  if (!body.trim()) {
    return null;
  }

  const payload = response.headers.get('content-type')?.includes('text/event-stream')
    ? (() => {
        const events = body
          .split('\n')
          .filter((line) => line.startsWith('data:'))
          .map((line) => line.slice(5).trim())
          .filter(Boolean);

        return events[events.length - 1];
      })()
    : body;

  if (!payload) {
    return null;
  }

  const parsed = JSON.parse(payload) as JsonRpcResponse<T>;

  if (parsed.error) {
    throw new Error(parsed.error.message || 'The MCP server returned an error.');
  }

  return parsed.result ?? null;
};

export const runProspectingMcp = async (request: string): Promise<string> => {
  const endpoint = process.env.PROSPECTING_MCP_URL?.trim();

  if (!endpoint) {
    throw new Error(
      'Prospecting MCP is not connected. Set PROSPECTING_MCP_URL on the Twenty server.',
    );
  }

  const toolName = process.env.PROSPECTING_MCP_TOOL?.trim() || 'prospect_research';
  const apiToken = process.env.PROSPECTING_MCP_TOKEN?.trim();
  const abortController = new AbortController();
  const timeout = setTimeout(() => abortController.abort(), MCP_TIMEOUT_MS);
  let sessionId: string | null = null;
  let initialized = false;
  let nextId = 1;

  const post = async (
    method: string,
    params?: Record<string, unknown>,
    notification = false,
  ): Promise<unknown> => {
    const headers: Record<string, string> = {
      Accept: 'application/json, text/event-stream',
      'Content-Type': 'application/json',
    };

    if (apiToken) {
      headers.Authorization = `Bearer ${apiToken}`;
    }

    if (sessionId) {
      headers['Mcp-Session-Id'] = sessionId;
    }

    if (initialized) {
      headers['MCP-Protocol-Version'] = MCP_PROTOCOL_VERSION;
    }

    const payload = notification
      ? { jsonrpc: '2.0', method, ...(params && { params }) }
      : { jsonrpc: '2.0', id: nextId++, method, ...(params && { params }) };

    const response = await fetch(endpoint, {
      method: 'POST',
      headers,
      body: JSON.stringify(payload),
      signal: abortController.signal,
    });

    if (!response.ok && response.status !== 202) {
      throw new Error(`The MCP server returned HTTP ${response.status}.`);
    }

    sessionId = response.headers.get('mcp-session-id') || sessionId;

    return notification ? null : readJsonRpcResponse(response);
  };

  try {
    await post('initialize', {
      protocolVersion: MCP_PROTOCOL_VERSION,
      capabilities: {},
      clientInfo: { name: 'panmentis-prospecting', version: '0.1.0' },
    });
    initialized = true;
    await post('notifications/initialized', undefined, true);

    const result = (await post('tools/call', {
      name: toolName,
      arguments: { request, limit: 10 },
    })) as McpToolResult | null;

    if (!result || result.isError) {
      throw new Error('The prospecting MCP tool did not return a successful result.');
    }

    const content = result.structuredContent ?? result.content;

    if (!content) {
      throw new Error('The prospecting MCP tool returned no research results.');
    }

    return typeof content === 'string' ? content : JSON.stringify(content);
  } catch (error) {
    if (error instanceof Error && error.name === 'AbortError') {
      throw new Error('The prospecting MCP request timed out after two minutes.');
    }

    throw error;
  } finally {
    clearTimeout(timeout);
  }
};
