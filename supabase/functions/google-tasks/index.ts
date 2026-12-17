// The browser receives a short-lived access token and a link revision.
// The refresh token stays in Vault, bound to the authenticated app account.
const origin = 'https://gads4532.github.io';
const clientId = '277700122013-1e7f2kblecbu6e1pebaem9j335e1psqp.apps.googleusercontent.com';
const tasks = 'https://www.googleapis.com/auth/tasks';
const uuid = /^[a-f\d]{8}(?:-[a-f\d]{4}){3}-[a-f\d]{12}$/i;
const headers = {
  'Access-Control-Allow-Origin': origin,
  'Access-Control-Allow-Methods': 'POST, OPTIONS',
  'Access-Control-Allow-Headers': 'authorization, apikey, content-type, x-requested-with',
  'Cache-Control': 'no-store',
};
const reply = (status: number, body: Record<string, unknown>) => Response.json(body, { status, headers });

async function connection(base: string, owner: string, action: string, version: string | null,
  token: string | null = null, scope = '') {
  const key = Deno.env.get('SUPABASE_SERVICE_ROLE_KEY');
  if (!key) throw new Error('connection service unavailable');
  const response = await fetch(new URL('/rest/v1/rpc/google_tasks_connection', base), {
    method: 'POST', redirect: 'error',
    headers: { apikey: key, Authorization: 'Bearer ' + key, 'Content-Type': 'application/json' },
    body: JSON.stringify({ p_owner: owner, p_action: action, p_version: version, p_token: token, p_scope: scope }),
  });
  if (!response.ok) throw new Error('connection service unavailable');
  return response.json();
}

Deno.serve(async req => {
  if (req.headers.get('origin') !== origin) return reply(403, { error: 'origin' });
  if (req.method === 'OPTIONS') return new Response(null, { status: 204, headers });
  if (req.method !== 'POST' || req.headers.get('x-requested-with') !== 'XmlHttpRequest') return reply(400, { error: 'request' });
  const auth = req.headers.get('authorization');
  if (!auth?.startsWith('Bearer ')) return reply(401, { error: 'session' });
  try {
    const base = Deno.env.get('SUPABASE_URL')!;
    const user = await fetch(new URL('/auth/v1/user', base), {
      headers: { Authorization: auth, apikey: Deno.env.get('SUPABASE_ANON_KEY')! }, redirect: 'error',
    });
    if (!user.ok) return reply(user.status >= 500 ? 503 : 401, { error: 'session' });
    const { id } = await user.json();
    if (!id) return reply(401, { error: 'session' });
    const secret = Deno.env.get('GOOGLE_TASKS_CLIENT_SECRET');
    const { action, code, version = null } = await req.json();
    if (version !== null && (typeof version !== 'string' || !uuid.test(version))) return reply(400, { error: 'request' });
    if (action === 'status') {
      if (!secret) return reply(200, { configured: false });
      const link = await connection(base, id, 'status', null);
      return reply(200, { configured: true, connected: link.connected, version: link.version,
        scope: link.scope, disconnecting: link.disconnecting });
    }
    if (!secret) return reply(503, { error: 'configuration' });
    const conflict = () => reply(409, { error: 'connection_changed' });
    const params = new URLSearchParams({ client_id: clientId, client_secret: secret });
    let oldScope = '';
    if (action === 'connect' && typeof code === 'string' && code.length > 0 && code.length < 4096) {
      const current = await connection(base, id, 'status', null);
      if (current.version !== version || current.disconnecting) return conflict();
      params.set('grant_type', 'authorization_code');
      params.set('code', code);
      params.set('redirect_uri', origin);
    } else if (action === 'refresh' || action === 'disconnect') {
      const stored = await connection(base, id, action === 'disconnect' ? 'begin_disconnect' : 'read', version);
      if (stored.conflict) {
        if (action === 'disconnect' && !(await connection(base, id, 'status', null)).connected) return reply(200, { ok: true });
        return conflict();
      }
      if (!stored.token) return action === 'disconnect' ? reply(200, { ok: true }) : reply(409, { error: 'invalid_grant' });
      if (action === 'disconnect') {
        const revoked = await fetch('https://oauth2.googleapis.com/revoke', {
          method: 'POST', redirect: 'error', body: new URLSearchParams({ token: stored.token }),
        });
        if (!revoked.ok && revoked.status !== 400) return reply(503, { error: 'retry' });
        const cleared = await connection(base, id, 'clear', version);
        return cleared.conflict ? conflict() : reply(200, { ok: true });
      }
      oldScope = stored.scope;
      params.set('grant_type', 'refresh_token');
      params.set('refresh_token', stored.token);
    } else return reply(400, { error: 'request' });
    const response = await fetch('https://oauth2.googleapis.com/token', { method: 'POST', redirect: 'error', body: params });
    const result = await response.json();
    if (!response.ok) {
      if (result.error !== 'invalid_grant') return reply(503, { error: 'google' });
      // An expired authorization code must never clear a working connection.
      if (action === 'refresh') {
        const cleared = await connection(base, id, 'clear', version);
        if (cleared.conflict) return conflict();
        return reply(409, { error: 'invalid_grant', version: cleared.version });
      }
      return reply(409, { error: 'invalid_grant' });
    }
    if (!result.access_token || !result.expires_in) return reply(503, { error: 'google' });
    const scope = result.scope || oldScope;
    if (!String(scope).split(' ').includes(tasks)) return reply(403, { error: 'tasks_scope' });
    if (action === 'connect' && !result.refresh_token) return reply(409, { error: 'consent_required' });
    const updated = await connection(base, id, action === 'connect' ? 'connect' : result.refresh_token ? 'rotate' : 'check',
      version, result.refresh_token || null, scope);
    if (updated.conflict || !updated.connected) return conflict();
    return reply(200, { access_token: result.access_token, expires_in: result.expires_in, scope, version: updated.version });
  } catch { return reply(503, { error: 'retry' }); }
});
