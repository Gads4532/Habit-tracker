import test from 'node:test';
import assert from 'node:assert/strict';

test('Google Tasks exchanges, renews and revokes an account-bound grant', async t => {
  const origin = 'https://gads4532.github.io';
  const scope = 'https://www.googleapis.com/auth/tasks';
  const env = { SUPABASE_URL: 'https://example.test', SUPABASE_ANON_KEY: 'test', GOOGLE_TASKS_CLIENT_SECRET: 'fake-secret' };
  let handle, user = 'first', response = {}, status = 200, lastParams;
  t.mock.method(globalThis, 'fetch', async (url, options) => {
    if (url === env.SUPABASE_URL + '/auth/v1/user') return Response.json({ id: user });
    assert.ok(['https://oauth2.googleapis.com/token','https://oauth2.googleapis.com/revoke'].includes(url));
    lastParams = options.body;
    return Response.json(response, { status });
  });
  globalThis.Deno = { env: { get: k => env[k] }, serve: fn => { handle = fn; } };
  t.after(() => { delete globalThis.Deno; });
  await import('../supabase/functions/google-tasks/index.ts');
  const run = (body, extra) => handle(new Request('https://example.test', {
    method: 'POST', headers: { origin, authorization: 'Bearer test', 'x-requested-with': 'XmlHttpRequest', ...extra }, body: JSON.stringify(body),
  }));
  assert.equal((await run({}, { origin: 'https://elsewhere.test' })).status, 403);
  response = { scope, access_token: 'short', expires_in: 3600, refresh_token: 'private-test-token' };
  const connected = await (await run({ action: 'connect', code: 'code' })).json();
  assert.equal(lastParams.get('redirect_uri'), origin);
  assert.equal(connected.access_token, 'short');
  assert.ok(connected.grant && !JSON.stringify(connected).includes(response.refresh_token));
  const refresh = { action: 'refresh', grant: connected.grant };
  delete response.refresh_token;
  assert.equal((await (await run(refresh)).json()).grant, connected.grant);
  assert.equal(lastParams.get('refresh_token'), 'private-test-token');
  user = 'second';
  assert.equal((await run(refresh)).status, 409);
  user = 'first';
  response = { error: 'temporarily_unavailable' }; status = 503;
  assert.equal((await run(refresh)).status, 503);
  response = { error: 'invalid_grant' }; status = 400;
  assert.equal((await (await run(refresh)).json()).error, 'invalid_grant');
  status = 200; response = {};
  assert.equal((await run({ ...refresh, action: 'disconnect' })).status, 200);
  assert.equal(lastParams.get('token'), 'private-test-token');
});
