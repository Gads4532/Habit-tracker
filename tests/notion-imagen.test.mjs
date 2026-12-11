import test from 'node:test';
import assert from 'node:assert/strict';

test('La imagen de una pizarra llega a Notion con el permiso de su cuenta', async t => {
  const app = 'https://gads4532.github.io';
  const base = 'https://supabase.test';
  const uid = '01010101-0000-4000-8000-000000000001';
  const id = '02020202-0000-4000-8000-000000000002';
  const png = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAusB9Y9lH1cAAAAASUVORK5CYII=', 'base64');
  let handler, autorizada = true;
  const peticiones = [];
  globalThis.Deno = {
    env: { get: k => ({ SUPABASE_URL: base, SUPABASE_ANON_KEY: 'publica', SUPABASE_SERVICE_ROLE_KEY: 'servidor' })[k] },
    serve: fn => { handler = fn; },
  };
  t.after(() => { delete globalThis.Deno; });
  await import('../supabase/functions/notion/index.ts');
  t.mock.method(globalThis, 'fetch', async (url, opts) => {
    const destino = String(url);
    if (destino === base + '/auth/v1/user') return Response.json({ id: uid }, { status: autorizada ? 200 : 401 });
    if (destino === base + '/rest/v1/rpc/notion_connection') {
      assert.equal(JSON.parse(opts.body).p_owner, uid);
      return Response.json({ token: 'permiso-de-prueba' });
    }
    assert.equal(new URL(destino).origin, 'https://api.notion.com');
    assert.equal(opts.headers.Authorization, 'Bearer permiso-de-prueba');
    peticiones.push(destino);
    if (destino.endsWith('/send')) {
      const file = opts.body.get('file');
      assert.equal(file.type, 'image/png');
      assert.deepEqual(Buffer.from(await file.arrayBuffer()), png);
      assert.equal(opts.headers['Content-Type'], undefined);
      return Response.json({ id, status: 'uploaded' });
    }
    assert.deepEqual(JSON.parse(opts.body), { filename: 'mapa.png', content_type: 'image/png', mode: 'single_part' });
    return Response.json({ id, status: 'pending' });
  });
  const peticion = (path, body, type) => handler(new Request(base, {
    method: 'POST', headers: { origin: app, authorization: 'Bearer sesion', 'content-type': type, 'x-notion-path': path }, body,
  }));
  const crear = params => peticion('file_uploads', JSON.stringify(params), 'application/json');
  const envio = 'file_uploads/' + id + '/send';
  assert.equal((await crear({ mode: 'single_part', filename: 'mapa.png', content_type: 'image/png' })).status, 200);
  assert.equal((await (await peticion(envio, png, 'image/png')).json()).status, 'uploaded');
  assert.equal((await crear({ mode: 'external_url', external_url: 'https://example.test/a.png' })).status, 400);
  assert.equal((await peticion(envio, png, 'text/plain')).status, 415);
  assert.equal((await peticion(envio, new Uint8Array([0]), 'image/png')).status, 415);
  assert.equal((await peticion(envio, new Uint8Array(5 * 1024 * 1024 + 1), 'image/png')).status, 413);
  autorizada = false;
  assert.equal((await peticion(envio, png, 'image/png')).status, 401);
  assert.equal(peticiones.length, 2);
});
