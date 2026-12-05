import test from 'node:test';
import assert from 'node:assert/strict';

test('Notion connection proxy scopes credentials to the verified Habit Tracker account', async t => {
  const origin = 'https://gads4532.github.io';
  const base = 'https://example.test';
  const env = { SUPABASE_URL: base, SUPABASE_ANON_KEY: 'test-anon', SUPABASE_SERVICE_ROLE_KEY: 'test-service' };
  const alice = '01010101-0000-4000-8000-000000000001', bob = '02020202-0000-4000-8000-000000000002';
  const links = new Map(), upstream = [], calls = [];
  let handle, owner = alice, notionStatus = 200;
  globalThis.Deno = { env: { get: k => env[k] }, serve: fn => { handle = fn; } };
  t.after(() => { delete globalThis.Deno; });
  await import('../supabase/functions/notion/index.ts');
  t.mock.method(globalThis, 'fetch', async (url, opts) => {
    url = String(url);
    if (url === base + '/auth/v1/user') {
      return Response.json({ id: owner }, { status: owner ? 200 : 401 });
    }
    if (url === base + '/rest/v1/rpc/notion_connection') {
      assert.equal(opts.headers.Authorization, 'Bearer test-service');
      const p = JSON.parse(opts.body);
      assert.equal(p.p_owner, owner);
      calls.push(p.p_action);
      const old = links.get(owner);
      if (p.p_action === 'read') return Response.json(old?.token ? { token: old.token } : null);
      if (p.p_action !== 'status' && p.p_version !== (old?.version ?? null)) return Response.json({ conflict: true });
      switch (p.p_action) {
        case 'connect':
        case 'update':
          links.set(owner, { config: p.p_config, token: p.p_token || old.token, version: crypto.randomUUID() });
          break;
        case 'disconnect':
          links.set(owner, { config: {}, token: null, version: crypto.randomUUID() });
          break;
      }
      const link = links.get(owner);
      return Response.json({ connected: !!link?.token, config: link?.config || {}, version: link?.version ?? null });
    }
    assert.equal(new URL(url).origin,'https://api.notion.com');
    upstream.push(opts.headers.Authorization);
    return Response.json({ results: [] }, { status: notionStatus });
  });
  const req = async (headers, data = {}, method = 'POST') => handle(new Request(base + '/functions/v1/notion', {
    method, headers: { origin, authorization: 'Bearer app-session', ...headers }, ...(method === 'POST' ? { body: JSON.stringify(data) } : {}),
  }));
  const manage = (action, data, token) => req({ 'x-notion-connection': action, ...(token ? { 'x-notion-token': token } : {}) }, data);
  const firstStatus = await (await manage('status', {})).json();
  assert.deepEqual(firstStatus, { connected: false, config: {}, version: null });
  const connect = await manage('connect', { config: { ws: 'my notes', token: 'ignore' }, owner: bob, version: firstStatus.version }, 'notion-fake');
  const state = await connect.json();
  assert.equal(connect.status, 200);
  assert.deepEqual(state.config, { ws:'my notes' });
  assert.equal(state.connected, true);
  assert.equal(JSON.stringify(state).includes('notion-fake'), false);
  assert.equal((await req({ 'x-notion-path': 'search' })).status, 200);
  assert.equal(upstream.at(-1), 'Bearer notion-fake');
  notionStatus = 401;
  assert.equal((await manage('connect', { config: {}, version: state.version }, 'bad-token')).status, 403);
  notionStatus = 200;
  assert.equal(links.get(alice).token, 'notion-fake');
  owner = bob;
  const empty = await (await manage('status', { owner:alice })).json();
  assert.equal(empty.connected, false);
  assert.equal((await req({ 'x-notion-path': 'search' })).status, 400);
  assert.equal((await manage('read', {})).status, 400);
  assert.equal((await manage('disconnect', { version: state.version, owner:alice })).status,409);
  owner = alice;
  const updated = await (await manage('update', { config: { guia:2 }, version:state.version })).json();
  assert.notEqual(updated.version,state.version);
  assert.equal((await manage('disconnect', { version:state.version })).status,409);
  const disconnected = await (await manage('disconnect', { version: updated.version })).json();
  assert.equal(disconnected.connected, false);
  assert.deepEqual(disconnected.config, {});
  assert.ok(disconnected.version);
  assert.equal(links.get(alice).token, null);
  assert.equal((await req({ 'x-notion-path': 'search' })).status, 400);
  assert.equal((await manage('connect', { config: {}, version: firstStatus.version }, 'late-connect')).status, 409);
  const afterDisconnect = await (await manage('status', {})).json();
  assert.deepEqual(afterDisconnect, disconnected);
  const reconnected = await (await manage('connect', { config: {}, version: afterDisconnect.version }, 'new-grant')).json();
  assert.equal(reconnected.connected, true);
  assert.notEqual(reconnected.version, afterDisconnect.version);
  assert.equal((await req({ 'x-notion-path': 'search' })).status, 200);
  assert.equal(upstream.at(-1), 'Bearer new-grant');
  assert.equal((await req({ 'x-notion-token':'legacy', 'x-notion-path':'search' })).status,200);
  assert.equal(upstream.at(-1), 'Bearer legacy');
  const count = calls.length;
  owner = null;
  assert.equal((await manage('status', {})).status,401);
  assert.equal(calls.length, count);
});
