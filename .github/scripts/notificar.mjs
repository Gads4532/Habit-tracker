// Envía las notificaciones de Organización Personal. Lo ejecuta GitHub Actions cada 15 minutos (.github/workflows/notificaciones.yml).
// Lee las suscripciones (tabla push_subs) y el estado sincronizado de cada cuenta (tabla estados) en Supabase,
// calcula qué avisos tocan entre la última pasada y ahora, en la zona horaria de cada teléfono, y los envía con Web Push.
// 2.12: como mucho 4 al día (2 a 8 en Ajustes), lo que no tiene hora va junto al empezar tus ventanas, nada durante el enfoque,
// los eventos ni los bloques protegidos, y cada aviso da tu razón y una elección, sin XP ni imperativos (F8, F16, F21, F24).
import webpush from 'web-push';
import { avisos } from '../../plan-avisos.mjs';

const SUPA = 'https://vqxtxzmtrgsitgsxtvif.supabase.co';
const VAPID_PUBLIC = 'BCkSUFWA-q7GyyocviKZMTzTPNMvWGUNO-G_js0Y9zvBo5DtHoALCHHQIu5SoWc9ML1xaIO9JdPiP_DNG_FMito';
const KEY = process.env.SUPABASE_SERVICE_KEY, VAPID_PRIVATE = process.env.VAPID_PRIVATE_KEY;
if (!KEY || !VAPID_PRIVATE) { console.log('Faltan los secretos SUPABASE_SERVICE_KEY o VAPID_PRIVATE_KEY: no se envía nada.'); process.exit(0); }
webpush.setVapidDetails('https://gads4532.github.io/Habit-tracker/', VAPID_PUBLIC, VAPID_PRIVATE);

const H = { apikey: KEY, 'Content-Type': 'application/json', ...(KEY.startsWith('eyJ') ? { Authorization: 'Bearer ' + KEY } : {}) };
async function rest(path, opt = {}) {
  const r = await fetch(`${SUPA}/rest/v1/${path}`, { ...opt, headers: { ...H, ...(opt.headers || {}) }, signal: AbortSignal.timeout(20000) });
  if (!r.ok) {
    // Las instalaciones con el servicio de avisos de Supabase pueden no tener
    // la tabla de suscripciones antigua. No ocultar otros fallos de lectura.
    const codigo = (await r.json().catch(() => null))?.code;
    if (path === 'push_subs?select=*' && r.status === 404 && codigo === 'PGRST205') {
      console.log('La tabla de avisos anterior no está disponible. Se omite el envío antiguo.');
      return [];
    }
    throw new Error(`${path.split('?')[0]} ${r.status}`);
  }
  return r.status === 204 || r.headers.get('content-length') === '0' ? null : r.json().catch(() => null);
}

// ---------- Pasada
const ahora = Date.now();
const subs = await rest('push_subs?select=*');
const uids = [...new Set(subs.map(s => s.user_id))];
const estados = uids.length ? await rest(`estados?select=user_id,data&user_id=in.(${uids.join(',')})`) : [];
const datos = Object.fromEntries(estados.map(e => [e.user_id, e.data]));
let enviados = 0, esperan = 0;
// Cada cuenta va aparte: un estado raro, una cuenta que pide demasiado trabajo (tope de tiempo en avisos) o un envío que no
// responde (10 s cada uno, 30 s por cuenta) no frenan ni dejan sin avisos a las demás. Si aun así la pasada se alarga, las
// cuentas que no alcanzan esperan a la siguiente sin perder nada (su `ultimo` no cambia y la ventana llega hasta 2 h) y,
// como van primero las que llevan más tiempo sin pasada, nunca se quedan siempre las mismas al final.
const LIMITE = 180000, t0 = performance.now();
subs.sort((a, b) => (Date.parse(a.ultimo || '') || 0) - (Date.parse(b.ultimo || '') || 0));
for (const s of subs) {
  if (performance.now() - t0 > LIMITE) { esperan++; continue; }
  try {
    const desde = Math.max(s.ultimo ? Date.parse(s.ultimo) : ahora - 20 * 60000, ahora - 2 * 3600e3);
    let lista = [];
    try { lista = datos[s.user_id] ? avisos(datos[s.user_id], s.tz || 'UTC', s.prefs || {}, desde, ahora) : []; } catch (e) { console.error('Error al calcular los avisos:', e.message); }
    const filtro = `push_subs?endpoint=eq.${encodeURIComponent(s.endpoint)}`, envio0 = performance.now();
    let viva = true;
    for (const a of lista) {
      if (performance.now() - envio0 > 30000) { console.error('Error al enviar: el servicio de avisos de esta suscripción no responde; lo demás queda sin enviar.'); break; }
      try { await webpush.sendNotification({ endpoint: s.endpoint, keys: { p256dh: s.p256dh, auth: s.auth } }, JSON.stringify(a), { TTL: 3600, timeout: 10000 }); enviados++; }
      catch (e) { if (e.statusCode === 404 || e.statusCode === 410) { await rest(filtro, { method: 'DELETE' }); viva = false; break; } console.error('Error al enviar:', e.statusCode || e.message); }
    }
    if (viva) await rest(filtro, { method: 'PATCH', body: JSON.stringify({ ultimo: new Date(ahora).toISOString() }) });
  } catch (e) { console.error('Error con una suscripción:', e.message); }
}
console.log(`${subs.length} suscripciones, ${enviados} avisos enviados.`);
if (esperan) console.log(`${esperan} suscripciones quedan para la próxima pasada (esta se alargó).`);
