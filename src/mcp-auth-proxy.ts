/**
 * Authenticated MCP Proxy for NanoClaw v2.
 *
 * Sits in front of supergateway (bound to loopback) and enforces:
 *   1. Per-container Bearer token authentication
 *   2. Per-container tool-level access control (tools/call requests)
 *
 * Containers get a random token at spawn time, registered here with their
 * allowedMcpTools list.  Unauthenticated or unauthorized requests are rejected
 * at the network level — defense-in-depth on top of the SDK's disallowedTools.
 */
import http from 'http';
import crypto from 'crypto';
import fs from 'fs';
import path from 'path';

import { log } from './log.js';
import {
  getRunningServerNames,
  getServerUpstreamPort as getRegistryPort,
  isServerAlive,
  restartServer,
  stopServer,
} from './mcp-registry.js';

// Upper bound on a proxied MCP request body. Tool-call args are small; this is
// a DoS backstop so a prompt-injected agent can't exhaust host memory by
// streaming an unbounded body at the proxy. Generous enough not to clip a
// legitimate large tool-call payload.
const MAX_MCP_BODY_BYTES = 32 * 1024 * 1024;

// ── Token registry ──────────────────────────────────────────────────────────

interface TokenEntry {
  groupFolder: string;
  /** Scoped MCP tool names: <server>__<tool> (not raw tool names). */
  allowedTools: Set<string>;
  /**
   * Runtime container name the token was minted for (`nc-<slug>-<folder>-…`).
   * Lets `retainContainerTokens` drop tokens of containers that died while no
   * host was running. Undefined for tokens minted by older hosts.
   */
  containerName?: string;
}

// ── Management token (host-only, never given to containers) ────────────────
let managementToken: string = '';

/** Get the management token for host-side callers (dashboard, CLI). */
export function getMcpManagementToken(): string {
  return managementToken;
}

const tokens = new Map<string, TokenEntry>();

// ── Container-token persistence ─────────────────────────────────────────────
//
// The registry used to live only in this Map. That was fine while a host
// restart killed every container (KillMode=control-group): each respawn minted
// a fresh token. With KillMode=process + `adoptRunningSessions`, a container
// SURVIVES the restart and keeps presenting the token it was spawned with —
// which the new host had never seen, so every proxied external-MCP call from a
// survivor answered 401 until its natural respawn. The Map is therefore
// mirrored to a 0600 file under data/ and reloaded on first use; adoption then
// prunes the tokens of containers that did not survive (`retainContainerTokens`).
//
// Persistence is OFF until `configureContainerTokenStore` names a file — unit
// tests and ad-hoc callers keep the pure in-memory behaviour.
let containerTokensPath: string | null = null;
let containerTokensLoaded = false;

interface PersistedTokenFile {
  version: 1;
  tokens: Record<string, { groupFolder: string; allowedTools: string[]; containerName?: string }>;
}

/**
 * Enable (path) or disable (null) mirroring of the container-token registry to
 * disk. Call once at host startup, BEFORE `adoptRunningSessions`, so adopted
 * containers' tokens are back in the registry when their first call arrives.
 */
export function configureContainerTokenStore(opts: { path: string | null }): void {
  containerTokensPath = opts.path;
  containerTokensLoaded = false;
}

function ensureContainerTokensLoaded(): void {
  if (containerTokensLoaded || !containerTokensPath) return;
  containerTokensLoaded = true;
  let raw: string;
  try {
    raw = fs.readFileSync(containerTokensPath, 'utf8');
  } catch (err) {
    if ((err as NodeJS.ErrnoException).code !== 'ENOENT') {
      log.warn('Failed to read persisted MCP container tokens — starting empty', { err });
    }
    return;
  }
  try {
    const parsed = JSON.parse(raw) as Partial<PersistedTokenFile>;
    if (parsed.version !== 1 || !parsed.tokens || typeof parsed.tokens !== 'object') {
      log.warn('Persisted MCP container tokens have an unknown shape — starting empty');
      return;
    }
    let n = 0;
    for (const [token, entry] of Object.entries(parsed.tokens)) {
      if (typeof token !== 'string' || token.length < 32 || !entry || typeof entry.groupFolder !== 'string') continue;
      tokens.set(token, {
        groupFolder: entry.groupFolder,
        allowedTools: new Set(
          Array.isArray(entry.allowedTools) ? entry.allowedTools.filter((t) => typeof t === 'string') : [],
        ),
        containerName: typeof entry.containerName === 'string' ? entry.containerName : undefined,
      });
      n++;
    }
    if (n > 0) log.info('Restored MCP container tokens from disk', { count: n });
  } catch (err) {
    log.warn('Failed to parse persisted MCP container tokens — starting empty', { err });
  }
}

function persistContainerTokens(): void {
  if (!containerTokensPath) return;
  const out: PersistedTokenFile = { version: 1, tokens: {} };
  for (const [token, entry] of tokens) {
    out.tokens[token] = {
      groupFolder: entry.groupFolder,
      allowedTools: [...entry.allowedTools],
      ...(entry.containerName ? { containerName: entry.containerName } : {}),
    };
  }
  const tmp = `${containerTokensPath}.${process.pid}.tmp`;
  try {
    fs.mkdirSync(path.dirname(containerTokensPath), { recursive: true });
    fs.writeFileSync(tmp, JSON.stringify(out), { mode: 0o600 });
    fs.renameSync(tmp, containerTokensPath);
  } catch (err) {
    log.warn('Failed to persist MCP container tokens', { err });
    try {
      fs.unlinkSync(tmp);
    } catch {
      /* ignore */
    }
  }
}

/**
 * Register a per-container token.  Called from container-runner before spawn.
 * Returns the generated bearer token. `containerName` ties the token to the
 * runtime container so a later `retainContainerTokens` can prune it once that
 * container is known to be gone.
 */
export function registerContainerToken(groupFolder: string, allowedMcpTools: string[], containerName?: string): string {
  ensureContainerTokensLoaded();
  const token = crypto.randomBytes(32).toString('hex');
  // Keep server-scoped names: mcp__<server>__<tool> → <server>__<tool>
  const scopedNames = allowedMcpTools
    .filter((t) => t.startsWith('mcp__') && !t.startsWith('mcp__nanoclaw__'))
    .map((t) => {
      const parts = t.split('__');
      return parts.slice(1).join('__');
    });
  tokens.set(token, { groupFolder, allowedTools: new Set(scopedNames), ...(containerName ? { containerName } : {}) });
  persistContainerTokens();
  return token;
}

/** Remove a token when the container exits. */
export function revokeContainerToken(token: string): void {
  ensureContainerTokensLoaded();
  if (tokens.delete(token)) persistContainerTokens();
}

/**
 * Drop every token whose container is not in `liveContainerNames`. Called from
 * `adoptRunningSessions` once the set of survivors is known: at that point no
 * container has been spawned by this host yet, so anything neither adopted
 * nor awaiting a deferred adoption is dead and its token must not stay valid. Tokens without a container name
 * (minted by an older host) are left alone. Returns the number pruned.
 */
export function retainContainerTokens(liveContainerNames: ReadonlySet<string>): number {
  ensureContainerTokensLoaded();
  let pruned = 0;
  for (const [token, entry] of tokens) {
    if (entry.containerName && !liveContainerNames.has(entry.containerName)) {
      tokens.delete(token);
      pruned++;
    }
  }
  if (pruned > 0) persistContainerTokens();
  return pruned;
}

/** True when `token` is a live container token (diagnostics + tests). */
export function hasContainerToken(token: string): boolean {
  ensureContainerTokensLoaded();
  return tokens.has(token);
}

/** Test hook: forget the in-memory registry so the next call reloads from disk. */
export function _resetContainerTokenRegistryForTests(): void {
  tokens.clear();
  containerTokensLoaded = false;
}

/**
 * Re-scope every live token belonging to a group, without respawning it.
 *
 * `registerContainerToken` snapshots the allow-list into the token at spawn, so
 * editing `agent_groups.allowed_mcp_tools` alone changes nothing for a container
 * that is already running — the operator would have to restart it, killing work
 * in flight. This applies the new list to the running container immediately.
 *
 * Returns the number of tokens re-scoped (0 if the group has none live).
 */
export function updateContainerTokenScope(groupFolder: string, allowedMcpTools: string[]): number {
  const scopedNames = allowedMcpTools
    .filter((t) => t.startsWith('mcp__') && !t.startsWith('mcp__nanoclaw__'))
    .map((t) => t.split('__').slice(1).join('__'));
  ensureContainerTokensLoaded();
  let n = 0;
  for (const entry of tokens.values()) {
    if (entry.groupFolder !== groupFolder) continue;
    // Mutate in place: the container holds the bearer token itself, so the token
    // string must not change — only what it authorises.
    entry.allowedTools = new Set(scopedNames);
    n++;
  }
  if (n > 0) persistContainerTokens();
  return n;
}

// ── Tool discovery ──────────────────────────────────────────────────────────

/** Cached tool inventories per MCP server, keyed by server name. */
const discoveredTools: Record<string, string[]> = {};

/**
 * MCP tool annotations captured during discovery. Per the MCP spec, tools
 * may declare `annotations` with hint fields (`openWorldHint`,
 * `readOnlyHint`, `destructiveHint`) that classify the tool's behavior.
 *
 * Keyed by server name, then by raw tool name (no `mcp__<server>__` prefix).
 * Only tools whose tools/list response includes an `annotations` object get
 * an entry — absent annotations produce no entry (we don't fabricate
 * defaults; that would be indistinguishable from an explicit false value).
 */
export interface ToolAnnotations {
  openWorldHint?: boolean;
  readOnlyHint?: boolean;
  destructiveHint?: boolean;
}
const discoveredAnnotations: Record<string, Record<string, ToolAnnotations>> = {};

/**
 * Pure helper: pick just the three annotation fields we care about from a
 * raw MCP tool entry. Exported for testing — the parse loop in
 * discoverTools() uses it too, so both paths share one contract.
 *
 * Returns null when the tool has no `annotations` object (so callers can
 * skip caching an entry rather than cache an empty object).
 */
export function parseToolAnnotations(tool: { annotations?: unknown }): ToolAnnotations | null {
  const raw = tool.annotations;
  if (!raw || typeof raw !== 'object') return null;
  const src = raw as Record<string, unknown>;
  const out: ToolAnnotations = {};
  if (typeof src.openWorldHint === 'boolean') out.openWorldHint = src.openWorldHint;
  if (typeof src.readOnlyHint === 'boolean') out.readOnlyHint = src.readOnlyHint;
  if (typeof src.destructiveHint === 'boolean') out.destructiveHint = src.destructiveHint;
  // Only return a record if at least one field was present.
  if (Object.keys(out).length === 0) return null;
  return out;
}

/**
 * Discover tools from an MCP server via JSON-RPC tools/list.
 * Called once after supergateway starts.  Results are cached.
 */
export async function discoverTools(serverName: string, upstreamPort: number): Promise<string[]> {
  const mcpRequest = (body: string, sessionId?: string): Promise<{ raw: string; sessionId?: string }> =>
    new Promise((resolve, reject) => {
      const headers: Record<string, string> = {
        'Content-Type': 'application/json',
        Accept: 'application/json, text/event-stream',
      };
      if (sessionId) headers['Mcp-Session-Id'] = sessionId;

      const req = http.request(
        { hostname: '127.0.0.1', port: upstreamPort, path: '/mcp', method: 'POST', headers },
        (res) => {
          const sid = res.headers['mcp-session-id'] as string | undefined;
          const chunks: Buffer[] = [];
          res.on('data', (c: Buffer) => chunks.push(c));
          res.on('end', () => resolve({ raw: Buffer.concat(chunks).toString(), sessionId: sid }));
        },
      );
      req.on('error', reject);
      req.write(body);
      req.end();
    });

  const parseSSE = (raw: string): Record<string, unknown> => {
    const dataLines = raw.split('\n').filter((l) => l.startsWith('data: '));
    const jsonStr = dataLines.length > 0 ? dataLines[dataLines.length - 1].slice(6) : raw;
    return JSON.parse(jsonStr);
  };

  try {
    // Step 1: initialize — required by streamable HTTP transport
    const initBody = JSON.stringify({
      jsonrpc: '2.0',
      id: 1,
      method: 'initialize',
      params: {
        protocolVersion: '2024-11-05',
        capabilities: {},
        clientInfo: { name: 'nanoclaw-discovery', version: '1.0' },
      },
    });
    const initRes = await mcpRequest(initBody);
    const sid = initRes.sessionId;

    // Step 2: tools/list using the session
    const listBody = JSON.stringify({ jsonrpc: '2.0', id: 2, method: 'tools/list' });
    const listRes = await mcpRequest(listBody, sid);
    const parsed = parseSSE(listRes.raw) as {
      result?: { tools?: { name: string; annotations?: unknown }[] };
    };

    if (parsed.result?.tools) {
      const toolNames = parsed.result.tools.map((t) => t.name);
      discoveredTools[serverName] = toolNames;

      // Capture annotations per tool (only when present). Keep per-server
      // to match the discoveredTools cache shape — flattening happens in
      // getDiscoveredToolAnnotations().
      const annoMap: Record<string, ToolAnnotations> = {};
      for (const tool of parsed.result.tools) {
        const parsedAnno = parseToolAnnotations(tool);
        if (parsedAnno) annoMap[tool.name] = parsedAnno;
      }
      if (Object.keys(annoMap).length > 0) {
        discoveredAnnotations[serverName] = annoMap;
      } else {
        // Clear any stale annotations from a previous discovery run.
        delete discoveredAnnotations[serverName];
      }

      log.info('MCP tool discovery complete', {
        server: serverName,
        count: toolNames.length,
        annotated: Object.keys(annoMap).length,
      });
      return toolNames;
    }
  } catch (err) {
    log.warn('MCP tool discovery failed', { server: serverName, err: String(err) });
  }

  log.warn('MCP tool discovery: no tools returned', { server: serverName });
  return [];
}

/**
 * Get the full discovered tool inventory for all MCP servers.
 * Returns tools in SDK-prefixed format: mcp__<server>__<tool>.
 * Only returns servers whose tools have been discovered (cleared on stop).
 */
export function getDiscoveredToolInventory(): Record<string, string[]> {
  const result: Record<string, string[]> = {};
  for (const [server, tools] of Object.entries(discoveredTools)) {
    result[server] = tools.map((t) => `mcp__${server}__${t}`);
  }
  return result;
}

/**
 * Flattened map of all discovered tool annotations, keyed by the same
 * `mcp__<server>__<tool>` prefix scheme used by getDiscoveredToolInventory().
 * Tools without annotations are absent from this map. Reserved for any
 * future gate that wants to filter on `openWorldHint`; the legacy
 * resolveCritiqueGatedTools / CRITIQUE_GATED_TOOLS path was removed when
 * critique enforcement moved to delivery-marker gating.
 */
export function getDiscoveredToolAnnotations(): Record<string, ToolAnnotations> {
  const result: Record<string, ToolAnnotations> = {};
  for (const [server, toolMap] of Object.entries(discoveredAnnotations)) {
    for (const [toolName, anno] of Object.entries(toolMap)) {
      result[`mcp__${server}__${toolName}`] = anno;
    }
  }
  return result;
}

/** Clear cached tool inventory for a server (called on stop/before rediscovery). */
export function clearDiscoveredTools(serverName: string): void {
  delete discoveredTools[serverName];
  delete discoveredAnnotations[serverName];
}

// ── Auth proxy server ───────────────────────────────────────────────────────

let proxyServer: http.Server | null = null;

/** Resolve upstream port for a request URL. */
type PortResolver = (serverName: string | null) => number | null;
let resolveUpstreamPort: PortResolver = () => null;

/** Set the port resolver (called from index.ts after registry starts). */
export function setUpstreamPortResolver(resolver: PortResolver): void {
  resolveUpstreamPort = resolver;
}

/**
 * Start the authenticated MCP proxy.
 *
 * @param bindHost   Interface to bind on (docker bridge IP or 0.0.0.0)
 * @param listenPort Port containers connect to (MCP_PROXY_PORT)
 * @param opts.tokenPath  Override path for the management-token file. Tests
 *                        pass a tempdir path so a `vitest` run cannot clobber
 *                        the production token at `<repo>/data/.mcp-management-token`.
 */
export function startMcpAuthProxy(
  bindHost: string,
  listenPort: number,
  opts: { tokenPath?: string } = {},
): { stop: () => void } {
  managementToken = crypto.randomBytes(32).toString('hex');

  // Write token to runtime file so the dashboard process can read it.
  const tokenPath = opts.tokenPath ?? path.join(process.cwd(), 'data', '.mcp-management-token');
  try {
    fs.mkdirSync(path.dirname(tokenPath), { recursive: true });
    fs.writeFileSync(tokenPath, managementToken, { mode: 0o600 });
  } catch (err) {
    log.warn('Failed to write MCP management token file', { err });
  }

  proxyServer = http.createServer((req, res) => {
    // ── Host-only management endpoints ─────────────────────────────────
    const isManagementEndpoint =
      req.url === '/tools' ||
      req.url === '/servers' ||
      (req.url || '').startsWith('/servers/stop') ||
      (req.url || '').startsWith('/servers/restart');

    if (isManagementEndpoint) {
      // All management endpoints require the management token —
      // prevents information disclosure of server topology on Linux
      // where the proxy binds to 0.0.0.0.
      const authHeader = req.headers.authorization;
      const token = authHeader?.startsWith('Bearer ') ? authHeader.slice(7) : null;
      if (!token || token !== managementToken) {
        res.writeHead(401, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ error: 'Unauthorized' }));
        return;
      }
    }

    if (req.method === 'GET' && req.url === '/tools') {
      res.writeHead(200, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify(getDiscoveredToolInventory()));
      return;
    }

    if (req.method === 'GET' && req.url === '/servers') {
      const serverList = getRunningServerNames().map((name: string) => ({
        name,
        port: getRegistryPort(name),
        status: isServerAlive(name) ? 'running' : 'stopped',
      }));
      res.writeHead(200, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify({ servers: serverList }));
      return;
    }

    if (req.method === 'POST' && (req.url || '').startsWith('/servers/stop')) {
      const serverName = new URL(req.url || '', 'http://localhost').searchParams.get('name');
      log.info('MCP /servers/stop called', {
        server: serverName,
        remoteAddr: req.socket.remoteAddress,
        userAgent: req.headers['user-agent'],
        referer: req.headers.referer,
      });
      if (!serverName) {
        res.writeHead(400, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ error: 'Missing ?name= parameter' }));
        return;
      }
      try {
        stopServer(serverName);
        res.writeHead(200, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ ok: true, stopped: serverName }));
      } catch (e: unknown) {
        res.writeHead(500, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ error: e instanceof Error ? e.message : String(e) }));
      }
      return;
    }

    if (req.method === 'POST' && (req.url || '').startsWith('/servers/restart')) {
      const serverName = new URL(req.url || '', 'http://localhost').searchParams.get('name');
      log.info('MCP /servers/restart called', {
        server: serverName,
        remoteAddr: req.socket.remoteAddress,
        userAgent: req.headers['user-agent'],
        referer: req.headers.referer,
      });
      if (!serverName) {
        res.writeHead(400, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ error: 'Missing ?name= parameter' }));
        return;
      }
      restartServer(serverName)
        .then(() => {
          res.writeHead(200, { 'Content-Type': 'application/json' });
          res.end(JSON.stringify({ ok: true, restarted: serverName }));
        })
        .catch((e: Error) => {
          res.writeHead(500, { 'Content-Type': 'application/json' });
          res.end(JSON.stringify({ error: e.message }));
        });
      return;
    }

    // ── Authenticate ──────────────────────────────────────────────────
    const authHeader = req.headers.authorization;
    if (!authHeader || !authHeader.startsWith('Bearer ')) {
      res.writeHead(401, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify({ error: 'Missing or invalid Authorization header' }));
      return;
    }

    const bearerToken = authHeader.slice(7);
    ensureContainerTokensLoaded();
    const entry = tokens.get(bearerToken);
    if (!entry) {
      res.writeHead(401, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify({ error: 'Invalid token' }));
      return;
    }

    // ── Resolve upstream server from URL path ──
    const urlPath = req.url || '/mcp';
    const pathMatch = urlPath.match(/^\/mcp\/([^/]+)(\/.*)?$/);
    const serverName = pathMatch ? pathMatch[1] : null;
    const upstreamPath = pathMatch ? `/mcp${pathMatch[2] || ''}` : urlPath;
    const upstreamPort = resolveUpstreamPort(serverName);

    // ── Collect request body for tool ACL check ─────────────────────
    const chunks: Buffer[] = [];
    let bodyLen = 0;
    let bodyTooLarge = false;
    req.on('data', (chunk: Buffer) => {
      bodyLen += chunk.length;
      if (bodyLen > MAX_MCP_BODY_BYTES) {
        if (!bodyTooLarge) {
          bodyTooLarge = true;
          log.warn('MCP auth proxy: request body exceeds cap, rejecting', {
            group: entry.groupFolder,
            cap: MAX_MCP_BODY_BYTES,
          });
          res.writeHead(413, { 'Content-Type': 'application/json' });
          res.end(JSON.stringify({ error: 'request body too large' }));
          req.destroy();
        }
        return;
      }
      chunks.push(chunk);
    });
    req.on('end', () => {
      if (bodyTooLarge) return;
      const body = Buffer.concat(chunks);

      // Check tool-level ACL on tools/call requests and track tools/list for filtering
      let isToolsList = false;
      if (body.length > 0) {
        try {
          const parsed = JSON.parse(body.toString());
          // A JSON-RPC batch is a top-level array; a single call is an object.
          // Enforce the tool ACL on EVERY tools/call in the payload — otherwise
          // a container scoped to one tool could smuggle a disallowed call
          // through by wrapping it in a batch array (parsed.method is undefined
          // for an array, which the old single-object check skipped entirely).
          const messages: Array<Record<string, unknown>> = Array.isArray(parsed) ? parsed : [parsed];
          for (const m of messages) {
            const params = m?.params as { name?: string } | undefined;
            if (m?.method === 'tools/call' && params?.name) {
              const toolName: string = params.name;
              const scopedKey = serverName ? `${serverName}__${toolName}` : toolName;
              if (!entry.allowedTools.has(scopedKey)) {
                log.warn('MCP auth proxy: tool call blocked', {
                  group: entry.groupFolder,
                  tool: scopedKey,
                });
                res.writeHead(403, { 'Content-Type': 'application/json' });
                res.end(
                  JSON.stringify({
                    jsonrpc: '2.0',
                    id: m.id ?? null,
                    error: {
                      code: -32600,
                      message: `Tool "${toolName}" is not authorized for this agent on server "${serverName}"`,
                    },
                  }),
                );
                return;
              }
            } else if (m?.method === 'tools/list') {
              isToolsList = true;
            }
          }
        } catch {
          // Not valid JSON — pass through
        }
      }

      if (!upstreamPort) {
        res.writeHead(404, { 'Content-Type': 'application/json' });
        res.end(
          JSON.stringify({
            error: serverName ? `MCP server "${serverName}" not found` : 'No MCP servers available',
          }),
        );
        return;
      }

      // ── Proxy to upstream supergateway ──────────────────────────────
      const upstreamHeaders = { ...req.headers };
      delete upstreamHeaders.authorization;
      upstreamHeaders.host = `127.0.0.1:${upstreamPort}`;

      const proxyReq = http.request(
        {
          hostname: '127.0.0.1',
          port: upstreamPort,
          path: upstreamPath,
          method: req.method,
          headers: upstreamHeaders,
          timeout: 300_000,
        },
        (proxyRes) => {
          if (isToolsList && serverName) {
            // Buffer the response to filter tools/list results by allowed set
            const resChunks: Buffer[] = [];
            proxyRes.on('data', (c: Buffer) => resChunks.push(c));
            proxyRes.on('end', () => {
              let resBody = Buffer.concat(resChunks).toString();
              try {
                // Handle SSE format (data: {...}) or raw JSON
                const dataLines = resBody.split('\n').filter((l) => l.startsWith('data: '));
                const jsonStr = dataLines.length > 0 ? dataLines[dataLines.length - 1].slice(6) : resBody;
                const parsed = JSON.parse(jsonStr);
                if (parsed.result?.tools && Array.isArray(parsed.result.tools)) {
                  parsed.result.tools = parsed.result.tools.filter((t: { name: string }) =>
                    entry.allowedTools.has(`${serverName}__${t.name}`),
                  );
                  const filtered = JSON.stringify(parsed);
                  resBody = dataLines.length > 0 ? `data: ${filtered}\n\n` : filtered;
                }
              } catch {
                // Can't parse — pass through unfiltered
              }
              const headers = { ...proxyRes.headers };
              delete headers['content-length']; // Length changed after filtering
              headers['transfer-encoding'] = 'identity';
              res.writeHead(proxyRes.statusCode || 200, headers);
              res.end(resBody);
            });
          } else {
            res.writeHead(proxyRes.statusCode || 200, proxyRes.headers);
            // Absolute wall-clock timeout: if the response stream doesn't
            // complete within 5 minutes, destroy it. The socket-level timeout
            // (on http.request) doesn't fire once headers arrive because the
            // connection is "active" — this catches the case where supergateway
            // sends headers but the Python MCP process hangs on an API call.
            const absoluteDeadline = setTimeout(() => {
              // Expected when supergateway's --sessionTimeout fires on an idle
              // MCP session — supergateway closes the upstream stream and we
              // hit this deadline. Logged at INFO so it's traceable but not
              // alarming. A real problem (Python MCP genuinely hung mid-call)
              // would manifest as repeated firings on a NEW session each time.
              log.debug('MCP auth proxy: response stream deadline (5m)', {
                server: serverName,
                path: upstreamPath,
              });
              proxyRes.destroy();
              if (!res.writableEnded) {
                res.end();
              }
            }, 300_000);
            proxyRes.on('end', () => clearTimeout(absoluteDeadline));
            proxyRes.on('error', () => clearTimeout(absoluteDeadline));
            proxyRes.pipe(res);
          }
        },
      );

      proxyReq.on('timeout', () => {
        // See response-stream deadline above — same expected-behavior story.
        log.debug('MCP auth proxy: upstream request timeout (5m)', { server: serverName, path: upstreamPath });
        proxyReq.destroy();
        if (!res.headersSent) {
          res.writeHead(504, { 'Content-Type': 'application/json' });
          res.end(JSON.stringify({ error: 'Upstream MCP server timed out (5m)' }));
        }
      });

      proxyReq.on('error', (err) => {
        log.error('MCP auth proxy: upstream error', { err });
        if (!res.headersSent) {
          res.writeHead(502, { 'Content-Type': 'application/json' });
          res.end(JSON.stringify({ error: 'Upstream MCP server unavailable' }));
        }
      });

      if (body.length > 0) {
        proxyReq.write(body);
      }
      proxyReq.end();
    });
  });

  proxyServer.listen(listenPort, bindHost, () => {
    log.info('MCP auth proxy started', { port: listenPort, host: bindHost });
  });

  return {
    stop: () => {
      if (proxyServer) {
        proxyServer.close();
        proxyServer = null;
      }
      tokens.clear();
      managementToken = '';
      try {
        fs.unlinkSync(tokenPath);
      } catch {
        /* already gone */
      }
    },
  };
}
