import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { runInNewContext } from 'node:vm';
import { avisosDesconexion } from '../plan-avisos.mjs';

const fuente = readFileSync(new URL('../sw.js', import.meta.url), 'utf8');
const inicio = Date.parse('2026-12-17T22:00:00-04:00');
const fin = inicio + 8 * 3600000;
const previsto = inicio - 15 * 60000;
const tag = 'op-desconexion';
const previo = {title:'Desconecta a las 10:00 PM', body:'Faltan 15 minutos', url:'./?v=agenda',
  tag, desconexion:'antes', previsto, inicio, fin, revision:100};
const activo = {...previo, title:'Hora de desconectar', body:'Hasta las 6:00 AM', desconexion:'inicio', previsto:inicio};

// Solo se simulan las operaciones de IndexedDB que necesita el trabajador.
// Reiniciar el trabajador borra su memoria pero conserva el almacén de metadatos.
function base() {
  const meta = new Map();
  const db = {
    close() {},
    transaction() {
      const t = {objectStore:() => ({
        get(k) {
          const leer = {result:meta.get(k)};
          queueMicrotask(() => { leer.onsuccess(); t.oncomplete(); });
          return leer;
        },
        put(o) { meta.set(o.k, structuredClone(o)); },
        add() {},
        openCursor() { queueMicrotask(() => t.oncomplete()); return {}; }
      })};
      return t;
    }
  };
  return {meta, open() {
    const req = {result:db};
    queueMicrotask(() => req.onsuccess());
    return req;
  }};
}

function telefono(indexedDB = base()) {
  const eventos = new Map(), bandeja = new Map(), mostrados = [], destinos = [];
  let ahora = previsto;
  const self = {
    registration: {
      scope:'https://app.test/Habit-tracker/',
      async showNotification(title, op) {
        const n = {...op, title, close() { bandeja.delete(op.tag); }};
        bandeja.set(op.tag, n);
        mostrados.push(n);
      },
      async getNotifications({tag} = {}) {
        return [...bandeja.values()].filter(n => !tag || n.tag === tag);
      }
    },
    clients:{matchAll:async () => [], openWindow:async url => destinos.push(new URL(url))},
    addEventListener(tipo, f) { eventos.set(tipo, [...(eventos.get(tipo) || []), f]); }
  };
  function reiniciar() {
    eventos.clear();
    runInNewContext(fuente, {self, URL, Date:{now:() => ahora}, indexedDB});
  }
  reiniciar();
  function emitir(tipo, datos) {
    const trabajos = [];
    for (const f of eventos.get(tipo)) f({...datos, waitUntil:p => trabajos.push(p)});
    return Promise.all(trabajos);
  }
  return {
    bandeja, mostrados, destinos, reiniciar,
    reloj(ms) { ahora = ms; },
    push:aviso => emitir('push', {data:{json:() => aviso}}),
    tocar:(n, action) => emitir('notificationclick', {notification:n, action}),
    configurar:(revision, ms = ahora) => emitir('message', {data:{tipo:tag, revision, ahora:ms}}),
    vacaciones:periodo => emitir('message', {data:{tipo:'silencio-vacaciones', periodo}})
  };
}

test('la desconexión reemplaza el preaviso, pide permanencia y se abre sin cerrarse', async () => {
  const t = telefono();
  await t.push(previo); // Aún sin registro local, se admite el envío vigente.
  assert.equal(t.bandeja.get(tag).title, previo.title);
  assert.ok(!t.bandeja.get(tag).requireInteraction);
  t.reloj(inicio);
  await t.push({...activo, apagar:'Apagar'});
  assert.equal(t.bandeja.size, 1);
  const n = t.bandeja.get(tag);
  assert.equal(n.title, activo.title);
  assert.equal(n.requireInteraction, true);
  assert.equal(n.renotify, true);
  assert.equal(n.actions, undefined);
  await t.tocar(n);
  assert.equal(t.destinos[0].searchParams.get('v'), 'agenda');
  assert.equal(t.bandeja.get(tag), n);
  await t.configurar(100);
  assert.equal(t.bandeja.get(tag), n);
  n.close();
  await t.configurar(100);
  assert.equal(t.bandeja.size, 0);
  assert.equal(t.mostrados.length, 2);
});

test('descarta envíos tardíos, cierra las franjas vencidas y respeta otros avisos', async () => {
  const t = telefono();
  await t.push(previo);
  t.reloj(inicio);
  await t.configurar(100);
  assert.equal(t.bandeja.size, 0);
  await t.push(activo);
  await t.push(previo);
  assert.equal(t.bandeja.get(tag).title, activo.title);
  await t.push({title:'Estudiar', tag:'h-leer', apagar:'Apagar este tipo'});
  t.reloj(fin);
  await t.configurar(100);
  await t.push(activo);
  assert.equal(t.bandeja.has(tag), false);
  assert.equal(t.mostrados.length, 3);
  const otro = t.bandeja.get('h-leer');
  assert.equal(otro.actions[0].action, 'apagar');
  await t.tocar(otro, 'apagar');
  assert.equal(t.bandeja.size, 0);
  assert.equal(t.destinos[0].searchParams.get('off'), '1');
});

test('editar o desactivar retira el aviso anterior y persiste tras reiniciar', async () => {
  const t = telefono();
  t.reloj(inicio);
  await t.configurar(100);
  await t.push(activo);
  await t.configurar(200, inicio + 100);
  assert.equal(t.bandeja.size, 0);
  t.reiniciar();
  await t.configurar(100, inicio + 10); // otra pestaña atrasada
  await t.push(activo);
  assert.equal(t.bandeja.size, 0);
  await t.push({...activo, revision:200});
  assert.equal(t.bandeja.size, 1);
  await t.configurar(0, inicio + 200);
  t.reiniciar();
  await t.push({...activo, revision:200});
  assert.equal(t.bandeja.size, 0);
});

test('silencio de vacaciones y desconexión coexisten en la misma base', async () => {
  const t = telefono();
  t.reloj(inicio);
  await t.vacaciones({inicio:previsto, fin, mod:5});
  await t.configurar(100);
  t.reiniciar();
  await t.push(activo);
  assert.equal(t.bandeja.size, 0);
  await t.vacaciones({inicio:0, fin:0, mod:6});
  await t.push(activo);
  assert.equal(t.bandeja.size, 1);
  await t.vacaciones({inicio:previsto, fin, mod:7});
  assert.equal(t.bandeja.size, 0);
});

test('si falla el almacenamiento se conserva la revisión en memoria', async () => {
  const t = telefono(null);
  t.reloj(inicio);
  await t.configurar(0);
  await t.push(activo);
  assert.equal(t.bandeja.size, 0);
});

test('el envío real de la agenda respeta el horario y una baja concurrente', async () => {
  const t = telefono();
  const sesion = {inicio:'22:00', fin:'06:00'};
  const prefs = {desconexion:{dias:Array(7).fill(sesion), antes:15, desde:100}};
  const enviar = ahora => avisosDesconexion({}, 'America/Caracas', prefs, ahora - 60000, ahora)[0];
  await t.configurar(100);
  await t.push(enviar(previsto));
  assert.match(t.bandeja.get(tag).title, /10:00 PM/);
  await t.tocar(t.bandeja.get(tag));
  assert.equal(t.bandeja.size, 0);
  t.reloj(inicio);
  await Promise.all([t.push(enviar(inicio)), t.configurar(0)]);
  assert.equal(t.bandeja.size, 0);
  assert.match(t.mostrados[1].body, /6:00 AM/);
});
