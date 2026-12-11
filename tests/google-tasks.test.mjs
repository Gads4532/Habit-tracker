import test from 'node:test';
import assert from 'node:assert/strict';

test('Google Tasks keeps refresh credentials in the account and renews across devices', async t => {
  const origin = 'https://gads4532.github.io';
  const scope = 'https://www.googleapis.com/auth/tasks';
  const env = {
    SUPABASE_URL: 'https://example.test', SUPABASE_ANON_KEY: 'test',
    SUPABASE_SERVICE_ROLE_KEY: 'server-only', GOOGLE_TASKS_CLIENT_SECRET: 'test-secret',
  };
  let handle, user = 'first', providerBody = {}, providerStatus = 200, lastParams, rpcCalls = 0;
  let beforeWrite;
  const links = new Map(), absent = { connected: false, disconnecting: false, version: null, scope: '' };
  const rpc = ({ p_owner: owner, p_action: action, p_version: expected, p_token: token, p_scope: scope }) => {
    rpcCalls++;
    const link = links.get(owner) || { ...absent };
    if (action === 'status') return link;
    if (link.version !== expected) return { conflict: true };
    if (action === 'check') return link.disconnecting ? { conflict: true } : link;
    if (action === 'read') return link.disconnecting ? { conflict: true } : { token: link.token, scope: link.scope };
    if (action === 'begin_disconnect') {
      if (!link.token) return absent;
      link.disconnecting = true;
      return { token: link.token };
    }
    const version = crypto.randomUUID();
    const next = action === 'clear' ? { ...absent, version } : { version, token, scope, connected: true, disconnecting: false };
    links.set(owner, next);
    return next;
  };
  t.mock.method(globalThis, 'fetch', async (input, options) => {
    const url = String(input);
    if (url === env.SUPABASE_URL + '/auth/v1/user') {
      assert.equal(options.headers.Authorization, 'Bearer app-session');
      return Response.json({ id: user });
    }
    if (url === env.SUPABASE_URL + '/rest/v1/rpc/google_tasks_connection') {
      assert.equal(options.headers.Authorization, 'Bearer server-only');
      return Response.json(rpc(JSON.parse(options.body)));
    }
    assert.ok(['https://oauth2.googleapis.com/token','https://oauth2.googleapis.com/revoke'].includes(url));
    lastParams = options.body;
    if (beforeWrite) { beforeWrite(); beforeWrite = null; }
    return Response.json(providerBody, { status: providerStatus });
  });
  globalThis.Deno = { env: { get: k => env[k] }, serve: fn => { handle = fn; } };
  t.after(() => { delete globalThis.Deno; });
  await import('../supabase/functions/google-tasks/index.ts');
  const run = (body, extra) => handle(new Request('https://example.test', {
    method: 'POST', headers: { origin, authorization: 'Bearer app-session', 'x-requested-with': 'XmlHttpRequest', ...extra },
    body: JSON.stringify(body),
  }));
  const json = async body => (await run(body)).json();
  assert.equal((await run({}, { origin: 'https://elsewhere.test' })).status, 403);
  assert.equal((await run({}, { authorization: '' })).status, 401);
  delete env.GOOGLE_TASKS_CLIENT_SECRET;
  assert.deepEqual(await json({ action: 'status' }), { configured: false });
  assert.equal((await run({ action: 'connect', code: 'code' })).status, 503);
  assert.equal(rpcCalls, 0);
  env.GOOGLE_TASKS_CLIENT_SECRET = 'test-secret';
  assert.deepEqual(await json({ action: 'status' }), { configured: true, ...absent });
  providerBody = { scope, access_token: 'short', expires_in: 3600, refresh_token: 'private-test-token' };
  const connected = await json({ action: 'connect', code: 'code' });
  assert.equal(lastParams.get('redirect_uri'), origin);
  assert.equal(connected.access_token, 'short');
  const version = connected.version;
  assert.ok(version);
  assert.deepEqual(Object.keys(connected).sort(), ['access_token','expires_in','scope','version']);
  const refresh = { action: 'refresh', version };
  delete providerBody.refresh_token; delete providerBody.scope;
  assert.equal((await json({ action: 'status' })).version, version);
  assert.ok(!JSON.stringify(await json({ action: 'status' })).includes('private-test-token'));
  assert.equal((await json(refresh)).version, version);
  assert.equal(lastParams.get('refresh_token'), 'private-test-token');
  user = 'second';
  assert.deepEqual(await json({ action: 'status', owner: 'first' }), { configured: true, ...absent });
  assert.equal((await run(refresh)).status, 409);
  user = 'first';
  providerStatus = 503;
  assert.equal((await run(refresh)).status, 503);
  assert.equal(links.get(user).version, version);
  providerStatus = 400; providerBody = { error: 'invalid_grant' };
  assert.equal((await json({ action: 'connect', code: 'expired', version })).error, 'invalid_grant');
  assert.equal(links.get(user).version, version);
  providerStatus = 200; providerBody = { access_token: 'second', refresh_token: 'rotated', scope, expires_in: 3600 };
  const rotated = await json(refresh);
  assert.notEqual(rotated.version, version);
  assert.deepEqual(await json(refresh), { error: 'connection_changed' });
  beforeWrite = () => rpc({ p_owner: user, p_action: 'clear', p_version: rotated.version });
  delete providerBody.refresh_token;
  assert.deepEqual(await json({ action: 'refresh', version: rotated.version }), { error: 'connection_changed' });
  providerBody.refresh_token = 'reconnected';
  const again = await json({ action: 'connect', code: 'code', version: links.get(user).version });
  providerStatus = 503;
  assert.equal((await run({ action: 'disconnect', version: again.version })).status, 503);
  assert.equal((await json({ action: 'status' })).disconnecting, true);
  assert.equal((await run({ action: 'connect', code: 'code', version: again.version })).status, 409);
  providerStatus = 200;
  assert.deepEqual(await json({ action: 'disconnect', version: again.version }), { ok: true });
  assert.equal(lastParams.get('token'), 'reconnected');
  assert.deepEqual(await json({ action: 'disconnect', version: again.version }), { ok: true });
  assert.equal((await json({ action: 'status' })).connected, false);
  const last = await json({ action: 'connect', code: 'code', version: links.get(user).version });
  providerStatus = 400; providerBody = { error: 'invalid_grant' };
  assert.equal((await json({ action: 'refresh', version: last.version })).error, 'invalid_grant');
  assert.equal(links.get(user).connected, false);
});
