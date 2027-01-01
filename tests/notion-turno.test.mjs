import assert from 'node:assert/strict';
import { webcrypto } from 'node:crypto';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import vm from 'node:vm';

const html = readFileSync(new URL('../index.html', import.meta.url), 'utf8');
const inicio = html.indexOf('const NT_KEY ='), fin = html.indexOf('async function ntCuentaConectar(', inicio);
assert.ok(inicio >= 0 && fin > inicio);
const codigo = html.slice(inicio, fin);

function pausa() {
  let continuar;
  const espera = new Promise(resolve => { continuar = resolve; });
  return { espera, continuar };
}

function entorno(local = false) {
  const cuenta = 'prueba', almacen = new Map(), bloqueada = pausa(), respuesta = pausa();
  let enlace = { version: 'v0', connected: true, config: { estudio: { id: 'antes' } } };
  let revisiones = 0, detener = 0, revocado = false;
  const contexto = vm.createContext({
    auth: { uid: cuenta, access_token: 'sesion' }, navigator: {}, crypto: webcrypto, setTimeout,
    SUPA_URL: 'https://cuenta.test', SUPA_KEY: 'publica', ntSesion: () => {}, sesionActual: uid => uid === cuenta,
    ensureToken: async () => true, NT_SEC: [], toast() {},
    localStorage: {
      getItem: k => almacen.get(k) ?? null, setItem: (k, v) => almacen.set(k, v), removeItem: k => almacen.delete(k),
    },
    fetch: async (_url, opts) => {
      if (opts.headers['x-notion-connection'] === 'update') {
        if (revocado) throw new Error('Sesión cerrada');
        const datos = JSON.parse(opts.body);
        assert.equal(datos.version, enlace.version);
        enlace = { connected: true, version: 'v' + (++revisiones), config: datos.config };
        if (detener === revisiones) { bloqueada.continuar(); await respuesta.espera; }
      }
      return { status: 200, ok: true, json: async () => structuredClone(enlace) };
    },
  });
  const ruta = 'rumbo-notion-' + (local ? 'local:' : 'cuenta:') + cuenta;
  almacen.set(ruta, JSON.stringify(local ? { token: 'solo-prueba' } : enlace));
  vm.runInContext(codigo, contexto);
  return {
    ejecutar: vm.runInContext("fn => ntConTurnoOrganizar('prueba', fn)", contexto),
    elegir: vm.runInContext("() => ntSetCfg({...ntCfg(), estudio:{id:'manual'}, diario:{id:'notas'}})", contexto),
    detenerRenovacion: () => { detener = 2; }, bloqueada: bloqueada.espera, responder: respuesta.continuar,
    revocar: () => { revocado = true; }, config: () => enlace.config,
  };
}

test('la renovación de un turno conserva los destinos elegidos mientras llega su respuesta', async () => {
  const e = entorno();
  e.detenerRenovacion();
  const operacion = e.ejecutar(async renovar => { await renovar(); });
  await e.bloqueada;
  e.elegir();
  e.responder();
  await operacion;
  assert.deepEqual(e.config(), { estudio: { id: 'manual' }, diario: { id: 'notas' } });
});

test('la liberación del turno tras una revocación conserva el motivo del error inicial', async () => {
  const e = entorno();
  await assert.rejects(e.ejecutar(() => {
    e.revocar();
    throw new Error('Falló la creación de la página');
  }), /Falló la creación/);
});

test('dos preparaciones locales en un navegador sin Web Locks se ejecutan en orden', async () => {
  const e = entorno(true), primera = pausa(), libre = pausa(), pasos = [];
  const uno = e.ejecutar(async () => { pasos.push(1); primera.continuar(); await libre.espera; pasos.push(2); });
  await primera.espera;
  const dos = e.ejecutar(() => pasos.push(3));
  assert.deepEqual(pasos, [1]);
  libre.continuar();
  await Promise.all([uno, dos]);
  assert.deepEqual(pasos, [1, 2, 3]);
});
