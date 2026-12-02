// The browser keeps an opaque grant bound to the signed-in Habit Tracker user.
// Only this function can open it. Never return or log the Google refresh token.
const origin = 'https://gads4532.github.io';
const clientId = '277700122013-1e7f2kblecbu6e1pebaem9j335e1psqp.apps.googleusercontent.com';
const tasks = 'https://www.googleapis.com/auth/tasks';
const encoder = new TextEncoder();
const encode = (bytes: Uint8Array) => btoa(String.fromCharCode(...bytes));
const decode = (value: string) => Uint8Array.from(atob(value), c => c.charCodeAt(0));
const headers = {
  'Access-Control-Allow-Origin': origin,
  'Access-Control-Allow-Methods': 'POST, OPTIONS',
  'Access-Control-Allow-Headers': 'authorization, apikey, content-type, x-requested-with',
  'Cache-Control': 'no-store',
};
const reply = (status: number, body: Record<string, unknown>) => Response.json(body, { status, headers });

Deno.serve(async req => {
  if (req.headers.get('origin') !== origin) return reply(403, { error: 'origin' });
  if (req.method === 'OPTIONS') return new Response(null, { status: 204, headers });
  if (req.method !== 'POST' || req.headers.get('x-requested-with') !== 'XmlHttpRequest') return reply(400, { error: 'request' });
  const auth = req.headers.get('authorization');
  if (!auth?.startsWith('Bearer ')) return reply(401, { error: 'session' });
  try {
    const user = await fetch(Deno.env.get('SUPABASE_URL') + '/auth/v1/user', {
      headers: { Authorization: auth, apikey: Deno.env.get('SUPABASE_ANON_KEY')! },
    });
    if (!user.ok) return reply(user.status >= 500 ? 503 : 401, { error: 'session' });
    const { id } = await user.json();
    if (!id) return reply(401, { error: 'session' });
    const secret = Deno.env.get('GOOGLE_TASKS_CLIENT_SECRET');
    if (!secret) return reply(503, { error: 'configuration' });
    const { action, code, grant } = await req.json();
    const material = await crypto.subtle.importKey('raw', encoder.encode(secret), 'HKDF', false, ['deriveKey']);
    const key = await crypto.subtle.deriveKey({ name: 'HKDF', hash: 'SHA-256', salt: encoder.encode(clientId),
      info: encoder.encode('habit-tracker/google-tasks/grant/v1') }, material, { name: 'AES-GCM', length: 256 }, false, ['encrypt', 'decrypt']);
    const additionalData = encoder.encode(id);
    const params = new URLSearchParams({ client_id: clientId, client_secret: secret });
    if (action === 'connect' && typeof code === 'string' && code.length > 0 && code.length < 4096) {
      params.set('grant_type', 'authorization_code');
      params.set('code', code);
      params.set('redirect_uri', origin);
    } else if (['refresh', 'disconnect'].includes(action) && typeof grant === 'string' && grant.length < 16384) {
      let token;
      try {
        const [iv, sealed] = grant.split('.');
        token = new TextDecoder().decode(await crypto.subtle.decrypt({ name: 'AES-GCM', iv: decode(iv), additionalData }, key, decode(sealed)));
      } catch { return reply(409, { error: 'invalid_grant' }); }
      if (action === 'disconnect') {
        const revoked = await fetch('https://oauth2.googleapis.com/revoke', { method: 'POST', body: new URLSearchParams({ token }) });
        return revoked.ok || revoked.status === 400 ? reply(200, { ok: true }) : reply(503, { error: 'retry' });
      }
      params.set('grant_type', 'refresh_token');
      params.set('refresh_token', token);
    } else return reply(400, { error: 'request' });
    const response = await fetch('https://oauth2.googleapis.com/token', { method: 'POST', body: params });
    const result = await response.json();
    if (!response.ok) return result.error === 'invalid_grant' ? reply(409, { error: 'invalid_grant' }) : reply(503, { error: 'google' });
    if (!result.access_token || !result.expires_in) return reply(503, { error: 'google' });
    if (action === 'connect' && !String(result.scope || '').split(' ').includes(tasks)) return reply(403, { error: 'tasks_scope' });
    let sealedGrant = grant;
    if (result.refresh_token) {
      const iv = crypto.getRandomValues(new Uint8Array(12));
      const sealed = await crypto.subtle.encrypt({ name: 'AES-GCM', iv, additionalData }, key, encoder.encode(result.refresh_token));
      sealedGrant = encode(iv) + '.' + encode(new Uint8Array(sealed));
    } else if (action === 'connect') return reply(409, { error: 'consent_required' });
    return reply(200, { access_token: result.access_token, expires_in: result.expires_in, scope: result.scope, grant: sealedGrant });
  } catch { return reply(503, { error: 'retry' }); }
});
