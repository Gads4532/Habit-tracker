// Guarda la app en el teléfono para que abra sin internet.
// La página se pide a la red primero (así llegan las versiones nuevas) y, sin red, sale de la caché.
const CACHE = 'habitos-v2.59.0';
const CORE = ['./', './index.html', './plan-avisos.mjs', './revision-estudio.mjs', './buscar-ejercicios.mjs', './revision-pdf.mjs', './libro.mjs', './lector-libro.mjs', './vendor/anthropic-sdk-0.134.0.mjs', './manifest.webmanifest', './icon.svg', './icon-192.png', './icon-512.png', './icon-maskable-512.png'];

self.addEventListener('install', e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(CORE.map(url => new Request(url, {cache:'no-cache'})))));
});

// La app avisa «versión nueva lista» y, al tocar Actualizar, pide activarla.
self.addEventListener('message', e => { if (e.data === 'SKIP_WAITING') self.skipWaiting(); });

// Las ventanas de silencio y la revisión del horario sobreviven al cierre de la app.
const DESCONEXION = 'op-desconexion';
const metaLocal = new Map();
function silencioVigente(p, at) {
  if (!p) return false;
  return at < p.corte || (p.inicio > 0 && at >= p.inicio && at < p.fin) || (p.fin > 0 && Date.now() >= p.fin && at < p.fin);
}
function metaAvisos(clave, nuevo, aceptar) {
  return new Promise(fin => {
    const previoLocal = metaLocal.get(clave);
    if (nuevo && (!previoLocal || aceptar(nuevo, previoLocal))) metaLocal.set(clave, nuevo);
    const devolver = () => fin(metaLocal.get(clave));
    let r;
    try { r = indexedDB.open('avisos-recibidos', 1); } catch { devolver(); return; }
    r.onupgradeneeded = () => {
      const db = r.result;
      db.createObjectStore('recibidos', { autoIncrement: true });
      db.createObjectStore('meta', { keyPath: 'k' }).put({ k: 'desde', desde: Date.now() });
    };
    r.onerror = devolver;
    r.onsuccess = () => {
      const db = r.result, tx = db.transaction('meta', nuevo ? 'readwrite' : 'readonly'), store = tx.objectStore('meta');
      const leer = store.get(clave);
      leer.onsuccess = () => {
        // Si falló una escritura, la copia en memoria puede ser más reciente.
        const previo = leer.result, actual = metaLocal.get(clave);
        if (previo && (!actual || !aceptar(actual, previo))) metaLocal.set(clave, previo);
        else if (nuevo) store.put({ ...actual, k: clave });
      };
      tx.oncomplete = tx.onerror = tx.onabort = () => { db.close(); devolver(); };
    };
  });
}
const estadoSilencio = periodo => metaAvisos('vacaciones', periodo, (a, b) => a.cuenta !== b.cuenta || a.mod >= b.mod);
const estadoDesconexion = config => metaAvisos(DESCONEXION, config, (a, b) => a.ahora >= b.ahora);
function vigente(d, config) {
  const ahora = Date.now();
  if (!Number.isSafeInteger(d?.revision) || d.revision <= 0 || (config && config.revision !== d.revision) ||
      !Number.isSafeInteger(d.inicio) || !Number.isSafeInteger(d.fin) || d.inicio >= d.fin) return false;
  return d.desconexion === 'antes' ? ahora < d.inicio
    : d.desconexion === 'inicio' && ahora >= d.inicio && ahora < d.fin;
}
// Si llega un cambio mientras se muestra el aviso, se retira al terminar la entrega.
let turnoDesconexion = Promise.resolve();
function enOrden(fn) {
  const turno = turnoDesconexion.then(fn);
  turnoDesconexion = turno.catch(() => {});
  return turno;
}
self.addEventListener('message', e => {
  if (e.data?.tipo !== DESCONEXION) return;
  const {revision, ahora} = e.data;
  if (!Number.isSafeInteger(revision) || revision < 0 || !Number.isSafeInteger(ahora)) return;
  e.waitUntil(enOrden(async () => {
    const config = await estadoDesconexion({revision, ahora});
    for (const n of await self.registration.getNotifications({tag:DESCONEXION})) {
      if (n.tag === DESCONEXION && !vigente(n.data, config)) n.close();
    }
  }));
});
self.addEventListener('message', e => {
  if (e.data?.tipo !== 'silencio-vacaciones') return;
  e.waitUntil(estadoSilencio(e.data.periodo).then(async periodo => {
    if (!silencioVigente(periodo, Date.now())) return;
    for (const n of await self.registration.getNotifications({ includeTriggered: true })) {
      if (silencioVigente(periodo, n.showTrigger?.timestamp || Date.now())) n.close();
    }
  }));
});

self.addEventListener('activate', e => {
  // Billuyo y otras aplicaciones del mismo dominio conservan sus propias cachés.
  e.waitUntil(caches.keys().then(keys => Promise.all(keys.filter(k => k.startsWith('habitos-v') && k !== CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});

self.addEventListener('fetch', e => {
  if (e.request.method !== 'GET' || !e.request.url.startsWith(self.registration.scope)) return;
  e.respondWith(
    fetch(e.request, e.request.mode === 'navigate' ? {cache:'no-cache'} : {}).then(res => {
      const copy = res.clone();
      caches.open(CACHE).then(c => c.put(e.request, copy));
      return res;
    }).catch(() => caches.match(e.request).then(hit => hit || caches.match('./index.html')))
  );
});

// Notificaciones enviadas por la tarea programada (Web Push): llegan aunque la app esté cerrada.
self.addEventListener('push', e => {
  let d = {};
  try { d = e.data ? e.data.json() : {}; } catch { d = { body: e.data?.text() || '' }; }
  // Solo los avisos que lo solicitan incluyen una acción para apagar su tipo.
  const op = { body: d.body || '', icon: 'icon-192.png', badge: 'icon-192.png', tag: d.tag, data: { url: d.url || './', tag: d.tag || '', previsto: +d.previsto || Date.now() } };
  if (d.tag === DESCONEXION) {
    op.requireInteraction = d.desconexion === 'inicio';
    const {desconexion, inicio, fin, revision} = d;
    Object.assign(op.data, {desconexion, inicio, fin, revision});
  } else if (d.apagar) op.actions = [{ action: 'apagar', title: String(d.apagar).slice(0, 40) }];
  // Cada tipo se repite cada día con su tag (h-leer, resumen…): el de hoy reemplaza al de ayer en la bandeja, pero vuelve a
  // sonar y vibrar (sin renotify, Android lo cambia en silencio). renotify exige tag.
  if (d.tag) op.renotify = true;
  const entregar = async () => {
    const p = await estadoSilencio();
    if (silencioVigente(p, Date.now()) || silencioVigente(p, +d.previsto || Date.now())) return;
    if (d.tag === DESCONEXION && !vigente(d, await estadoDesconexion())) return;
    return Promise.all([self.registration.showNotification(d.title || 'Organización Personal', op), anotarRecibido(d.tag)]);
  };
  e.waitUntil(d.tag === DESCONEXION ? enOrden(entregar) : entregar());
});
// Cada aviso que llega se anota en este teléfono (IndexedDB, los últimos 30 días): la app solo dice que un aviso «lleva
// 3 días sin servir» si de verdad sonó esos días. Si algo falla, el aviso se muestra igual.
function anotarRecibido(tag) {
  if (!tag || typeof indexedDB === 'undefined') return Promise.resolve();
  return new Promise(fin => {
    try {
      const r = indexedDB.open('avisos-recibidos', 1);
      r.onupgradeneeded = () => { const db = r.result; db.createObjectStore('recibidos', { autoIncrement: true }); db.createObjectStore('meta', { keyPath: 'k' }).put({ k: 'desde', desde: Date.now() }); };
      r.onerror = () => fin();
      r.onsuccess = () => {
        const db = r.result, t = Date.now();
        try {
          const tx = db.transaction('recibidos', 'readwrite'), os = tx.objectStore('recibidos');
          os.add({ tag: String(tag).slice(0, 80), t });
          const c = os.openCursor();
          c.onsuccess = () => { const x = c.result; if (x && !(x.value?.t > t - 30 * 864e5)) { x.delete(); x.continue(); } };
          tx.oncomplete = tx.onerror = tx.onabort = () => { db.close(); fin(); };
        } catch { db.close(); fin(); }
      };
    } catch { fin(); }
  });
}
// Al tocarla se abre la app (o se trae al frente) en la pestaña que corresponde.
// 2.21.9 · El aviso del temporizador: «✓ Hecho» y «+5 min» funcionan desde la notificación. Trae la app al frente y le pide la acción;
// si estaba cerrada, la abre con ?temp=…&tk=… y la app la hace al cargar (una vez: el temporizador de esa clave).
function temporizadorClick(e, data) {
  const acc = e.action === 'hecho' || e.action === 'mas5' ? e.action : 'ver', k = String(data.k || '').slice(0, 300);
  return self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then(ws => {
    const w = ws.find(c => c.url.startsWith(self.registration.scope));
    if (w) return Promise.resolve(w.focus ? w.focus() : null).catch(() => null).then(() => w.postMessage({ temp: { acc, k } }));
    const u = new URL('./', self.registration.scope);
    u.searchParams.set('temp', acc); if (k) u.searchParams.set('tk', k);
    return self.clients.openWindow(u.href);
  });
}
self.addEventListener('notificationclick', e => {
  const data = e.notification.data || {};
  if (data.tag !== DESCONEXION || data.desconexion !== 'inicio' || !vigente(data)) e.notification.close();
  if (data.temp) { e.waitUntil(temporizadorClick(e, data)); return; }
  const u = new URL(data.url || './', self.registration.scope);
  // La app anota qué aviso abriste (n=…) para saber cuáles sirven; con «Apagar», apaga ese tipo (off=1).
  if (data.tag) u.searchParams.set('n', data.tag);
  if (data.tag && data.previsto) u.searchParams.set('previsto', data.previsto);
  if (e.action === 'apagar') u.searchParams.set('off', '1');
  const url = u.href;
  e.waitUntil(self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then(ws => {
    const w = ws.find(c => c.url.startsWith(self.registration.scope));
    if (w) { w.postMessage({ abrir: url }); return w.focus(); }
    return self.clients.openWindow(url);
  }));
});
