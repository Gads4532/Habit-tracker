// Existing devices can supply a token. Account links resolve it inside the proxy.
const APP_ORIGIN = 'https://gads4532.github.io';
const METHODS = ['GET', 'POST', 'PATCH'];
const REQUEST_HEADERS = ['authorization', 'apikey', 'content-type', 'x-notion-token', 'x-notion-path', 'x-notion-connection'];
const CORS = {
  'Access-Control-Allow-Origin': APP_ORIGIN,
  'Access-Control-Allow-Headers': REQUEST_HEADERS.join(', '),
  'Access-Control-Allow-Methods': METHODS.join(', '),
  'Access-Control-Expose-Headers': 'Retry-After',
  'Cache-Control': 'no-store',
  'Vary': 'Origin, Access-Control-Request-Method, Access-Control-Request-Headers',
};

const UUID = /^(?:[a-f\d]{32}|[a-f\d]{8}-[a-f\d]{4}-[a-f\d]{4}-[a-f\d]{4}-[a-f\d]{12})$/i;
const ROUTES = new Set([
  'GET users/me', 'POST search',
  'POST pages', 'GET pages/:id', 'PATCH pages/:id',
  'POST databases', 'GET databases/:id', 'PATCH databases/:id', 'POST databases/:id/query',
  'PATCH blocks/:id', 'GET blocks/:id/children', 'PATCH blocks/:id/children',
]);

function notionUrl(method: string, requested: string): URL | null {
  const [path, query = '', extra] = requested.split('?');
  if (extra !== undefined || !/^[a-zA-Z0-9/-]+$/.test(path)) return null;
  const parts = path.split('/');
  if (UUID.test(parts[1] || '')) parts[1] = ':id';
  const route = method + ' ' + parts.join('/');
  if (!ROUTES.has(route)) return null;
  const url = new URL('https://api.notion.com/v1/' + path);
  if (!query) return url;
  if (route !== 'GET blocks/:id/children') return null;
  for (const [name, value] of new URLSearchParams(query)) {
    if (url.searchParams.has(name) || !value) return null;
    if (name !== 'start_cursor' && !(name === 'page_size' && /^(?:[1-9]\d?|100)$/.test(value))) return null;
    url.searchParams.set(name, value);
  }
  return url;
}

function error(status: number, message: string) {
  return Response.json({ error: message }, { status, headers: CORS });
}

type ConnectionInput = { version?: unknown; config?: unknown };
const connectionActions = ['status', 'connect', 'update', 'disconnect'];
const configKeys = new Set(['ws', 'guia', 'raiz', 'diario', 'estudio', 'tareas', 'quiero', 'pageId', 'pageTitle', 'pageUrl']);

function settings(value: unknown): Record<string, unknown> | null {
  if (!value || Array.isArray(value) || typeof value !== 'object') return null;
  const config = Object.fromEntries(Object.entries(value).filter(([key]) => configKeys.has(key)));
  return JSON.stringify(config).length <= 32768 ? config : null;
}

// This endpoint and credential are server-only. Clients never receive the
// internal read result or any PostgREST errors that might contain arguments.
async function connectionRpc(base: string, owner: string, action: string,
  version: string | null = null, config: Record<string, unknown> = {}, token: string | null = null) {
  const key = Deno.env.get('SUPABASE_SERVICE_ROLE_KEY');
  if (!key) throw new Error('connection service unavailable');
  const response = await fetch(new URL('/rest/v1/rpc/notion_connection', base), {
    method: 'POST', redirect: 'error',
    headers: { apikey: key, Authorization: 'Bearer ' + key, 'Content-Type': 'application/json' },
    body: JSON.stringify({ p_owner: owner, p_action: action, p_version: version, p_config: config, p_token: token }),
  });
  if (!response.ok) throw new Error('connection service unavailable');
  return response.json();
}

async function manageConnection(req: Request, base: string, owner: string, action: string) {
  if (req.method !== 'POST' || !connectionActions.includes(action)) return error(400, 'operación desconocida');
  let input: ConnectionInput;
  try {
    const raw = await req.text();
    if (raw.length > 65536) return error(413, 'configuración demasiado grande');
    input = JSON.parse(raw);
    if (!input || Array.isArray(input) || typeof input !== 'object') return error(400, 'configuración no válida');
  } catch { return error(400, 'configuración no válida'); }
  const version = input.version ?? null;
  if (version !== null && (typeof version !== 'string' || !UUID.test(version))) return error(400, 'versión no válida');
  const config = action === 'connect' || action === 'update' ? settings(input.config) : {};
  if (!config) return error(400, 'configuración no válida');
  const token = action === 'connect' ? req.headers.get('x-notion-token') : null;
  if (action === 'connect') {
    if (!token || token.length > 2048) return error(400, 'falta el permiso de Notion');
    const check = await fetch('https://api.notion.com/v1/users/me', {
      headers: { Authorization: 'Bearer ' + token, 'Notion-Version': '2022-06-28' }, redirect: 'error',
    });
    if (check.status === 401 || check.status === 403) return error(403, 'Notion rechazó la credencial');
    if (!check.ok) return error(503, 'no se pudo verificar el permiso con Notion');
  }
  const result = await connectionRpc(base, owner, action, version, config, token);
  if (result?.conflict) return error(409, 'la conexión cambió en otro dispositivo');
  return Response.json({ connected: result.connected, version: result.version, config: result.config }, { headers: CORS });
}

Deno.serve(async (req) => {
  if (req.headers.get('origin') !== APP_ORIGIN) {
    return Response.json({ error: 'origen no permitido' }, { status: 403, headers: { 'Vary': 'Origin', 'Cache-Control': 'no-store' } });
  }

  if (req.method === 'OPTIONS') {
    const method = req.headers.get('access-control-request-method');
    const headers = (req.headers.get('access-control-request-headers') || '').toLowerCase().split(',').map(h => h.trim()).filter(Boolean);
    if ((method && !METHODS.includes(method)) || headers.some(h => !REQUEST_HEADERS.includes(h))) {
      return error(403, 'solicitud de origen cruzado no permitida');
    }
    return new Response(null, { status: 204, headers: CORS });
  }

  if (!METHODS.includes(req.method)) return error(405, 'método no permitido');
  const authorization = req.headers.get('authorization') || '';
  if (!/^Bearer \S+$/i.test(authorization)) return error(401, 'sin sesión');

  const authBase = Deno.env.get('SUPABASE_URL'), apiKey = Deno.env.get('SUPABASE_ANON_KEY');
  if (!authBase || !apiKey) return error(503, 'servicio de sesión no disponible');
  let owner: string;
  try {
    const user = await fetch(new URL('/auth/v1/user', authBase), {
      headers: { apikey: apiKey, Authorization: authorization }, redirect: 'error',
    });
    if (user.status === 401 || user.status === 403) return error(401, 'sin sesión');
    if (!user.ok) return error(503, 'servicio de sesión no disponible');
    const account = await user.json();
    if (typeof account?.id !== 'string' || !UUID.test(account.id)) return error(401, 'sin sesión');
    owner = account.id;
  } catch {
    return error(503, 'servicio de sesión no disponible');
  }

  const action = req.headers.get('x-notion-connection');
  if (action !== null) {
    try { return await manageConnection(req, authBase, owner, action); }
    catch { return error(503, 'conexión de la cuenta no disponible'); }
  }
  let token = req.headers.get('x-notion-token');
  const url = notionUrl(req.method, req.headers.get('x-notion-path') || '');
  if (!url) return error(400, 'petición de Notion no permitida');
  if (!token) {
    try { token = (await connectionRpc(authBase, owner, 'read'))?.token; }
    catch { return error(503, 'conexión de la cuenta no disponible'); }
    if (!token) return error(400, 'vincula Notion en tu cuenta');
  }
  try {
    const upstream = await fetch(url, {
      method: req.method, redirect: 'error',
      headers: { Authorization: 'Bearer ' + token, 'Notion-Version': '2022-06-28', 'Content-Type': 'application/json' },
      body: req.method === 'GET' ? undefined : req.body,
    });
    const headers = new Headers(CORS);
    headers.set('Content-Type', 'application/json');
    const retryAfter = upstream.headers.get('Retry-After');
    if (retryAfter) headers.set('Retry-After', retryAfter);
    return new Response(upstream.body, { status: upstream.status, headers });
  } catch {
    return error(502, 'no se pudo contactar con Notion');
  }
});
