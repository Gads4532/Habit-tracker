// Motor común del navegador, del servidor y de GitHub Actions. No lee credenciales ni escribe en la cuenta.
// ---------- Fechas en la zona horaria de cada teléfono
// Un formateador por zona (crear uno por llamada costaba ~70 µs y se hacían miles por cuenta).
const FMT = new Map();
const fmtDe = tz => { let f = FMT.get(tz); if (!f) { f = new Intl.DateTimeFormat('en-CA', { timeZone: tz, year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }); FMT.set(tz, f); } return f; };
const partes = (ms, tz) => Object.fromEntries(fmtDe(tz).formatToParts(new Date(ms)).map(p => [p.type, p.value]));
const fechaEn = (ms, tz) => { const p = partes(ms, tz); return `${p.year}-${p.month}-${p.day}`; };
// Instante (ms) de una fecha y hora locales en tz.
const AMS = new Map();
function aMs(fecha, hm, tz) {
  const k = fecha + ' ' + hm + ' ' + tz; let v = AMS.get(k);
  if (v === undefined) { if (AMS.size > 50000) AMS.clear(); v = aMs0(fecha, hm, tz); AMS.set(k, v); }
  return v;
}
function aMs0(fecha, hm, tz) {
  const [y, m, d] = fecha.split('-').map(Number), [h, mi] = hm.split(':').map(Number);
  const guess = Date.UTC(y, m - 1, d, h, mi);
  const ajustar = ms => {
    const p = partes(ms, tz), comoUTC = Date.UTC(+p.year, +p.month - 1, +p.day, +p.hour, +p.minute);
    return ms + (guess - comoUTC);
  };
  // El cambio estacional puede caer entre la primera estimación y la hora local elegida.
  const inicial = ajustar(guess);
  if (inicial === guess) return inicial;
  const corregido = ajustar(inicial);
  // Si el reloj se saltó esa hora, usamos la alternativa posterior, como Date.
  if (corregido < inicial && ajustar(corregido) === inicial) return inicial;
  return corregido;
}
const wd = fecha => (new Date(fecha + 'T12:00Z').getUTCDay() + 6) % 7;   // 0 = lunes
const dias = (a, b) => Math.round((Date.parse(b + 'T12:00Z') - Date.parse(a + 'T12:00Z')) / 864e5);
const hora12 = hm => { if (!/^\d\d:\d\d$/.test(hm || '')) return ''; let [h, m] = hm.split(':').map(Number); const ap = h < 12 ? 'AM' : 'PM'; h = h % 12 || 12; return `${h}:${String(m).padStart(2, '0')} ${ap}`; };
const menos = (hm, min) => { const t = +hm.slice(0, 2) * 60 + +hm.slice(3) - min; return t < 0 ? '' : `${String(Math.floor(t / 60)).padStart(2, '0')}:${String(t % 60).padStart(2, '0')}`; };

// ---------- Textos (F8): tu razón y una elección; sin imperativos, sin XP y con tres opciones como mucho (Legault et al., 2011).
const sinPunto = t => String(t ?? '').trim().replace(/[\s.!?…]+$/, '');
const mayus = t => t ? t[0].toUpperCase() + t.slice(1) : '';
const minus = t => t && !/^\p{Lu}{2}/u.test(t) ? t[0].toLowerCase() + t.slice(1) : t;
const esUrl = t => /^https?:\/\//i.test(String(t || '').trim());
const hmOk = hm => /^([01]\d|2[0-3]):[0-5]\d$/.test(hm || '');
// «la 1:00 PM», «las 7:00 AM».
const art = hm => /^1:/.test(hora12(hm)) ? 'la' : 'las';
const delas = hm => `de ${art(hm)} ${hora12(hm)}`, alas = hm => `a ${art(hm)} ${hora12(hm)}`, sonlas = hm => `${art(hm) === 'la' ? 'es' : 'son'} ${art(hm)} ${hora12(hm)}`;
// El plan se escribe en primera persona («estoy cansado») y el aviso te lo dice a ti («estás cansado»).
const TU = { estoy: 'estás', tengo: 'tienes', puedo: 'puedes', quiero: 'quieres', voy: 'vas', soy: 'eres', hago: 'haces', siento: 'sientes', llego: 'llegas', salgo: 'sales', duermo: 'duermes', vuelvo: 'vuelves', necesito: 'necesitas', me: 'te', mi: 'tu', mis: 'tus', 'mí': 'ti', conmigo: 'contigo', yo: 'tú' };
const RE_TU = new RegExp(`(?<!\\p{L})(${Object.keys(TU).join('|')})(?!\\p{L})`, 'giu');
const aTi = t => String(t || '').replace(RE_TU, w => { const r = TU[w.toLowerCase()]; return /^\p{Lu}/u.test(w) ? mayus(r) : r; });
// «Dormir mejor» → «Para dormir mejor.»: la razón como un para qué.
const NO_VERBO = new Set(['lugar', 'hogar', 'mar', 'bar', 'par', 'azúcar', 'azar', 'placer', 'mujer', 'taller', 'collar', 'altar', 'pilar', 'lunar', 'pulgar', 'dólar', 'ayer', 'bienestar', 'carácter', 'líder', 'cáncer',
  'mártir', 'menester', 'militar', 'familiar', 'popular', 'particular', 'regular', 'similar', 'singular', 'peculiar', 'solar', 'escolar', 'celular', 'ejemplar', 'titular', 'auxiliar', 'circular']);
const razon = t => { t = aTi(sinPunto(t)); if (!t) return ''; const w = (t.match(/^\p{L}+/u) || [''])[0].toLowerCase();
  return (/^(para|por)\s/i.test(t) || !/(ar|er|ir|ír)(me|te|se|lo|la|le|nos)?$/.test(w) || NO_VERBO.has(w) ? mayus(t) : 'Para ' + minus(t)) + '.'; };
const DETERMINANTE = /^(el|la|los|las|un|una|unos|unas|tu|tus|su|sus|este|esta|estos|estas|ese|esa)\s/i;

function contextoHabito(h) {
  const senal = sinPunto(h.despuesDe), lugar = sinPunto(h.lugar);
  return [senal && (/^(despu[eé]s|al|antes|cuando|tras|en cuanto|apenas|nada m[aá]s)\b/i.test(senal) ? mayus(senal) : 'Después de ' + senal),
    lugar && (/^en\s/i.test(lugar) ? mayus(lugar) : 'En ' + lugar)].filter(Boolean).join(' · ');
}
// Hábito a su hora: lo que disfrutas delante, tu razón y tres salidas.
function cuerpoHabito(h) {
  const L = [], dis = aTi(sinPunto(h.disfrute));
  if (dis && !esUrl(dis)) L.push((/^con\s/i.test(dis) ? mayus(dis) : DETERMINANTE.test(dis) ? 'Con ' + minus(dis) : mayus(dis)) + '.');
  const r = razon(Array.isArray(h.beneficios) ? h.beneficios[0] : ''); if (r) L.push(r);
  const min = sinPunto(h.minima), preg = `¿Completo, la versión de 2 min${min ? ` (${min})` : ''} o lo mueves?`;
  // «Solo mientras…» solo si cabe en una frase corta (sin enlaces ni comas).
  const sm = aTi(sinPunto(h.soloMientras));
  if (sm && !esUrl(sm) && sm.length <= 40 && !/[,;:.!?/]/.test(sm) && [...L, preg].join(' ').length + sm.length <= 140) L.splice(dis ? 1 : 0, 0, `Solo mientras lo haces: ${minus(sm)}.`);
  const contexto = contextoHabito(h);
  return [contexto && contexto + '.', ...L, preg].filter(Boolean).join(' ');
}
// Plan para volver (F1): «Si a las 7:00 AM estás cansado, entonces: Leer 1 página.» Si Hábitos ya lo pasó a segunda
// persona (rt.siTu), se usa ese, para que el aviso diga lo mismo que la tarjeta.
function cuerpoPlan(h, rt) {
  const si = minus(sinPunto(rt.siTu) || aTi(sinPunto(rt.si))), ent = sinPunto(rt.entonces) || sinPunto(h.minima) || h.nombre;
  const contexto = contextoHabito(h);
  const plan = si ? `Si ${alas(rt.hora)} ${si}, entonces: ${ent}. Cuenta igual para la racha.` : `${mayus(alas(rt.hora))}: ${ent}. Cuenta igual para la racha.`;
  return contexto ? contexto + '. ' + plan : plan;
}

// ---------- Fechas y hábitos
const masDias = (fecha, n) => new Date(Date.parse(fecha + 'T12:00Z') + n * 864e5).toISOString().slice(0, 10);
const aMin = hm => +hm.slice(0, 2) * 60 + +hm.slice(3);
const deMin = m => { m = ((m % 1440) + 1440) % 1440; return `${String(Math.floor(m / 60)).padStart(2, '0')}:${String(m % 60).padStart(2, '0')}`; };
const ts = x => typeof x === 'number' ? (x < 1e11 ? x * 1000 : x) : (Date.parse(x || '') || 0);
// Mismos límites inclusivos que en la app, también al reconstruir avisos pasados.
function mpVigente(h, dia) {
  const fase = h?.mp;
  if (!fase) return true;
  if (!fase.desde || dia < fase.desde || (fase.hasta && dia > fase.hasta)) return false;
  return !Array.isArray(fase.pausas) || !fase.pausas.some(p => p?.de && p.de <= dia && (!p.a || dia <= p.a));
}
// Como hbSemanaEn e isSched en la app. Solo «desde» añade un día que antes no tocaba.
function hbSemanaEn(h, fecha, dia) {
  const regla = h.horarioSemanal?.[dia];
  if (typeof regla?.h !== 'string' || !hmOk(regla.h) || !Number.isInteger(regla.min) || regla.min < 1 || regla.min > 720) return null;
  return !regla.desde || fecha >= regla.desde ? regla : null;
}
// Los cambios de intervalo se aplican desde el día de edición.
// Las excepciones puntuales conservan prioridad sobre la regla general.
function hbEnIntervalo(h,d,semana) {
  const aplicar=(n,de)=>Math.round((Date.parse(d+'T12:00Z')-Date.parse(de+'T12:00Z'))/86400000)%n===0;
  if (h.intervalo?.n>=2 && h.intervalo.n<=30 && d>=h.intervalo.de) return aplicar(h.intervalo.n,h.intervalo.de);
  const tramo=Array.isArray(h.intervalosAnteriores) && h.intervalosAnteriores.find(x=>x && x.de<=d && d<x.hasta);
  if (!tramo) return semana;
  return tramo.n?aplicar(tramo.n,tramo.de):tramo.dias?.includes((new Date(d+'T12:00').getDay()+6)%7) ?? semana;
}
const programado = (h, fecha, dia = wd(fecha)) => mpVigente(h, fecha) && (h.diasPuntuales?.[fecha] === true ||
  hbEnIntervalo(h,fecha,!Array.isArray(h.dias) || h.dias.includes(dia) || !!hbSemanaEn(h, fecha, dia)?.desde));
// 2.22.5 (W) · «N días por semana» (h.semana): con la semana (lunes a domingo) cumplida, el resto de la semana cuenta como protegido.
const HST = new WeakMap();
const semCumplida = (st, h, fecha) => {
  const n = Math.round(+h.semana); if (!st || !(n >= 1 && n <= 6)) return false;
  const L = st.log?.[h.id] || {}; if (L[fecha] === 'full' || L[fecha] === 'min') return false;
  const lun = masDias(fecha, -wd(fecha)); let c = 0, dd = 0;
  for (let i = 0; i < 7; i++) { const d = masDias(lun, i); if ((h.creado && d < h.creado) || !mpVigente(h, d)) continue; dd++; const m = L[d]; if (m === 'full' || m === 'min' || m === 'just' || (Array.isArray(h.protegidos) && h.protegidos.includes(d))) c++; }
  return dd > 0 && c >= Math.min(n, dd);
};
// Un hábito con tipo de meta (h.tipoMeta) que ese día ya no se puede cumplir (dijiste No, o pasaste del máximo): sin aviso.
const mtCerrada = (st, h, fecha) => {
  const m = h.tipoMeta; if (!st || !m || typeof m !== 'object' || !['antes', 'despues', 'si', 'max', 'min'].includes(m.tipo)) return false;
  const L = st.log?.[h.id]?.[fecha]; if (L === 'full' || L === 'min') return false;
  const r = st.logMeta?.[h.id]?.[fecha]; if (!r || typeof r !== 'object') return false;
  return r.h === false || (m.tipo === 'max' && typeof r.v === 'number' && r.v > (+m.n || 0));
};
const protegidoSem = (h, fecha) => (Array.isArray(h.protegidos) && h.protegidos.includes(fecha)) || semCumplida(HST.get(h), h, fecha);
const protegido = (h, fecha) => protegidoSem(h, fecha) || mtCerrada(HST.get(h), h, fecha);
const HORAS = new WeakMap(), MAX_HORAS = 24, MAX_HAB = 150;
const horasDe = h => { let v = HORAS.get(h); if (!v) { v = [...new Set((Array.isArray(h.horas) ? h.horas : []).filter(hmOk))].sort().slice(0, MAX_HORAS); HORAS.set(h, v); } return v; };
// Misma herencia que hbParaDia. Un vacío oculta el detalle solo ese día y null recupera el habitual.
function habitosDe(st, fecha) {
  return (Array.isArray(st.habits) ? st.habits : []).filter(h => h && !h.archivado && typeof h === 'object' && typeof h.id === 'string').slice(0, MAX_HAB).map(h => {
    const campos = fecha && h.detallesDia?.[fecha];
    if (campos) {
      h = { ...h };
      for (const k of ['nombre', 'lugar', 'despuesDe', 'minima']) {
        const x = campos[k];
        if (typeof x?.valor !== 'string' || !Number.isSafeInteger(x.en) || x.en <= 0) continue;
        const valor = x.valor.trim();
        if (k !== 'nombre' || valor) h[k] = valor;
      }
    }
    HST.set(h, st);
    return h;
  });
}
const acota = (x, n) => Array.isArray(x) ? x.filter(y => y && typeof y === 'object').slice(0, n) : [];
// Aviso que se retira (F21): a diario las semanas 1–3, en días alternos (de los que tocan) las semanas 4–6 y, después,
// solo si el hábito baja del 70 % en sus últimos 14 días. Con h.avisoDiario (la persona lo pidió) vuelve a diario.
function tasaBaja(st, h, fecha) {
  let n = 0, hechos = 0;
  for (let i = 0, k = masDias(fecha, -1); i < 120 && n < 14 && (!h.creado || k >= h.creado); i++, k = masDias(k, -1)) {
    if (!programado(h, k) || protegidoSem(h, k) || vacDiaSrv(st, k)) continue;   // 2.22.5 (W) · un «No» de días anteriores sí cuenta · 2.25.3 (VAC)
    const m = st.log?.[h.id]?.[k]; if (m === 'just') continue;
    n++; if (m === 'full' || m === 'min') hechos++;
  }
  return !n || hechos / n < 0.7;
}
function faseAviso(st, h, fecha) {
  if (h.avisoDiario) return true;
  if (!/^\d{4}-\d\d-\d\d$/.test(h.creado || '')) return tasaBaja(st, h, fecha);
  const edad = dias(h.creado, fecha);
  if (edad < 21) return true;
  if (edad < 42) { let n = 0; for (let k = masDias(h.creado, 21); k < fecha; k = masDias(k, 1)) if (programado(h, k)) n++; return n % 2 === 0; }
  return tasaBaja(st, h, fecha);
}
const FASE = new WeakMap();
const faseDe = (st, h, fecha) => { let m = FASE.get(h); if (!m) FASE.set(h, m = new Map()); if (!m.has(fecha)) m.set(fecha, faseAviso(st, h, fecha)); return m.get(fecha); };
// La franja de un aviso abierto: la última hora del hábito que ya había pasado al abrirlo.
const franjaDe = (hs, fecha, t, tz) => { let f = hs[0]; for (const hm of hs) if (aMs(fecha, hm, tz) <= t + 5 * 60000) f = hm; return f; };
// Un aviso ignorado 3 días seguidos en la misma franja se pausa (F16): salió de verdad ese día (dentro del tope, fuera de
// los silencios y con su tipo encendido), no lo abriste y no marcaste el hábito en 30 min. Un día hecho a una hora que no
// consta cuenta como útil; tras «Mover», «Dejarlo» o volver a encenderlo (h.avisoReinicio) se cuenta de nuevo.
// Solo cuentan los días desde que la app anota los avisos que abres (enfoque.avisosDesde).
function pausado(C, h, hm, fecha) {
  if (C.sim) return false;
  const { st, tz } = C, desdeAv = st.enfoque?.avisosDesde, tag = 'h-' + h.id;
  if (!/^\d{4}-\d\d-\d\d$/.test(desdeAv || '')) return false;
  let n = 0;
  for (let i = 1, e = masDias(fecha, -1); i <= 21; i++, e = masDias(e, -1)) {
    if (e < desdeAv || (h.avisoReinicio && e < h.avisoReinicio) || (h.creado && e < h.creado)) break;
    if (vacDiaSrv(st, e) || !programado(h, e) || (h.retomar?.d === e && h.retomar.hora === hm) || !faseDe(st, h, e)) continue;
    const hs = horariosPasados(C, e).get(h.id)?.horas;
    if (!hs?.includes(hm)) continue;
    const m = st.log?.[h.id]?.[e];
    if (m === 'skip' || m === 'just') continue;
    const slot = aMs(e, hm, tz);
    if (m === 'full' || m === 'min') {
      const he = ts(h.hechoEn);
      if (!he || fechaEn(he, tz) !== e) return false;
      if (he < slot) continue;
      if (he - slot <= 30 * 60000) return false;
    }
    if (abiertosDe(C, tag, e).some(t => franjaDe(hs, e, t, tz) === hm)) return false;
    if (!salio(C, e, tag + '@' + hm)) continue;
    if (++n >= 3) return true;
  }
  return false;
}
// Lo mismo para los avisos diarios de hora fija que no son de un hábito: el resumen, «Tu día aún no tiene hora» y el lote de
// cada ventana. No se pausan la hora de soltar el teléfono (lo útil es no tocarlo) ni los semanales (lunes y viernes).
// Tras «Dejarlo», «Mover» o volver a encender su tipo, la app anota enfoque.avisosReinicio[franja o tipo] = hoy.
// Solo desde enfoque.avisosFijasDesde: el primer día completo en que el teléfono anotó lo que le llega, para que Enfoque pueda
// decirlo («lleva 3 días sin servir») con su salida. Una app que aún no lo anota nunca ve pausas de estos tipos.
function pausaFija(C, fecha, franja, tags, tipos, util) {
  if (C.sim) return false;
  const E = C.st.enfoque || {}, desdeAv = E.avisosDesde, desdeF = E.avisosFijasDesde, R = E.avisosReinicio && typeof E.avisosReinicio === 'object' ? E.avisosReinicio : {};
  if (!/^\d{4}-\d\d-\d\d$/.test(desdeAv || '') || !/^\d{4}-\d\d-\d\d$/.test(desdeF || '')) return false;
  const reinicio = [R[franja], ...tipos.map(k => R[k])].filter(x => /^\d{4}-\d\d-\d\d$/.test(x || '')).sort().pop() || '';
  let n = 0;
  for (let i = 1, e = masDias(fecha, -1); i <= 21; i++, e = masDias(e, -1)) {
    if (e < desdeAv || e < desdeF || e < reinicio) break;
    if (vacDiaSrv(C.st, e)) continue;   // 2.25.3 (VAC)
    if (tags.some(t => abiertosDe(C, t, e).length) || util?.(e)) return false;
    if (!salio(C, e, franja)) continue;
    if (++n >= 3) return true;
  }
  return false;
}
// Los avisos abiertos (enfoque.avisosAbiertos), por tipo y día: una sola pasada por cuenta.
function abiertosDe(C, tag, e) {
  if (!C.ab) { C.ab = new Map(); for (const x of acota(C.st.enfoque?.avisosAbiertos, 200).slice(-60)) if (typeof x.tag === 'string') { const k = x.tag + '|' + x.d; if (!C.ab.has(k)) C.ab.set(k, []); C.ab.get(k).push(+x.t || 0); } }
  return C.ab.get(tag + '|' + e) || [];
}
// ¿Salió de verdad ese aviso el día e? Se recalcula ese día tal como se envió (sin pausas, con su agenda o la que guardó su
// historial) y solo cuenta si salió con seguridad: lo marcado a una hora que no consta ocupa su sitio del tope, pero no se da
// por enviado. Un día por cuenta y pasada.
function salio(C, e, franja) { return simDia(C, e).some(a => a.franja === franja && a.seguro); }
function simDia(C, e) {
  const M = C.memo || (C.memo = new Map());
  if (!M.has(e)) { const fin = aMs(masDias(e, 1), '00:00', C.tz); M.set(e, planDia({ ...C, desde: fin, ahora: fin, sim: true }, e)); }
  return M.get(e);
}
// Que el estado de una cuenta (lo escribe cada teléfono) no pueda comerse el tiempo de las demás.
const PRESUPUESTO = 8000;
function presupuesto(C) { if (performance.now() - C.t0 > PRESUPUESTO) { const e = new Error('el estado de esta cuenta pide demasiado trabajo'); e.presupuesto = true; throw e; } }

// ---------- La agenda de un día. Cada cosa trae la hora en que entró (it.alta, la pone la app; sin ella, la hora en que se
// organizó), para no contar lo que aún no existía; lo que se movió o se quitó después de su aviso queda en A.antes con la hora
// en que dejó de valer (hasta), para que lo ya enviado siga contando. Un día pasado sin su agenda usa la de su historial.
const altaDe = (it, org) => +it?.alta > 1e11 ? +it.alta : +it?.alta > 0 ? 1 : +org || 0;
// 2.16 (B) · Bloques de tiempo (enfoque.bloquesT): el de un día que aún no está en su agenda (la app no se abrió ese día) entra igual,
// como ítem { id: 'bt:'+id, tipo: 'bt' } con su hora y sus minutos (salvo si se quitó de la agenda de ese día); el de la agenda lee
// su bloque (nombre y hora; si se borró o se movió de día, no avisa). Avisa como cualquier cosa de la Agenda con hora (tipo «Agenda
// del día», 10 minutos antes, una vez, con los silencios, el tope y las pausas de siempre): «{hora} · Bloque de tiempo · {t}» y en el
// cuerpo los dos primeros nombres de lo de dentro y «¿Empiezas, lo mueves o lo dejas?». Sin XP. A la defensiva: lo mal formado no cuenta.
const btTx = v => typeof v === 'string' ? v.replace(/\s+/g, ' ').trim() : '';
const btDe = (E, fecha) => acota(E && E.bloquesT, 300).filter(b => typeof b.id === 'string' && b.id && b.fecha === fecha && hmOk(b.h) && +b.min > 0);
function btFaltan(E, A, fecha) {
  try {
    const ya = new Set(acota(A?.items, 80).filter(it => it.tipo === 'bt').map(it => it.ref)), oc = new Set(Array.isArray(A?.ocultos) ? A.ocultos : []);
    return btDe(E, fecha).filter(b => !ya.has(b.id) && !oc.has(b.id)).slice(0, 20).map(b => ({ id: 'bt:' + b.id, tipo: 'bt', ref: b.id, t: btTx(b.t) || 'Bloque de tiempo', h: b.h,
      min: Math.min(720, Math.round(+b.min)), hecho: false, enFuente: true, org: +b.creado > 1e11 ? +b.creado : 1, alta: +b.creado > 0 ? +b.creado : 0 }));
  } catch { return []; }
}
// 2.21.4 (I) · El nombre vivo de la iniciativa de un bloque: la de ese día en iniciativas4 o, si no, la del plan de ese día.
function btIniVivo(E, fecha, ref) {
  try { if (!E || typeof fecha !== 'string' || !fecha || typeof ref !== 'string') return '';
    const I = E.iniciativas4; if (I && I.dia === fecha) return btTx(acota(I.items, 12).find(x => x && x.k === ref)?.t);
    return btTx(planDe(E, fecha)?.ini?.[ref]?.t); } catch { return ''; }
}
function btCuerpoAviso(C, b) {
  const st = C.st, T = acota(st.tareas?.items, 2000), H = habitosDe(st, b.fecha);
  const nombre = i => i.tipo === 'tarea' ? btTx(T.find(x => x.id === i.ref)?.titulo) || btTx(i.t) : i.tipo === 'habito' ? btTx(H.find(h => h.id === i.ref)?.nombre) || btTx(i.t) : i.tipo === 'ini' ? btIniVivo(st.enfoque, b?.fecha, i.ref) || btTx(i.sub) || btTx(i.t) : btTx(i.t);
  const L = acota(b?.items, 30).filter(i => !enPausa(C, b.fecha, i) && (i.tipo !== 'habito' || mpVigente(H.find(h => h.id === i.ref), b.fecha))).map(nombre).map(sinPunto).filter(Boolean).slice(0, 2);
  return `${L.length ? L.join(' · ') + '. ' : ''}¿Empiezas, lo mueves o lo dejas?`;
}
// 2.17 (O) · El plan de un día: agendaPlanes[fecha] o agendaPlan de esa fecha; si están los dos, el organizado más tarde (empate: agendaPlanes).
const planDe = (E, f) => { const X = E && E.agendaPlanes && typeof E.agendaPlanes === 'object' && !Array.isArray(E.agendaPlanes) ? E.agendaPlanes[f] : null;
  const p = X && typeof X === 'object' && Array.isArray(X.items) ? { ...X, fecha: f } : null, q = E?.agendaPlan?.fecha === f && Array.isArray(E.agendaPlan.items) ? E.agendaPlan : null;
  return !p ? q : !q ? p : (+q.organizado || 0) > (+p.organizado || 0) ? q : p; };
// 2.20.2 · Hábitos encadenados («Después de…» el hábito previo; solo el primero de la rutina lleva hora). Como la app: el previo es el
// elegido (despues = id) o, dentro de una rutina, el anterior en su orden; '0' = a su hora. En la agenda, un hábito encadenado toma la hora del
// previo más su duración (nunca su hora propia, que puede ser vieja); sin agenda, su aviso sale a la hora del primero más las duraciones.
const HAB_MIN = h => +h?.min > 0 && Number.isFinite(+h.min) ? Math.round(+h.min) :
  h?.modo === 'tiempo' ? Math.max(1, Math.min(720, Math.round(+h.meta || 1))) : 15;
// Quién va después de quién entre unos hábitos (refs, en orden), igual que la app (hbCadenaRefs): el elegido si está; en una rutina, el
// anterior que sí esté; sin vueltas (se corta la primera, en el mismo orden); varios después del mismo, uno detrás de otro.
// 2.21 (M) · Los hábitos de una rutina en su orden (`orden`; sin él, el de la lista), como hbHijosOrd en la app.
function hijosOrd(H, rid) { const ix = new Map(H.map((x, i) => [x, i])), o = (x, i) => typeof x?.orden === 'number' && Number.isFinite(x.orden) ? x.orden : 1e6 + i; return H.filter(x => x && !x.rutina && x.padre === rid).sort((a, b) => o(a, ix.get(a)) - o(b, ix.get(b)) || ix.get(a) - ix.get(b)); }
function cadenaPrev(H, refs) {
  const hab = id => H.find(x => x.id === id && !x.rutina), en = new Set(refs), P = new Map();
  for (const r of refs) {
    const h = hab(r); if (!h) continue;
    const d = typeof h.despues === 'string' ? h.despues : ''; if (d === '0') continue;
    const ex = d && d !== h.id ? hab(d) : null;
    if (ex) { if (en.has(ex.id)) P.set(r, { p: ex.id, auto: false }); continue; }
    if (typeof h.padre === 'string' && h.padre) { const L = hijosOrd(H, h.padre); for (let i = L.indexOf(h) - 1; i >= 0; i--) if (en.has(L[i].id)) { P.set(r, { p: L[i].id, auto: true }); break; } }
  }
  const sinVueltas = () => { for (const [r, x] of [...P]) { let p = x.p, n = 0; while (p && n++ < 80) { if (p === r) { P.delete(r); break; } p = P.get(p)?.p; } } };
  sinVueltas();
  const idx = r => H.findIndex(x => x.id === r);
  for (let v = 0; v < refs.length + 5; v++) {
    const hijos = new Map(); for (const [r, x] of P) { if (!hijos.has(x.p)) hijos.set(x.p, []); hijos.get(x.p).push(r); }
    const g = [...hijos.values()].find(L => L.length > 1); if (!g) break;
    g.sort((a, b) => (P.get(b).auto ? 1 : 0) - (P.get(a).auto ? 1 : 0) || idx(a) - idx(b));
    for (let k = 1; k < g.length; k++) P.set(g[k], { p: g[k - 1], auto: P.get(g[k]).auto });
  }
  sinVueltas();
  return P;
}
// El minuto (local) en que se hizo hoy un hábito: null = sin marcar; { min: null } = marcado sin hora conocida.
function marcaMin(C, fecha, h) {
  const v = h && C.st.log?.[h.id]?.[fecha]; if (!v) return null;
  const de = t => +t > 0 && fechaEn(+t, C.tz) === fecha ? +t : 0;
  const ms = (['full', 'min'].includes(v) && de(ts(h.hechoEn))) || de(ts(h.marcaEn));
  if (!ms) return { min: null };
  const p = partes(ms, C.tz); return { min: Math.ceil(+p.hour * 60 + +p.minute + (ms % 60000) / 60000) };
}
// En la agenda: un encadenado toma la hora del previo más su duración o, si el previo se hizo más tarde, la hora en que se hizo.
function cadenaAg(C, fecha, items) {
  const H = habitosDe(C.st), hab = items.filter(it => it && it.tipo === 'habito' && !it.hist && !it.fantasma && typeof it.ref === 'string'), por = new Map(), prev = new Map();
  for (const it of hab) if (!por.has(it.ref)) por.set(it.ref, it);
  for (const [r, x] of cadenaPrev(H, [...por.keys()])) { const it = por.get(r), p = por.get(x.p); if (it && !it.horaHoy && p && p !== it) prev.set(it, p); }
  const memo = new Map();
  const ef = (it, n) => { if (memo.has(it)) return memo.get(it); const p = prev.get(it); if (!p || n > 80) return hmOk(it.h) ? it.h : ''; memo.set(it, hmOk(it.h) ? it.h : '');
    const ph = ef(p, n + 1), mk = marcaMin(C, fecha, H.find(x => x.id === p.ref));
    let m = hmOk(ph) ? aMin(ph) + Math.max(1, Math.round(+p.min || 30)) : null;
    if (mk && mk.min !== null) m = m === null ? mk.min : Math.max(m, mk.min);
    const v = m === null ? '' : deMin(Math.min(m, 23 * 60 + 55)); memo.set(it, v); return v; };
  return items.map(it => prev.has(it) ? { ...it, h: ef(it, 0), cad: 1, prevRef: prev.get(it).ref } : it);
}
// Las reglas se aplican al día local de la actividad, incluso al leer planes futuros o simular días anteriores.
function pausasDe(C, fecha) {
  if (C.pausasAgenda.has(fecha)) return C.pausasAgenda.get(fecha);
  const claves = new Set(), dia = wd(fecha), reglas = C.st.enfoque?.agPausas;
  for (const [id, r] of Object.entries(reglas && typeof reglas === 'object' && !Array.isArray(reglas) ? reglas : {})) {
    if (!/^[\w-]{1,100}$/.test(id) || id === '__proto__' || !r || r.baja || !r.clave || typeof r.clave !== 'string' ||
        !Number.isFinite(r.m) || r.m <= 0 || !fechaOk(r.desde) || fecha < r.desde || (r.hasta && (!fechaOk(r.hasta) || fecha > r.hasta)) ||
        !Array.isArray(r.dias) || !r.dias.every(n => Number.isInteger(n) && n >= 0 && n <= 6) || (r.dias.length && !r.dias.includes(dia))) continue;
    claves.add(r.clave);
  }
  if (claves.size) {
    for (const h of habitosDe(C.st, fecha)) if (h.padre && claves.has('rutina:' + h.padre)) claves.add('habito:' + h.id);
    // Propagar solo hacia los descendientes, incluso cuando falta el original. Set evita ciclos y duplicados.
    if ([...claves].some(k => k.startsWith('tarea:'))) {
      const hijos = new Map();
      for (const t of acota(C.st.tareas?.items, 2000)) {
        if (!t.id) continue;
        if (t.serieAgenda && claves.has('tarea:' + t.serieAgenda)) claves.add('tarea:' + t.id);
        if (!t.origen) continue;
        const k = 'tarea:' + t.origen;
        if (!hijos.has(k)) hijos.set(k, []);
        hijos.get(k).push('tarea:' + t.id);
      }
      for (const k of claves) for (const hijo of hijos.get(k) || []) claves.add(hijo);
    }
  }
  C.pausasAgenda.set(fecha, claves);
  return claves;
}
function enPausa(C, fecha, it) {
  const claves = pausasDe(C, fecha);
  if (!claves.size) return false;
  if (it.tipo === 'libre') return claves.has('libre:' + (it.esp ? 'esp:' + it.esp : it.serieAgenda ? 'serie:' + it.serieAgenda : it.id));
  if (claves.has(it.tipo + ':' + it.ref)) return true;
  if (it.tipo !== 'tarea') return false;
  // El plan de la víspera puede referirse a la ocurrencia anterior, ya terminada.
  const actual = tareaAplicable(acota(C.st.tareas?.items, 2000), it.ref, fecha);
  return !!actual && claves.has('tarea:' + actual.id);
}
// La agenda representa la primera hora del hábito. Moverla solo cambia esa cita de ese día.
// Los pasos siguientes se recalculan a partir del inicio y la duración de cada fila.
function horariosHabitos(C, fecha, H) {
  const E = C.st.enfoque || {}, A = E.agendaHoy?.fecha === fecha ? E.agendaHoy : null;
  const P = A?.organizado ? null : planDe(E, fecha);
  const dia = wd(fecha);
  const posiciones = C.st.calendario?.dias?.[fecha] || {};
  const filas = new Map(), items = [], horarios = new Map();
  for (const it of agendaDe0(C, fecha).items) {
    if (it.tipo === 'habito' && !it.fantasma && !filas.has(it.ref)) filas.set(it.ref, it);
  }
  for (const h of H) {
    if (h.rutina || h.archivado || (h.creado && h.creado > fecha) || !programado(h, fecha, dia) || protegido(h, fecha)) continue;
    const clave = 'habito:' + h.id;
    // Quitar se guarda con fecha positiva y deshacer con fecha negativa. Gana la más reciente.
    const marcas = [A?.quit?.[clave], P?.quit?.[clave], E.agQuitHist?.[fecha]?.[clave]];
    const quit = marcas.reduce((a, b) => Math.abs(+b) > Math.abs(a) ? +b : a, 0);
    if (quit > 0 || pausasDe(C, fecha).has(clave) || ['just', 'skip'].includes(C.st.log?.[h.id]?.[fecha])) continue;
    const it = filas.get(h.id), habitual = horasDe(h)[0] || '';
    // La semana cambia solo la primera cita. Una regla restablecida conserva el sello, sin hora ni minutos.
    const regla = hbSemanaEn(h, fecha, dia);
    const base = regla?.h || habitual;
    // hf es la hora original que vio la agenda. Una fila automática sigue la plantilla si esta cambió.
    const fija = it?.horaHoy || it?.hist;
    const movida = it && (fija || (!it.cad && it.h !== (it.hf ?? habitual))) && (it.h === '' || hmOk(it.h));
    const pos = posiciones['hab:' + h.id], enCalendario = hmOk(pos?.h);
    const inicio = fija && movida ? it.h : enCalendario ? pos.h : movida ? it.h : base;
    const min = ((it?.minMan || it?.hist) && +it.min) || +pos?.min || regla?.min ||
      +it?.min || +h.duracionesHora?.[inicio] || +h.duracionesHora?.[habitual] || HAB_MIN(h);
    items.push({ tipo: 'habito', ref: h.id, h: inicio, min, horaHoy: fija || enCalendario });
  }
  // Una rutina movida desde el calendario recoloca los pasos sin hora propia.
  const rutinas = C.st.calMas?.dias?.[fecha];
  if (rutinas) {
    const por = new Map(items.map(f => [f.ref, f]));
    for (const r of H.filter(h => h.rutina)) {
      const horario = rutinas['rutina:' + r.id];
      if (!hmOk(horario?.h)) continue;
      let cursor = aMin(horario.h);
      for (const h of hijosOrd(H, r.id)) {
        const f = por.get(h.id); if (!f) continue;
        if (f.horaHoy) {
          if (!hmOk(f.h)) continue;
          cursor = aMin(f.h);
        }
        if (cursor >= 1440) break;
        f.h = deMin(cursor); f.horaHoy = true;
        cursor += Math.max(1, Math.round(+f.min || 15));
      }
    }
  }
  const porId = new Map(H.map(h => [h.id, h]));
  for (const it of cadenaAg(C, fecha, items)) {
    if (it.cad) horarios.set(it.ref, { horas: it.h ? [it.h] : [], previo: porId.get(it.prevRef) });
    else {
      const horas = horasDe(porId.get(it.ref));
      horarios.set(it.ref, { horas: [...new Set([it.h, ...horas.slice(1)].filter(Boolean))].sort() });
    }
  }
  return horarios;
}
// La pausa y la simulación deben consultar las mismas horas de ese día, incluso si se movió una cita.
function horariosPasados(C, fecha) {
  const M = C.horariosPasados;
  if (!M.has(fecha)) M.set(fecha, horariosHabitos({ ...C, sim: true }, fecha, habitosDe(C.st, fecha)));
  return M.get(fecha);
}
// Cada hábito lo avisa «Hora de cada hábito», nunca además «Agenda del día» diez minutos antes.
const agendaDe = (C, fecha) => { const A = agendaDe0(C, fecha); A.items = (A.items || []).filter(it => it && it.tipo !== 'habito' && !enPausa(C, fecha, it)); return A; };
const agendaDe0 = (C, fecha) => {
  const E = C.st.enfoque || {}, A = E.agendaHoy?.fecha === fecha ? E.agendaHoy : null, P = planDe(E, fecha);
  const deA = acota(A?.items, 80).map(it => ({ ...it, enFuente: true, org: altaDe(it, A.organizado) })).concat(btFaltan(E, A, fecha));
  const fant = acota(A?.antes, 30).filter(x => hmOk(x.h) && +x.hasta > 0).map(x => ({ ...x, id: x.id || x.ref, enFuente: true, org: altaDe(x, A.organizado), fantasma: +x.hasta }));
  const orgAt = [A?.primero, A?.organizado, P?.organizado].map(x => +x || 0).filter(Boolean).map(x => x < 1e11 ? 1 : x);
  const base = { organizadoEn: orgAt.length ? Math.min(...orgAt) : 0 };
  if (!A && !P && C.sim) {
    const H = acota(E.agendaHist?.[fecha], 80);
    return { ...base, items: H.map((it, i) => ({ ...it, id: 'h' + i, enFuente: false, hist: true, org: 1 })), organizado: (E.dias?.[fecha]?.agenda || 0) > 0 };
  }
  if (!P || A?.organizado) return { ...base, items: [...deA, ...fant], organizado: !!A?.organizado };
  const clave = it => it.tipo + ':' + (it.tipo === 'libre' ? it.id : it.ref), ya = new Set(acota(P.items, 80).map(clave));
  return { ...base, items: [...acota(P.items, 80).map(it => ({ ...it, enFuente: !['ini', 'prio'].includes(it.tipo), org: altaDe(it, P.organizado) })), ...deA.filter(it => !ya.has(clave(it))), ...fant], organizado: true };
};
// Prioridades de un día: las del teléfono si son de ese día; si no, las que se eligieron la víspera (agendaPlan.prios, en orden; de un
// teléfono de antes, la rana).
const prioPlan = P => { const L = acota(P?.prios, 30).filter(x => typeof x.t === 'string' && x.t.trim()); return L.length ? L.map(x => ({ id: x.id, t: x.t, hecho: false })) : P?.rana?.t ? [{ id: P.rana.id, t: P.rana.t, hecho: false }] : null; };
const prioDe = (E, fecha) => E.prioridades?.fecha === fecha ? acota(E.prioridades.items, 20) : planDe(E, fecha) ? prioPlan(planDe(E, fecha)) : null;
// Igual que tareaViva al aplicar el plan antes de abrir la aplicación ese día.
function tareaAplicable(T, id, fecha) {
  let tarea = T.find(x => x.id === id);
  for (let i = 0; tarea?.hecha && tarea.repite && i < 60; i++) {
    const siguiente = T.find(x => x.origen === tarea.id);
    if (!siguiente || (siguiente.fecha && siguiente.fecha > fecha)) break;
    tarea = siguiente;
  }
  return tarea;
}
// La fuente de cada cosa de la agenda: si se borró o se vació, no se avisa (ni sale en el resumen ni como «reservado»);
// el texto y la hora salen de ahí (si la editaste, el aviso la sigue). Una tarea borrada hoy después de su aviso sigue
// contando hasta la hora en que se borró (borradosEn, lo anota la app).
function fuentesAg(C, fecha) {
  const st = C.st, E = st.enfoque || {}, I4 = E.iniciativas4?.dia === fecha ? acota(E.iniciativas4.items, 12) : [], PR = E.prioridades?.fecha === fecha ? acota(E.prioridades.items, 20) : [];
  const T = acota(st.tareas?.items, 2000), H = habitosDe(st, fecha), BE = st.borradosEn && typeof st.borradosEn === 'object' ? st.borradosEn : {};
  const fuente = it => !it.enFuente ? null : it.tipo === 'bt' ? btDe(E, fecha).find(b => b.id === it.ref) || null : it.tipo === 'habito' ? H.find(h => h.id === it.ref) : it.tipo === 'tarea' ? tareaAplicable(T, it.ref, fecha)
    : it.tipo === 'ini' ? I4.find(x => x.k === it.ref && x.t) : it.tipo === 'prio' ? PR.find(x => x.id === it.ref) : it;
  const borradoEn = it => +BE[it.ref] || 0;
  // ¿Existía su fuente a la hora at? Sin at, ahora.
  const vivoF = (it, at) => it.tipo !== 'estudio' && (!it.enFuente || !!fuente(it) || (at !== undefined && at <= C.desde && borradoEn(it) > at));   // 2.14 · estudio: avisa la ruta, no el ítem
  const texto = it => { const f = fuente(it); return (it.tipo === 'bt' ? btTx(f?.t) : it.tipo === 'tarea' ? f?.titulo : it.tipo === 'habito' ? f?.nombre : ['ini', 'prio'].includes(it.tipo) ? f?.t : '') || it.t; };
  const horaDe = it => { if (it.fantasma || it.horaHoy) return it.h; const f = fuente(it); return it.tipo === 'bt' && f ? f.h : it.tipo === 'ini' && f ? f.hora || '' : it.tipo === 'tarea' && f?.hora ? f.hora : it.h; };
  return { fuente, vivoF, texto, horaDe, borradoEn };
}

// 2.14 · Estudio (E.estudio.rutas): los bloques de un día y los exámenes que vienen, leídos a la defensiva (una ruta mal formada no
// para a las demás; nada de XP). El texto del bloque es el de la app: «{materia} · {tema}», «Repaso: …», «Ejercicios: …», «Simulacro», «Repaso ligero».
const ESTUDIO = new WeakMap();
// 2.14.1 · Solo cadenas: el estado llega crudo de cada teléfono (y una copia que ya pasó un objeto por String() trae el texto «[object Object]»).
const estTx = v => typeof v === 'string' && v.trim() !== '[object Object]' ? v : '';
function estTexto(b, materia, temas) {
  const tema = typeof b.tema === 'string' && b.tema ? temas.find(t => t.id === b.tema) : null, tt = sinPunto(tema ? estTx(tema.t) : estTx(b.t).replace(/^(Ejercicios|Repaso): /, ''));
  const cuerpo = b.tipo === 'ligero' ? 'Repaso ligero' : b.tipo === 'simulacro' ? 'Simulacro'
    : b.tipo === 'repaso' ? (tt ? `Repaso de ${tt}` : 'Repaso')
    : b.tipo === 'practica' ? (tt ? `Ejercicios de ${tt}` : '') : tt;
  return [materia, cuerpo].filter(Boolean).join(' · ');
}
// 2.17.1 · La jerarquía de las rutas (como la app): las de E.estudio.orden en ese orden; las demás detrás, por fecha de examen.
function estJerarquia(L, orden) {
  const pos = new Map((Array.isArray(orden) ? orden : []).filter(v => typeof v === 'string').slice(0, 40).map((id, i) => [id, i]));
  const P = r => pos.has(r.id) ? pos.get(r.id) : 1e9, F = r => typeof r.fecha === 'string' ? r.fecha : '';
  return L.slice().sort((a, b) => P(a) - P(b) || (F(a) < F(b) ? -1 : F(a) > F(b) ? 1 : 0) || ((+a.creado || 0) - (+b.creado || 0)));
}
const esSesion = b => b.tipo !== 'repaso' && b.tipo !== 'ligero';
const cmpBloque = (a, b) => a.d.localeCompare(b.d) || (a.h || '99').localeCompare(b.h || '99') || (+a.sn || 0) - (+b.sn || 0) || a.id.localeCompare(b.id);
const ejN = n => Number.isFinite(+n) ? Math.max(0, Math.round(+n)) : 0;
const ejTexto = n => n + (n === 1 ? ' ejercicio' : ' ejercicios');
function diaDeEstudio(r, fecha, sesiones, cfg) {
  const ajuste = r.fechas?.[fecha];
  if (ajuste && Number.isFinite(+ajuste.min)) return +ajuste.min > 0;
  if (sesiones.some(b => b.d === fecha)) return true;
  const dia = (wd(fecha) + 1) % 7;
  if (+r.meta?.min > 0) return !r.meta.dias?.length || r.meta.dias.includes(dia);
  if (cfg?.descanso?.includes(dia)) return false;
  const m = r.config?.porDia?.[dia];
  return (m == null || m === '' ? +r.config?.minDia || +cfg?.minDia || 90 : +m) >= 15;
}
// Como estBloquesDe en la app: cada turno recuerda solo la primera jornada pendiente.
// Al marcarla se habilita el siguiente horario del día, sin adelantar jornadas atrasadas.
// Las sesiones preparadas tienen su propio día, horario y ejercicios.
const preparada = b => !!b.preparada && typeof b.preparada === 'object' && !Array.isArray(b.preparada);
function estudioDe(C, fecha) {
  const { st, tz } = C;
  let M = ESTUDIO.get(st); if (!M) ESTUDIO.set(st, M = new Map());
  if (M.has(fecha)) return M.get(fecha);
  const out = { bloques: [], examenes: [] }, E = st.enfoque || {}, D = E.estudio || {}, mats = acota(D.materias, 20);
  const agenda = E.agendaHoy?.fecha === fecha ? E.agendaHoy : planDe(E, fecha);
  const ocultos = new Set(Array.isArray(agenda?.ocultos) ? agenda.ocultos : []);
  const filas = new Map(acota(agenda?.items, 80).filter(it => it.tipo === 'estudio').map(it => [it.ref, it]));
  for (const r of estJerarquia(acota(D.rutas, 40), D.orden)) {
    try {
      if (r.archivada || r.terminada || !fechaOk(r.fecha) || r.fecha < fecha || typeof r.id !== 'string') continue;
      const materia = sinPunto(estTx(mats.find(m => m.id === r.materia)?.nombre)), nombre = sinPunto(estTx(r.nombre));
      const temas = acota(r.temas, 30), hechos = r.hechos || {};
      if (materia || nombre) out.examenes.push({ ruta: r.id, nombre, materia, fecha: r.fecha, hora: hmOk(r.hora) ? r.hora : '', dias: dias(fecha, r.fecha) });
      const plan = acota(r.plan, 600).filter(b => fechaOk(b.d) && typeof b.id === 'string');
      const fuera = new Set(Object.values(r.sesFuera || {}).filter(Array.isArray).flat());
      let desde = '';
      if (+r.replan > 0) {
        desde = fechaEn(+r.replan, tz);
        if (fechaHM(+r.replan, tz) >= '20:00') desde = masDias(desde, 1);
      }
      const porFecha = plan.some(preparada);
      const sesiones = porFecha ? [] : plan.filter(b => esSesion(b) && (hechos[b.id] || (!fuera.has(b.id) && !(b.d < fecha && b.d < desde))));
      sesiones.sort(sesiones.every(b => +b.sn > 0) ? (a, b) => a.sn - b.sn || cmpBloque(a, b) : cmpBloque);
      const terminadas = sesiones.filter(b => {
        const en = ts(hechos[b.id]?.en);
        return en ? fechaEn(en, tz) === fecha : hechos[b.id] && b.d === fecha;
      });
      const turno = r.turnos?.[fecha]?.horas;
      const hoy = Array.isArray(turno) ? turno.filter(hmOk) : null;
      const capacidad = hoy ? hoy.length : Math.max(1, sesiones.filter(b => b.d === fecha).length);
      const pendiente = sesiones.find(b => !hechos[b.id]);
      const elegidos = plan.filter(b => b.d === fecha && (porFecha || !esSesion(b)));
      elegidos.push(...terminadas);
      if (pendiente && terminadas.length < capacidad && (hoy || (pendiente.d <= fecha && diaDeEstudio(r, fecha, sesiones, D.cfg)))) elegidos.push(pendiente);
      // Las rutas por cantidad pueden tener duración interna solo para reservar el tramo.
      const quedan = sesiones.filter(b => !hechos[b.id] && b.d >= fecha && b.d < r.fecha && !ocultos.has(b.id)).sort(cmpBloque);
      const usados = [...Object.values(hechos), ...acota(r.sesiones, 600)].reduce((n, v) => n + ejN(v?.ej), 0);
      const faltan = ['ej', 'ambas'].includes(r.metaTipo) ? Math.max(0, ejN(r.metaEj) - usados) : 0;
      const n = Math.max(1, quedan.length);
      for (const b of elegidos) {
        if (ocultos.has(b.id) || +agenda?.quit?.['estudio:' + b.id] > 0 || pausasDe(C, fecha).has('estudio:' + b.id)) continue;
        if (preparada(b)) {
          const h = hmOk(b.h) ? b.h : '', min = ejN(b.min), ej = ejN(b.preparada.cantidad);
          const titulo = sinPunto(estTx(b.preparada.titulo));
          const texto = titulo ? [materia,titulo].filter(Boolean).join(' · ') : estTexto(b, materia, temas) || nombre || 'Estudio';
          out.bloques.push({ id:b.id, h, min, ej, texto, materia, examen:r.fecha, hecho:!!hechos[b.id], hechoEn:ts(hechos[b.id]?.en) });
          continue;
        }
        const i = terminadas.indexOf(b), hora = esSesion(b) && hoy ? hoy[i < 0 ? terminadas.length : i] : '';
        const fila = filas.get(b.id), prevista = hmOk(fila?.h) ? fila.h : '';
        const h = fila?.horaHoy ? prevista : hora || prevista || (hmOk(b.h) ? b.h : '');
        const pos = Math.max(0, quedan.indexOf(b));
        let sugeridos = Math.floor(faltan / n) + Number(pos < faltan % n);
        if (r.metaTipo === 'ambas' && faltan >= n) {
          // Igual que estEjPlan, conserva la pauta mientras se siga el ritmo.
          const meta = ejN(r.metaEj), total = plan.filter(esSesion).length, inicio = total - n;
          const alRitmo = total > 0 && Math.round(meta * inicio / total) === usados;
          const acumulado = i => alRitmo ? Math.round(meta * (inicio + i) / total) : Math.round(faltan * i / n);
          sugeridos = acumulado(pos + 1) - acumulado(pos);
        }
        if (r.minEjSesion > 0 && r.minEjSesion === r.config?.ejDia) sugeridos = r.minEjSesion;
        const ej = Math.max(ejN(b.ej), esSesion(b) ? Math.max(ejN(r.minEjSesion), sugeridos) : 0);
        const min = r.metaTipo === 'ej' ? 0 : ejN(fila?.minMan ? fila.min : b.min);
        const texto = estTexto(b, materia, temas) || nombre || (ej ? 'Ejercicios' : '');
        if ((!ej && !min) || !texto) continue;
        out.bloques.push({ id: b.id, h, min, ej, texto, materia, examen: r.fecha, hecho: !!hechos[b.id], hechoEn: ts(hechos[b.id]?.en) });
      }
    } catch { /* Una ruta mal formada no debe romper los demás avisos. */ }
  }
  out.bloques.sort((a, b) => (a.h || '99').localeCompare(b.h || '99'));
  out.examenes.sort((a, b) => a.fecha.localeCompare(b.fecha));
  M.set(fecha, out); return out;
}
// 2.13 · Identidad: una sola línea dentro del resumen si alguna identidad (E.identidades, con iden en hábitos, iniciativas y agenda)
// lleva 3 o más días sin votos: «Sin votos desde el {día}: una persona que {t}. ¿Dos minutos hoy?». Sin XP, sin imperativos,
// sin aviso aparte. Los votos se calculan con el criterio simplificado: hábitos (log full/min), iniciativas del día y el historial de la agenda.
const DIAS_ES = ['lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábado', 'domingo'], MESES_ES = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre'];
const fechaOk = k => /^\d{4}-\d\d-\d\d$/.test(k || '');
function jdLinea(C, fecha) {
  const st = C.st, E = st.enfoque || {};
  const L = acota(E.identidades, 12).filter(i => !i.archivada && typeof i.id === 'string' && typeof i.t === 'string' && i.t.trim()).slice(0, 6);
  if (!L.length) return '';
  const H = habitosDe(st).filter(h => typeof h.iden === 'string' && h.iden), hecho = m => m === 'full' || m === 'min';
  const I4 = E.iniciativas4 && typeof E.iniciativas4 === 'object' ? E.iniciativas4 : null, AH = E.agendaHist && typeof E.agendaHist === 'object' && !Array.isArray(E.agendaHist) ? E.agendaHist : {};
  const ultimo = i => {
    let best = '';
    for (const h of H) { if (h.iden !== i.id) continue; const log = st.log?.[h.id]; if (!log || typeof log !== 'object') continue;
      for (const k of Object.keys(log)) if (k < fecha && k > best && fechaOk(k) && hecho(log[k])) best = k; }
    if (I4 && fechaOk(I4.dia) && I4.dia < fecha && I4.dia > best && acota(I4.items, 12).some(x => x.hecho && x.iden === i.id)) best = I4.dia;
    for (const k of Object.keys(AH).slice(-60)) if (k < fecha && k > best && fechaOk(k) && acota(AH[k], 80).some(it => it.hecho && it.iden === i.id)) best = k;
    return best;
  };
  const cand = L.map(i => { const u = ultimo(i), desde = u || (fechaOk(i.creado) ? i.creado : ''); return { i, desde, d: desde && desde <= fecha ? dias(desde, fecha) : 0 }; })
    .filter(x => x.desde && x.d >= 3).sort((a, b) => b.d - a.d)[0];
  if (!cand) return '';
  const f = cand.desde, dia = cand.d <= 6 ? `el ${DIAS_ES[wd(f)]}` : `el ${+f.slice(8, 10)} de ${MESES_ES[+f.slice(5, 7) - 1] || ''}`.trim();
  return `Sin votos desde ${dia}: una persona que ${cand.i.t.trim()}. ¿Dos minutos hoy?`;
}
// Resumen de la mañana: informa, sin XP ni imperativos. Lo borrado no sale y lo editado sale con su texto y su hora actuales.
function resumen(C, fecha, horarios) {
  const st = C.st, E = st.enfoque || {}, L = [];
  const P = prioDe(E, fecha) || [];
  L.push(P.length ? `Prioridades: ${P.slice(0, 4).map((x, i) => `${i + 1}. ${x.t}`).join(' · ')}${P.length > 4 ? '…' : ''}` : 'Aún sin prioridades: van en el orden en que las harás.');
  const FA = fuentesAg(C, fecha), ag = agendaDe(C, fecha).items.filter(it => !it.fantasma && !it.hist && FA.vivoF(it)).map(it => ({ t: FA.texto(it), h: FA.horaDe(it) })).filter(e => e.t).sort((a, b) => (a.h || '99') < (b.h || '99') ? -1 : 1);
  if (ag.length) L.push(`Agenda: ${ag.slice(0, 4).map(e => `${hmOk(e.h) ? hora12(e.h) + ' ' : ''}${e.t}`).join(' · ')}${ag.length > 4 ? '…' : ''}`);
  // 2.14 · Estudio: hasta dos bloques de hoy que siguen pendientes y el examen que viene en la semana («mañana» si es mañana).
  const ES = estudioDe(C, fecha);
  for (const b of ES.bloques.filter(b => !b.hecho).slice(0, 2)) L.push(`Estudio: ${b.h ? hora12(b.h) + ' ' : ''}${b.texto}${b.min ? ' · ' + b.min + ' min' : ''}${b.ej ? ' · ' + ejTexto(b.ej) : ''}`);
  for (const x of ES.examenes.filter(x => x.dias <= 7).slice(0, 2)) L.push(`Examen de ${x.materia || x.nombre || 'estudio'}: ${x.dias === 0 ? 'hoy' : x.dias === 1 ? 'mañana' : `en ${x.dias} días`}${x.hora ? ' ' + alas(x.hora) : ''}`);
  const pl = acota(E.planes, 60).filter(p => !p.hecho && p.fecha === fecha);
  if (pl.length) L.push(`Planes: ${pl.map(p => `${p.titulo}${p.con ? ' con ' + p.con : ''} ${hora12(p.hora)}`).join(' · ')}`);
  const hab = habitosDe(st, fecha).filter(h => !h.graduado && horarios.has(h.id));
  if (hab.length) L.push(`Hábitos: ${hab.slice(0, 4).map(h => h.nombre).join(', ')}${hab.length > 4 ? '…' : ''}`);
  const tareas = acota(st.tareas?.items, 2000).filter(x => !x.hecha && x.fecha && x.fecha <= fecha && !pausasDe(C, fecha).has('tarea:' + x.id));
  if (tareas.length) L.push(`Tareas para hoy: ${tareas.length}${tareas.some(x => x.fecha < fecha) ? ' (hay vencidas)' : ''}`);
  const per = acota(E.personas, 300).find(p => !p.ultimo || dias(p.ultimo, fecha) >= (p.cada || 30));
  if (per) L.push(`Hace tiempo que no hablas con ${per.nombre}.`);
  const idn = jdLinea(C, fecha); if (idn) L.push(idn);
  return { tag: 'resumen', title: `Buenos días${st.nombre ? ', ' + st.nombre : ''}`, body: L.join('\n'), url: './?v=enfoque' };
}

// ---------- Todo lo que podría avisarse un día, cada cosa con su hora y su tipo:
// clase 1 = a la hora que tú pusiste (hábitos, planes, pasos, agenda, plan para volver, hora de dormir), 2 = resumen, 3 = lo demás.
// vivo(at) dice si seguía pendiente a esa hora. Para lo de pasadas anteriores usa la hora que la app anota de cada cambio:
// cuándo se marcó el día (h.marcaEn) o se hizo (h.hechoEn, x.hechoEn), cuándo se apagó o encendió un tipo (prefs.apagadoEn,
// prefs.encendidoEn), cuándo se quitó o volvió el aviso de un hábito (h.sinAvisoEn, h.conAvisoEn), cuándo entró algo a la
// agenda (it.alta) y cuándo se borró una tarea (borradosEn). Así lo que ya salió sigue contando en el tope y en el pie.
// duda(at): en la simulación de un día pasado, no consta si seguía pendiente (salió o no: no se da por seguro).
const APAGAR = 'Apagar este tipo';
function candidatos(C, fecha) {
  presupuesto(C);
  const { st, tz, prefs, desde, sim } = C, E = st.enfoque || {}, w = wd(fecha), out = [], H = habitosDe(st, fecha);
  const actual = at => at > desde, pasado = at => !actual(at);
  const sinMarca = (hecho, at) => !hecho || pasado(at);
  const inicio = aMs(fecha, '00:00', tz), delDia = t => +t > 0 && fechaEn(+t, tz) === fecha;
  const habito = id => H.find(h => h.id === id);
  const hechoAntes = (x, at) => !!x?.hecho && +x.hechoEn > 0 && +x.hechoEn <= at, sinHora = x => !!x?.hecho && !(+x.hechoEn > 0);
  // ¿Estaba encendido el tipo k a la hora at? Apagado ahora: solo lo de antes de apagarlo. Encendido: salvo el rato apagado.
  const PA = prefs.apagadoEn && typeof prefs.apagadoEn === 'object' ? prefs.apagadoEn : {}, PE = prefs.encendidoEn && typeof prefs.encendidoEn === 'object' ? prefs.encendidoEn : {};
  const tipoOn = (k, at) => { const ap = +PA[k] || 0, en = +PE[k] || 0; return prefs[k] === false ? pasado(at) && ap > at : actual(at) || !(en > at && ap > 0 && ap <= at); };
  const hayTipo = k => prefs[k] !== false || (+PA[k] || 0) > inicio;
  // El día de un hábito dejó de estar pendiente cuando se marcó (h.marcaEn, la primera marca del día) o se hizo (h.hechoEn).
  const marcaDe = h => { const t = ts(h.marcaEn); return delDia(t) ? t : 0; };
  const pendienteHabito = (h, at) => {
    const m = st.log?.[h.id]?.[fecha]; if (!m) return true;
    if (actual(at)) return false;
    const mt = marcaDe(h); if (mt) return mt > at;
    const he = ts(h.hechoEn);
    if (['full', 'min'].includes(m) && delDia(he)) return he > at;
    return !!sim;
  };
  const dudaHabito = h => { const m = st.log?.[h.id]?.[fecha]; return !!m && !marcaDe(h) && !(['full', 'min'].includes(m) && delDia(ts(h.hechoEn))); };
  // Aviso del hábito quitado (sinAviso o graduado): lo de antes de quitarlo cuenta. Vuelto a poner hoy: lo de antes no salió.
  const avisoOn = (h, at) => { if (h.sinAviso || h.graduado) return pasado(at) && ts(h.sinAvisoEn) > at; const v = ts(h.conAvisoEn); return actual(at) || !(delDia(v) && v > at); };
  // Un hábito creado hoy: lo de antes de crearlo no salió (h.altaEn).
  const existia = (h, at) => !(delDia(ts(h.altaEn)) && ts(h.altaEn) > at);
  const en = hm => aMs(fecha, hm, tz);
  const horarios = sim ? horariosPasados(C, fecha) : horariosHabitos(C, fecha, H);
  if (hayTipo('manana')) {
    const hm = hmOk(prefs.hora) ? prefs.hora : '07:30';
    if (!pausaFija(C, fecha, 'resumen@' + hm, ['resumen'], ['manana']))
      out.push({ ...resumen(C, fecha, horarios), t: en(hm), clase: 2, franja: 'resumen@' + hm, apagar: APAGAR, vivo: at => tipoOn('manana', at) });
  }
  if (hayTipo('habitos')) {
    // Plan para volver (F1): lo pediste tú, así que llega aunque el aviso normal esté quitado; se apaga con «Hora de cada hábito».
    for (const h of H) {
      const rt = h.retomar;
      if (h.rutina || rt?.d !== fecha || !mpVigente(h, fecha) || !hmOk(rt.hora) || protegido(h, fecha) || ['full', 'min'].includes(st.log?.[h.id]?.[rt.de])) continue;
      out.push({ t: en(rt.hora), clase: 1, tag: 'rt-' + h.id, franja: 'rt-' + h.id, title: `${h.nombre} · tu plan de hoy`, body: cuerpoPlan(h, rt), url: './?v=hoy', apagar: APAGAR, limite: 60,
        vivo: at => tipoOn('habitos', at) && pendienteHabito(h, at), duda: () => dudaHabito(h) });
    }
    // Hábito a su hora, con sus fases (F21) y su pausa si no sirvió (F16). Nunca si confías en la señal o ya se graduó.
    // Una hora que se cambió hoy después de su aviso (h.horasAntes) sigue contando hasta el cambio.
    for (const h of H) {
      const horario = horarios.get(h.id);
      if (!horario || !faseDe(st, h, fecha)) continue;
      if ((h.sinAviso || h.graduado) && !(ts(h.sinAvisoEn) > inicio)) continue;
      presupuesto(C);
      const { horas, previo } = horario;
      const antes = previo ? [] : acota(h.horasAntes, 12).filter(x => x.d === fecha && hmOk(x.hm) && +x.hasta > 0 && !horas.includes(x.hm)).slice(0, 6);
      for (const [hm, hasta] of [...horas.map(x => [x, 0]), ...antes.map(x => [x.hm, +x.hasta])]) {
        if ((h.retomar?.d === fecha && h.retomar.hora === hm) || pausado(C, h, hm, fecha)) continue;
        const detalle = previo ? `después de ${sinPunto(previo.nombre) || 'tu hábito anterior'}` : `tu espacio ${delas(hm)}`;
        out.push({ t: en(hm), clase: 1, tag: 'h-' + h.id, franja: 'h-' + h.id + '@' + hm, title: `${h.nombre} · ${detalle}`, body: cuerpoHabito(h), url: './?v=hoy', apagar: 'No avisar este hábito', limite: 60,
          vivo: at => (!hasta || (pasado(at) && at < hasta)) && tipoOn('habitos', at) && avisoOn(h, at) && existia(h, at) && pendienteHabito(h, at), duda: () => dudaHabito(h) });
      }
    }
    // Un hábito borrado hoy después de su aviso (enfoque.horasBorradas, lo anota la app): lo ya enviado sigue contando hasta
    // que se borró. Nunca vuelve a salir.
    for (const x of acota(E.horasBorradas, 24)) if (x.d === fecha && hmOk(x.hm) && +x.hasta > 0 && typeof x.id === 'string' && !habito(x.id))
      out.push({ t: en(x.hm), clase: 1, tag: 'h-' + x.id, franja: 'h-' + x.id + '@' + x.hm, title: '', body: '', url: './?v=hoy', limite: 60, vivo: at => pasado(at) && at < +x.hasta && tipoOn('habitos', at), duda: () => true });
  }
  if (hayTipo('agenda')) {
    // Agenda del día: 10 minutos antes de cada cosa con hora que siga pendiente. Hábitos y planes avisan por separado.
    const A = agendaDe(C, fecha), { fuente, vivoF, texto, horaDe, borradoEn } = fuentesAg(C, fecha);
    const pendienteAg = (it, at) => { const f = fuente(it);
      if (it.hist) return true;
      if (it.tipo === 'tarea') return !f?.hecha || (pasado(at) && !(+f.hechaEn > 0 && +f.hechaEn <= at));
      if (['ini', 'prio'].includes(it.tipo)) return !f?.hecho || (pasado(at) && !hechoAntes(f, at));
      return sinMarca(!!it.hecho, at); };
    for (const it of A.items) {
      const h = horaDe(it), borrada = it.enFuente && !fuente(it);
      if (!hmOk(h) || ['evento', 'plan', 'cons', 'examen', 'sueno'].includes(it.tipo) || (borrada && !(borradoEn(it) > inicio)) || !menos(h, 10)) continue;
      const org = +it.org || 0, min = +it.min || 0, fant = +it.fantasma || 0;
      // Un bloque protegido (F25) recuerda, además, que la app calla mientras dura.
      out.push({ t: en(menos(h, 10)), clase: 1, tag: 'ag-' + it.id, franja: 'ag-' + it.id, title: `${texto(it)}${min ? ` · ${min} min` : ''}`, body: `Si ${sonlas(h)}, entonces empiezo: No molestar y el teléfono lejos.${it.foco ? ' Los avisos de la app callan en este bloque.' : ''}`,
        url: './?v=agenda', apagar: APAGAR, hasta: en(h), vivo: at => (!fant || (pasado(at) && at < fant)) && tipoOn('agenda', at) && (actual(at) || !org || org < 1e11 || org <= at) && vivoF(it, at) && pendienteAg(it, at),
        duda: () => !!it.hist && !!it.hecho });
      if (it.tipo === 'bt') Object.assign(out[out.length - 1], { title: `${hora12(h)} · Bloque de tiempo · ${texto(it)}`, body: btCuerpoAviso(C, fuente(it) || it), url: './?v=bloques' });   // 2.16 (B)
    }
    // 2.14 · Estudio: un aviso de clase 1 por bloque de hoy con hora; la fuente es la ruta (su ítem de la agenda no avisa aparte). Tu razón y
    // una elección, sin imperativos ni XP; vivo mientras el bloque no esté hecho; la misma pausa de 3 días que los avisos fijos (abrir el
    // aviso o hacer un bloque ese día cuenta como útil). Con la app cerrada sigue igual: el plan vive en los datos.
    // 2.14.1 · Los cambios de hoy de cada bloque (enfoque.estudioAntes, lo anota la app): { h, hasta } = estuvo a esa hora hasta entonces;
    // { h, alta } = está a esa hora desde entonces (lo que aún no existía no cuenta en lo ya enviado, como el alta de la agenda).
    const EA = acota(E.estudioAntes, 40).filter(x => x.d === fecha && hmOk(x.h) && typeof x.id === 'string');
    // Al minuto: la hora de un bloque nuevo nunca es antes del minuto en que nació (replanificar a las 17:10:30 lo pone a las 17:10).
    const altaEst = (id, h) => Math.floor(Math.max(0, ...EA.filter(x => x.id === id && x.h === h && +x.alta > 0).map(x => +x.alta)) / 60000) * 60000;
    const utilEst = e => estudioDe(C, e).bloques.some(x => x.hecho || abiertosDe(C, 'est-' + x.id, e).length), bloquesHoy = estudioDe(C, fecha).bloques;
    for (const b of bloquesHoy.slice(0, 12)) {
      if (!b.h || pausaFija(C, fecha, 'est@' + b.h, ['est-' + b.id], ['agenda'], utilEst)) continue;
      const alta = altaEst(b.id, b.h);
      out.push({ t: en(b.h), clase: 1, tag: 'est-' + b.id, franja: 'est@' + b.h, title: `${hora12(b.h)} · Estudio · ${b.texto}`, body: b.ej ? `Tu sesión de hoy incluye ${ejTexto(b.ej)}. ¿Empiezas o cambias la hora?` : '¿Empiezas, cambias la hora o lo dejas para mañana?',
        url: './?v=estudio', apagar: APAGAR, limite: 60, vivo: at => (actual(at) || !(alta > at)) && tipoOn('agenda', at) && (!b.hecho || (pasado(at) && !(b.hechoEn > 0 && b.hechoEn <= at))), duda: () => b.hecho && !(b.hechoEn > 0) });
    }
    // 2.14.1 · Un bloque de hoy que se movió, cambió de hora o salió del plan después de su aviso: lo ya enviado sigue contando hasta el
    // cambio, como la hora borrada de un hábito, y nunca vuelve a salir (si volvió a esa hora antes de su aviso, cuenta el suyo).
    for (const x of EA) if (+x.hasta > 0 && !bloquesHoy.some(b => b.id === x.id && b.h === x.h && !(altaEst(b.id, b.h) > en(x.h))) && !pausaFija(C, fecha, 'est@' + x.h, ['est-' + x.id], ['agenda'], utilEst))
      out.push({ t: en(x.h), clase: 1, tag: 'est-' + x.id, franja: 'est@' + x.h, title: '', body: '', url: './?v=estudio', limite: 60, vivo: at => pasado(at) && at < +x.hasta && tipoOn('agenda', at), duda: () => true });
    // Igual que agDiaAgendado en la app: basta con una actividad con hora, aunque no se haya usado «Organizar mi día».
    const confirmado = E.agendaRegla?.ev?.[fecha]?.r === 'ok' || E.agendaDia?.[fecha]?.on;
    const conHora = [...horarios.values()].some(x => x.horas.length) || bloquesHoy.some(b => hmOk(b.h)) ||
      A.items.some(it => !it.fantasma && vivoF(it) && hmOk(horaDe(it)) && (it.tipo !== 'sueno' || it.h !== it.hf));
    if (!confirmado && !conHora && !pausaFija(C, fecha, 'agenda@09:30', ['agenda'], ['agenda'], e => (E.dias?.[e]?.agenda || 0) > 0))
      out.push({ t: en('09:30'), clase: 3, soloVolver: true, tag: 'agenda', franja: 'agenda@09:30', title: 'Tu día aún no tiene hora', body: 'Dos minutos y lo importante queda con hora.', url: './?v=agenda', apagar: APAGAR,
        vivo: at => tipoOn('agenda', at) && (!A.organizado || (pasado(at) && !A.hist && A.organizadoEn > at)) });
  }
  // 2.21.6 (C) · Acciones constantes (E.constantes): un aviso a su hora (la de su fila de hoy si la moviste), los días que toca (sus días, sus
  // fechas, sin pausa; ligada a una ruta, hasta la víspera del examen). Vivo mientras no esté hecha ni quitada hoy; tope y silencios como todos.
  if (hayTipo('constantes')) {
    // La misma fuente que la agenda: la de hoy o, si aún no se abrió la app hoy, el plan que dejaste la víspera (su hora y lo que quitaste con ×).
    const A0 = E.agendaHoy && E.agendaHoy.fecha === fecha ? E.agendaHoy : null, Q = A0 && A0.quit && typeof A0.quit === 'object' && !Array.isArray(A0.quit) ? A0.quit : {};
    const strs = x => Array.isArray(x) ? x.filter(y => typeof y === 'string').slice(0, 300) : [];   // ocultos son textos («cons:id»): acota solo deja objetos
    const OC = new Set([...strs(A0?.ocultos), ...(!(A0?.organizado) ? strs(planDe(E, fecha)?.ocultos) : [])]);
    let FIL = []; try { FIL = agendaDe0(C, fecha).items.filter(x => x && x.tipo === 'cons' && !x.hist && !x.fantasma); } catch {}
    const rutas = acota(E.estudio?.rutas, 40);
    for (const c of acota(E.constantes, 60)) {
      try {
        if (!c || typeof c.id !== 'string' || typeof c.t !== 'string' || !c.t.trim() || c.pausa) continue;
        if (fechaOk(c.desde) && fecha < c.desde) continue;
        if (fechaOk(c.hasta) && fecha > c.hasta) continue;
        if (typeof c.ruta === 'string' && c.ruta) { const r = rutas.find(x => x && x.id === c.ruta); if (!r || r.archivada || !fechaOk(r.fecha) || fecha >= r.fecha || (r.inicio && fechaOk(r.inicio.d) && fecha < r.inicio.d)) continue; }   // 2.22.3 (I) · tampoco antes del inicio
        const D = Array.isArray(c.dias) ? c.dias.map(Number).filter(n => Number.isInteger(n) && n >= 0 && n <= 6) : [];
        if (D.length && D.length < 7 && !D.includes(w)) continue;
        const k = 'cons:' + c.id, it = FIL.find(x => x.ref === c.id), hm = it && hmOk(it.h) ? it.h : hmOk(c.h) ? c.h : '';
        if (!hm || OC.has(k) || pausasDe(C, fecha).has(k)) continue;
        const q = +Q[k] || 0, hv = +(c.hechos && typeof c.hechos === 'object' ? c.hechos[fecha] : 0) || (it && it.hecho === true ? 1 : 0), min = Math.max(0, Math.round(+(it?.minMan ? it.min : c.min) || 0)), t = sinPunto(c.t.trim());
        out.push({ t: en(hm), clase: 1, tag: 'cons-' + c.id, franja: 'cons-' + c.id, title: `${hora12(hm)} · ${t}`, body: `${min ? min + ' min. ' : ''}Tu acción constante. ¿La empiezas?`, url: './?v=agenda', apagar: APAGAR, limite: 60,
          vivo: at => tipoOn('constantes', at) && (!(q > 0) || (pasado(at) && q > at)) && (!(hv > 0) || (pasado(at) && hv > at)) });
      } catch {}
    }
  }
  // Plan con alguien: una hora antes. Si un silencio (o una pasada tardía) lo retrasa, el título dice la hora del plan en
  // lugar de «En 1 hora»; si el silencio acaba a menos de 20 minutos del plan (o la pasada llega a menos de 5), no sale.
  if (hayTipo('planes')) for (const p of acota(E.planes, 60)) if (p.fecha === fecha && hmOk(p.hora) && menos(p.hora, 60))
    out.push({ t: en(menos(p.hora, 60)), clase: 1, tag: 'p-' + p.id, franja: 'p-' + p.id, title: `En 1 hora: ${p.titulo}${p.con ? ' con ' + p.con : ''}`, tarde: `${mayus(alas(p.hora))}: ${p.titulo}${p.con ? ' con ' + p.con : ''}`,
      body: 'Para conectar de verdad: ¿llevas una pregunta pensada y el teléfono guardado?', url: './?v=enfoque', apagar: APAGAR, hasta: en(menos(p.hora, 20)), llega: en(menos(p.hora, 5)), vivo: at => tipoOn('planes', at) && sinMarca(p.hecho, at) });
  if (hayTipo('proyectos')) for (const pr of acota(E.proyectos, 60)) if (!pr.archivado && pr.paso && pr.cuando === fecha && hmOk(pr.hora))
    out.push({ t: en(pr.hora), clase: 1, tag: 'r-' + pr.id, franja: 'r-' + pr.id, title: `${pr.paso} · tu espacio ${delas(pr.hora)}`, body: `${pr.nombre}${pr.donde ? ' · ' + pr.donde : ''}. ¿Lo empiezas, la versión de 2 min${sinPunto(pr.minima) ? ` (${sinPunto(pr.minima)})` : ''} o lo mueves?`,
      url: './?v=enfoque', apagar: APAGAR, limite: 60, vivo: at => tipoOn('proyectos', at) });
  if (hayTipo('noche') && E.sueno?.avisoOn !== false) {
    const dormir = hmOk(E.horaDormir) ? E.horaDormir : '23:00';
    const antes = [15, 30, 45, 60].includes(+E.sueno?.avisoMin) ? +E.sueno.avisoMin : 30;
    const minutoAviso = aMin(dormir) - antes;
    const acostarse = aMs(minutoAviso < 0 ? masDias(fecha, 1) : fecha, dormir, tz);
    out.push({ t: en(deMin(minutoAviso)), clase: 0, tag: 'dormir', franja: 'dormir', title: 'Se acerca la hora de dormir',
      body: `Tienes previsto acostarte a las ${hora12(dormir)}.`, url: './?v=agenda', apagar: APAGAR,
      hasta: acostarse - 1, llega: acostarse - 1, vivo: at => tipoOn('noche', at) });
  }
  // 2.21 (L) · Metas de consistencia «antes de una hora» con aviso: 15 minutos antes de la hora, si ese día toca y aún no está anotada
  // (lo anotado antes de esa hora la apaga). Va con el tipo «Noche» (lo apaga «Apagar este tipo»), entra en el tope y respeta silencios.
  if (hayTipo('noche')) for (const c of acota(E.consistencias, 40)) {
    // 2.22.5 (K) · Combinada (tipo max o min con comb «antes»): el mismo aviso, 15 minutos antes de la hora de su parte de hora.
    const cb = (c.tipo === 'max' || c.tipo === 'min') && !!c.comb && typeof c.comb === 'object' && c.comb.tipo === 'antes' && hmOk(c.comb.hora), hc = cb ? c.comb.hora : c.hora;
    if (c.archivada || !(c.tipo === 'antes' || cb) || !c.aviso || !hmOk(hc) || typeof c.id !== 'string' || !c.id) continue;
    // El día de la meta termina a las 5:00 AM, como en la app: una hora de madrugada (12:30 AM) es la de la noche de ayer, y con una
    // hora antes de las 12:15 AM el aviso sale la noche de antes (11:45 PM en adelante), con lo anotado de esa noche.
    const hmin = +hc.slice(0, 2) * 60 + +hc.slice(3), HM = m => `${String(Math.floor(m / 60)).padStart(2, '0')}:${String(m % 60).padStart(2, '0')}`;
    let clave = fecha, tAv, hasta;
    if (hmin < 15) { tAv = en(HM(hmin + 1440 - 15)); hasta = aMs(masDias(fecha, 1), hc, tz); }
    else { if (hmin < 300) clave = masDias(fecha, -1); tAv = en(menos(hc, 15)); hasta = en(hc); }
    if (c.creado && c.creado > clave) continue;
    // La hora de madrugada pertenece a la noche anterior. Aplica los días que
    // estaban vigentes esa noche, incluso si se editaron después de registrar.
    const desde = Object.keys(c.diasHist || {}).filter(d => d <= clave).sort().pop();
    const diasMeta = c.diasHist?.[desde]?.dias || c.dias;
    if (Array.isArray(diasMeta) && diasMeta.length && !diasMeta.includes(wd(clave))) continue;
    const r = E.consLog && typeof E.consLog === 'object' ? E.consLog[clave]?.[c.id] : null, anot = r && (cb ? r.h === true || r.h === false || r.okc === true || r.okc === false || (c.tipo === 'max' && typeof r.v === 'number' && r.v > (+c.n || 0)) : r.ok === true || r.ok === false) ? (+r.en || 1) : 0;   // 2.22.5 (K) · combinada: ok es solo la cuenta; cuenta la hora (h) o el veredicto (okc)
    const nU = Math.max(0, Math.round(+c.n || 0)), uU = String(c.unidad || 'veces').slice(0, 20);
    out.push({ t: tAv, clase: 1, tag: 'cs-' + c.id.slice(0, 60), franja: 'cs-' + c.id.slice(0, 60), title: sinPunto(String(c.t || 'Tu meta de consistencia').slice(0, 80)),
      body: cb ? `Faltan 15 minutos para las ${hora12(hc)}. ${c.tipo === 'max' ? 'Como máximo' : 'Al menos'} ${nU} ${uU}, antes de esa hora.` : `Faltan 15 minutos para las ${hora12(c.hora)}. ¿Empiezas ya a prepararte?`, url: cb ? './?v=consistencia' : './?v=hoy', apagar: APAGAR, limite: 60, hasta,
      vivo: at => tipoOn('noche', at) && (!anot || (pasado(at) && anot > at)) });
  }
  // Lunes: si la revisión ya se hizo (el domingo, o hoy antes de esta hora), no sale.
  if (hayTipo('semana') && w === 0) out.push({ t: en('08:30'), clase: 3, soloVolver: true, tag: 'semana', franja: 'semana', title: 'Nuevo comienzo: revisión semanal', body: 'Diez minutos para ver lo logrado y poner día y hora a lo siguiente. ¿Ahora o en tu próxima ventana?',
    url: './?v=enfoque', apagar: APAGAR, vivo: at => tipoOn('semana', at) && (!(E.revision >= masDias(fecha, -1)) || (pasado(at) && E.revision === fecha && !(delDia(+E.revisionEn) && +E.revisionEn <= at))) });
  // Lo que no tiene hora propia sale junto, en un solo aviso, al empezar tu siguiente ventana de revisión (F16). Para una hora
  // ya pasada, cada parte solo cuenta si seguía pendiente entonces (si se hizo antes, ese aviso no salió).
  // En la simulación de un día pasado sin sus datos, cada parte se lee de sus contadores (dias) y, si no consta, queda en duda.
  const sueltos = [], D = E.dias && typeof E.dias === 'object' ? E.dias : {}, Dd = D[fecha] && typeof D[fecha] === 'object' ? D[fecha] : {};
  const I4 = E.iniciativas4?.dia === fecha ? acota(E.iniciativas4.items, 12) : null;
  if (hayTipo('mediodia')) {
    sueltos.push({ nominal: '12:00', tags: ['mediodia'], tipo: 'mediodia', parte: at => {
      if (!tipoOn('mediodia', at)) return null;
      const P0 = prioDe(E, fecha);
      if (!P0 && sim) { const hp = acota(E.agendaHist?.[fecha], 80).filter(x => x.tipo === 'prio' && sinPunto(x.t)), i = hp.findIndex(x => !x.hecho);
        if (i < 0) return { tag: 'mediodia', soloVolver: true, duda: true, corto: 'aún no tienes prioridades', title: 'Aún no tienes prioridades', body: '' };
        return { tag: 'mediodia', corto: `Tu prioridad ${i + 1} sigue libre`, title: `Tu prioridad ${i + 1} sigue libre`, body: '' }; }
      const P = (P0 || []).filter(x => x && sinPunto(x.t));
      if (!P.length) return { tag: 'mediodia', soloVolver: true, corto: 'aún no tienes prioridades', title: 'Aún no tienes prioridades', body: 'En el orden en que las harás. ¿Las eliges ahora o en tu próxima ventana?' };
      let i = P.findIndex(x => !x.hecho);
      if (i < 0) { if (actual(at) || P.every(x => hechoAntes(x, at))) return null; i = P.findIndex(x => !hechoAntes(x, at)); }
      const tarde = aMin(fechaHM(at, tz)) >= 15 * 60;
      return { tag: 'mediodia', duda: sim && P.some(sinHora), corto: `Tu prioridad ${i + 1} sigue libre`, title: `Tu prioridad ${i + 1} sigue libre`, body: `${sinPunto(P[i].t)}. ¿La empiezas 10 minutos ahora o ${tarde ? 'le pones hora' : 'la agendas a las 4:00 PM'}?` };
    } });
    // 2.21.9 (I) · «A partir de ahora las iniciativas no son obligatorias»: sin «faltan N iniciativas» ni «Social: N de 6 días».
  }
  if (hayTipo('semana') && w === 4) sueltos.push({ nominal: '17:00', tags: ['viernes'], tipo: 'semana', parte: at => {
    if (!tipoOn('semana', at)) return null;
    const lunesK = masDias(fecha, -w), G = acota(E.personas, 300).flatMap(p => acota(p.historial, 400)).filter(x => x.tipo === 'Gracias' && x.d >= lunesK && x.d <= fecha);
    if (actual(at) ? G.length : G.some(x => x.d < fecha)) return null;
    return { tag: 'viernes', duda: sim && G.length > 0, corto: 'el gracias del viernes', title: 'Gracias del viernes', body: '¿A quién le agradeces algo concreto esta semana? Un mensaje corto basta.' };
  } });
  // 2.25.2 (D) · Agendar desde la víspera: a las 8:00 PM (con tu ventana siguiente), si mañana aún no tiene nada en su agenda. Solo con la
  // regla en marcha (enfoque.agendaRegla.desde, lo pone 2.25.2); va con el tipo «Agenda». En la simulación de un día pasado, enfoque.agendaDia
  // dice desde cuándo mañana tenía algo. «Tener algo» es lo mismo que en la app: lo del plan, sus prioridades, una tarea sin
  // hacer con esa fecha o un bloque de Estudio sin hacer de ese día.
  const hayEn = m => { const P = planDe(E, m);
    if (acota(P?.items, 200).length || acota(P?.prios, 20).length) return true;
    if (acota(st.tareas?.items, 2000).some(x => !x.hecha && x.fecha === m && !(x.est && typeof x.est === 'object' && x.est.examen))) return true;
    try { return estudioDe(C, m).bloques.some(b => !b.hecho); } catch { return false; } };
  if (hayTipo('agenda') && E.agendaRegla && typeof E.agendaRegla === 'object' && fechaOk(E.agendaRegla.desde)) sueltos.push({ nominal: '20:00', tags: ['agmanana'], tipo: 'agenda', parte: at => {
    if (!tipoOn('agenda', at)) return null;
    const m = masDias(fecha, 1); if (m < E.agendaRegla.desde) return null;
    if (vacVuelta(E, m)) return null;   // 2.25.3 (VAC) · el día de volver y el siguiente no piden agenda de la víspera
    const r = E.agendaDia && typeof E.agendaDia === 'object' ? E.agendaDia[m] : null;
    if (actual(at) ? hayEn(m) || !!(r && r.on) : !!(r && r.on && +r.a > 0 && +r.a <= at)) return null;
    return { tag: 'agmanana', duda: sim && !r, corto: 'mañana aún sin agendar', title: 'Mañana aún no está agendado', body: 'Con una sola cosa en su agenda, mañana queda agendado.' };
  } });
  // 2.26.0 (RA) · La racha manda: a las 8:00 PM (con tu ventana siguiente), si hoy aún no cuenta para la racha y todavía puede contar, lo
  // que falta para el 80% de todo lo de hoy (como la app, raEval): los hábitos programados (sin los justificados, protegidos ni los de «N días
  // por semana»), lo de la agenda de hoy (sin hábitos, eventos ni el recordatorio de dormir; una tarea o un bloque de Estudio de la agenda, una sola vez), las tareas
  // con fecha de hoy y los bloques de Estudio de hoy. Sin nada programado, una cosa hecha. Diferencias con la app (el servidor no tiene sus
  // fuentes vivas): lo de la agenda que no es tarea ni Estudio se lee de su marca guardada (it.hecho), y no se descarta lo que la app ya no
  // muestra (una iniciativa vacía, la fuente borrada); un bloque de tiempo cuenta como una cosa con su marca guardada, salvo que todo lo de
  // dentro ya cuente (hábitos, tareas de hoy, Estudio de hoy), como la app; antes de la regla de agendar, solo hábitos, como la app.
  // Sale solo si faltan 3 o menos (de noche no se presiona), igual que el aviso de la app. Si hoy ya se sabe que no quedó agendado desde la víspera, no sale (hoy no puede contar). Va con el tipo
  // «Hábitos». Sin XP. Con enfoque.metrica = 'xp' (el XP a la vista), no sale. Las vacaciones lo callan como a todo. Solo con la app que ya
  // tiene la regla de agendar en marcha (enfoque.agendaRegla.desde, la pone la app desde 2.25.2): una cuenta que no la abre no lo recibe.
  // Una racha de estudio depende del tiempo registrado por materia. Se mantienen los avisos de cada sesión.
  const soloEstudio = fechaOk(E.soloEstudio?.desde) && fecha >= E.soloEstudio.desde;
  if (!soloEstudio && hayTipo('habitos') && E.metrica !== 'xp' && E.agendaRegla && typeof E.agendaRegla === 'object' && fechaOk(E.agendaRegla.desde)) sueltos.push({ nominal: '20:00', tags: ['racha'], tipo: 'habitos', parte: at => {
    if (!tipoOn('habitos', at)) return null;
    const R = E.agendaRegla;
    if (fecha >= R.desde && !vacVuelta(E, fecha)) {
      const ev = R.ev && typeof R.ev === 'object' ? R.ev[fecha] : null, r = E.agendaDia && typeof E.agendaDia === 'object' ? E.agendaDia[fecha] : null;
      const agR = !!(r && r.on && +r.a > 0 && +r.a < inicio);
      if (ev && ev.r !== 'ok' && !agR) return null;
      // Sin revisar aún (la app no se abrió hoy): el mismo criterio que la app (adAgendado): lo anotado, el plan organizado la víspera,
      // la agenda de hoy armada la noche antes o algo movido a hoy antes de que empezara. Si no se puede saber, no sale.
      if (!ev && !agR) {
        const despues = x => +x > 0 && +x < inicio && !(r && !r.on && +r.u >= +x), vis = L => Array.isArray(L) && L.some(it => it && typeof it === 'object');
        const P = E.agendaPlanes && typeof E.agendaPlanes === 'object' && E.agendaPlanes[fecha] ? E.agendaPlanes[fecha] : E.agendaPlan && E.agendaPlan.fecha === fecha ? E.agendaPlan : null;
        const A = E.agendaHoy && E.agendaHoy.fecha === fecha ? E.agendaHoy : null;
        let ag = !!(P && vis(P.items) && despues(P.organizado)) || !!(A && A.anoche && vis(A.items) && despues(A.organizado));
        if (!ag) try { for (const L of Object.values(E.agendaMov && typeof E.agendaMov === 'object' ? E.agendaMov : {})) for (const x of Array.isArray(L) ? L : []) if (x && x.a === fecha && despues(x.en)) ag = true; } catch {}
        if (!ag) return null;
      }
    }
    const marca = h => st.log?.[h.id]?.[fecha], hecho = h => { const m = marca(h); return (m === 'full' || m === 'min') && (actual(at) || !pendienteHabito(h, at)); };
    const semanal = h => { const x = Math.round(+h.semana); return x >= 1 && x <= 6; };
    let tot = 0, hech = 0;
    for (const h of H) {
      if (h.rutina || h.archivado || (fechaOk(h.creado) && h.creado > fecha) || !programado(h, fecha) || semanal(h)) continue;
      if (hecho(h)) { tot++; hech++; continue; }
      if (marca(h) === 'just' || (Array.isArray(h.protegidos) && h.protegidos.includes(fecha))) continue;
      tot++;
    }
    // El resto de «todo» (2.26.0 · 80%), desde que empezó la regla de agendar.
    if (fecha >= R.desde) {
      const fin = aMs(masDias(fecha, 1), '00:00', tz), aTiempo = ms => !(+ms > 0) || (+ms < fin && (actual(at) || +ms <= at));
      const hechaT = x => !!x.hecha && aTiempo(x.hechaEn);   // hecha hoy o antes (después, no cuenta para hoy)
      const T = acota(st.tareas?.items, 2000), porId = new Map(T.filter(x => x.id).map(x => [x.id, x])), vistos = new Set();
      for (const x of T) if (x.id && x.fecha === fecha) { vistos.add(x.id); tot++; if (hechaT(x)) hech++; }
      const A = E.agendaHoy && E.agendaHoy.fecha === fecha ? E.agendaHoy : null, oc = new Set(A && Array.isArray(A.ocultos) ? A.ocultos : []), eIds = new Set(), eHoy = new Set(), rHoy = new Set();
      const enA = new Set(A ? acota(A.items, 200).filter(it => it.tipo === 'estudio' && it.ref).map(it => it.ref) : []);
      for (const r of acota(E.estudio?.rutas, 80)) {
        const Hh = r.hechos && typeof r.hechos === 'object' ? r.hechos : {};
        for (const b of acota(r.plan, 4000)) {
          if (typeof b.id !== 'string' || !fechaOk(b.d)) continue;
          eIds.add(b.id); if (b.d !== fecha) continue;
          eHoy.add(b.id); if (r.id) rHoy.add(r.id);
          const v = Hh[b.id] && typeof Hh[b.id] === 'object' ? Hh[b.id] : null;
          if (!v && (r.archivada || (A ? !enA.has(b.id) : oc.has(b.id)))) continue;   // como la app: con la agenda de hoy, un bloque sin hacer cuenta si está en ella
          tot++; if (v && aTiempo(v.en)) hech++;
        }
      }
      const BT = acota(E.bloquesT, 500), ya = new Set();
      for (const it of acota((A || planDe(E, fecha))?.items, 200)) {
        if (it.tipo === 'habito' || it.tipo === 'evento' || it.tipo === 'sueno' || it.oc) continue;   // como la app (RA_AG_FUERA)
        const cl = it.tipo + ':' + (it.ref || it.id || ''); if ((it.ref || it.id) && ya.has(cl)) continue; ya.add(cl);
        if (it.tipo === 'tarea') { const x = porId.get(it.ref); if (x) { if (fechaOk(x.fecha) || vistos.has(x.id)) continue; vistos.add(x.id); tot++; if (hechaT(x)) hech++; } else { tot++; if (it.hecho) hech++; } continue; }
        if (it.tipo === 'estudio' && eIds.has(it.ref)) continue;
        if (it.tipo === 'bt') {   // como la app (raBtCubierto): no cuenta aparte solo si todo lo de dentro ya cuenta en su sitio
          const b = BT.find(y => y.id === it.ref);
          if (b && Array.isArray(b.items) && b.items.length && b.items.every(i => !i || (i.tipo === 'habito' ? H.some(h => h.id === i.ref && !h.rutina) : i.tipo === 'tarea' ? porId.get(i.ref)?.fecha === fecha : i.tipo === 'est' ? eHoy.has(i.ref) : i.tipo === 'ruta' ? rHoy.has(i.ref) : false))) continue;
        }
        tot++; if (it.hecho && (actual(at) || !(+it.hechoEn > at))) hech++;
      }
    }
    if (tot > 0) {
      if (hech * 5 >= tot * 4) return null;
      // Contando cosas, el 80% siempre se alcanza; «todavía puede contar» de noche es que falten 3 o menos (como la app, RA_NOCHE_MAX).
      // Si falta más, sin aviso: de noche no se presiona.
      const f = Math.floor((tot * 4 + 4) / 5) - hech; if (f > 3) return null;
      const ft = `${f === 1 ? 'Falta 1' : `Faltan ${f}`} de ${tot}`;
      return { tag: 'racha', duda: sim, corto: `${minus(ft)} para que hoy cuente en tu racha`, title: 'Para que hoy cuente en tu racha', body: `${ft} para el 80%. ${f === 1 ? '¿Ahora o en un rato?' : '¿Empiezas por una?'}` };
    }
    const algo = H.some(hecho) || (E.agendaHoy?.fecha === fecha && acota(E.agendaHoy.items, 200).some(it => it && it.hecho)) || acota(st.tareas?.items, 2000).some(x => x && x.hecha && delDia(+x.hechaEn) && (actual(at) || +x.hechaEn <= at));
    if (algo) return null;
    return { tag: 'racha', duda: sim, corto: 'una cosa hecha y hoy cuenta en tu racha', title: 'Para que hoy cuente en tu racha', body: 'Basta con una cosa hecha. ¿Una ahora o en un rato?' };
  } });
  if (hayTipo('noche')) {
    // 2.21.9 (I) · sin «Tu momento espiritual» (empujaba la iniciativa espiritual). Lo que tenga hora en tu Agenda avisa como siempre.
    sueltos.push({ nominal: '21:00', tags: ['noche'], tipo: 'noche', parte: at => {
      if (!tipoOn('noche', at)) return null;
      const B = acota(E.buenas, 200).filter(x => x.d === fecha);
      if (actual(at) ? B.length : B.some(x => +x.en > 0 && +x.en <= at)) return null;
      // Si mañana ya está organizado, lo primero que tiene hora y sigue en pie (lo borrado o ya hecho no se da por reservado, F6).
      const m = masDias(fecha, 1), P = planDe(E, m);
      const nom = it => it.tipo === 'habito' ? habito(it.ref)?.nombre || '' : it.tipo === 'tarea' ? acota(st.tareas?.items, 2000).find(x => x.id === it.ref && !x.hecha)?.titulo || '' : it.t;
      const r = acota(P?.items, 80).filter(it => it && it.tipo !== 'habito' && !enPausa(C, m, it) && hmOk(it.h) && sinPunto(nom(it))).sort((a, b) => a.h < b.h ? -1 : 1)[0];   // 2.21.4 (S)
      const res = r ? `Mañana ${alas(r.h)} tienes reservado: ${sinPunto(nom(r))}.` : '';
      const exM = estudioDe(C, m).examenes.find(x => x.fecha === m), exT = exM ? `Mañana: examen de ${exM.materia || exM.nombre || 'estudio'}${exM.hora ? ' ' + alas(exM.hora) : ''}.` : '';   // 2.14 · Estudio
      return { tag: 'noche', duda: sim && B.some(x => !(+x.en > 0)), corto: `lo mejor de hoy${res ? ' · ' + minus(res.slice(0, -1)) : ''}${exT ? ' · ' + minus(exT.slice(0, -1)) : ''}`, title: '¿Qué fue lo mejor de hoy?', body: `Un minuto para cerrar con lo que avanzaste y lo mejor del día.${res ? ' ' + res : ''}${exT ? ' ' + exT : ''}` };
    } });
  }
  const V = [...new Set((Array.isArray(E.ventanas) && E.ventanas.length ? E.ventanas : ['12:30', '18:00', '21:00']).filter(hmOk))].sort().slice(0, 8);
  const lotes = new Map();
  for (const p of sueltos) { const v = V.find(x => x >= p.nominal) || ''; const k = v || p.nominal; if (!lotes.has(k)) lotes.set(k, { ventana: v, partes: [] }); lotes.get(k).partes.push(p); }
  for (const [hm, l] of lotes) {
    const tag = 'lote-' + hm.replace(':', ''), tags = [tag, ...l.partes.flatMap(p => p.tags)];
    if (pausaFija(C, fecha, 'lote@' + hm, tags, [...new Set(l.partes.map(p => p.tipo))])) continue;
    out.push({ t: en(hm), clase: 3, lote: l, tag, franja: 'lote@' + hm, vivo: () => true });
  }
  return out;
}
const fechaHM = (ms, tz) => { const p = partes(ms, tz); return `${p.hour}:${p.minute}`; };
// Un lote con una sola cosa usa su propio texto; con varias, «Para tu ventana de las…» y las partes cortas.
function armarLote(c, at, sinVolver) {
  const P = c.lote.partes.map(p => p.parte(at)).filter(x => x && !(sinVolver && x.soloVolver));
  if (!P.length) return null;
  if (P.length === 1) return { tag: P[0].tag, title: P[0].title, body: P[0].body, url: './?v=enfoque', apagar: APAGAR, soloVolver: !!P[0].soloVolver, duda: !!P[0].duda };
  const v = c.lote.ventana;
  return { tag: c.tag, title: v ? `Para tu ventana ${delas(v)}` : 'Lo que sigue pendiente hoy', body: mayus(P.map(x => x.corto).join(' · ')) + '.', url: './?v=enfoque', apagar: 'Ajustar avisos', soloVolver: P.every(x => x.soloVolver), duda: P.every(x => x.duda) };
}

// ---------- Silencio (F16 y F25): durante el enfoque, los eventos de la agenda y los bloques protegidos no llega nada.
function silencios(C, fecha) {
  const E = C.st.enfoque || {}, S = [];
  for (const x of acota(E.enfoqueLog, 40).slice(-12)) if (+x.b > +x.a) S.push({ a: +x.a, b: +x.b });
  const eh = +E.enfoqueHasta || 0;
  // Sesión en curso sin su tramo (llegó solo enfoqueHasta): calla desde esta pasada, sin tocar lo que ya salió.
  if (eh > C.ahora && !S.some(x => x.a <= C.ahora && x.b >= eh - 1000)) S.push({ a: C.desde + 1, b: eh });
  for (const it of agendaDe(C, fecha).items) {
    if (it.fantasma || !hmOk(it.h) || !(+it.min > 0) || !(it.tipo === 'evento' || it.tipo === 'plan' || it.foco)) continue;
    const a = aMs(fecha, it.h, C.tz);
    // En un bloque protegido solo puede sonar su propio aviso, al empezar. El silencio vale para lo que ya pasó solo si
    // el evento ya se conocía a esa hora (it.org: cuándo entró a la agenda); si no, lo ya enviado no se mueve.
    S.push({ a, b: a + Math.min(720, +it.min) * 60000, propio: it.foco ? (it.tipo === 'estudio' ? 'est-' + it.ref : 'ag-' + it.id) : '', ag: true, org: +it.org > 1e11 ? +it.org : +it.org > 0 ? 1 : 0 });
  }
  return S;
}

// ---------- El día de avisos (F16): tope diario sin guardar estado (se recalcula el día entero en cada pasada),
// primero lo que tiene tu hora, después el resumen y luego lo demás; lo que solo trae de vuelta a la app va al final
// y sale como mucho uno al día. Para dar un hueco a algo de menos rango se guardan los que vienen detrás con más rango.
const topeDe = prefs => [2, 3, 4, 5, 6, 7, 8].includes(+prefs.max) ? +prefs.max : 4;
function planDia(C, fecha) {
  const S = silencios(C, fecha), fin = aMs(masDias(fecha, 1), '00:00', C.tz), L = [];
  for (const c of candidatos(C, fecha)) {
    if (enVacaciones(C.st, c.t, C.tz)) continue;
    let t = c.t, n = 0, s;
    // Un evento o bloque de la agenda que apareció después (o sin hora de alta) no cambia lo que ya salió en pasadas anteriores.
    while (n++ < 12 && (s = S.find(x => x.a <= t && t < x.b && x.propio !== c.tag && (!x.ag || c.t > C.desde || (x.org && x.org <= c.t))))) t = s.b;
    // Lo que espera al silencio sale al terminar; lo que tiene hora, solo si aún llega a tiempo.
    if (c.t < C.reanudar && t >= C.reanudar) continue;
    if (t >= fin || (t !== c.t && (c.hasta ? t > c.hasta : c.limite ? t - c.t > c.limite * 60000 : false))) continue;
    if (enVacaciones(C.st, t, C.tz)) continue;   // 2.25.3 (VAC) · callado: no gasta sitio del tope
    // Lo que sale en esta pasada llega ahora: si ya no llega a tiempo (c.llega), no sale.
    const ahoraSale = t > C.desde && t <= C.ahora;
    if (c.llega && ahoraSale && C.ahora > c.llega) continue;
    // Retrasado por un silencio o por la pasada: el plan dice su hora («A las 4:30 PM: …») en lugar de «En 1 hora».
    L.push({ ...c, t, ...(c.tarde && (t !== c.t || (ahoraSale && C.ahora - c.t > 10 * 60000)) ? { title: c.tarde } : {}) });
  }
  L.sort((a, b) => a.t - b.t || a.clase - b.clase);
  const dormir = L.find(c => c.tag === 'dormir');
  // Un día pasado se simula con el tope que tenía entonces (prefs.maxAntes: el de antes del último cambio y hasta cuándo valió).
  const max = C.sim && +C.prefs.maxAntes?.hasta > fin ? topeDe({ max: C.prefs.maxAntes.v }) : topeDe(C.prefs), env = [];
  let volver = false;
  for (let i = 0; i < L.length && env.length < max; i++) {
    if (i % 50 === 0) presupuesto(C);
    const c = L[i], at = c.t;
    const a = c.lote ? armarLote(c, at, volver) : c.vivo(at) ? c : null;
    if (!a || (a.soloVolver && volver)) continue;
    const clase = a.soloVolver ? 4 : c.clase;
    // Reserva también el recordatorio de acostarse aunque el resto del cupo se llene con otras horas elegidas.
    const reservados = clase <= 1 ? Number(!!dormir && dormir.t > at && dormir.vivo(at)) : L.slice(i + 1).filter(d => d.t > at && (d.lote ? clase === 4 && !!armarLote(d, at, true)
      : (d.soloVolver ? 4 : d.clase) < clase && d.vivo(at))).length;
    if (env.length + 1 + reservados > max) continue;
    env.push({ t: at, tag: a.tag, title: a.title, body: a.body, url: a.url, ...(a.apagar ? { apagar: a.apagar } : {}), franja: c.franja, seguro: !(C.sim && (c.lote ? a.duda : c.duda?.(at))) });
    if (a.soloVolver) volver = true;
  }
  return env.map((a, i) => ({ ...a, body: `${a.body}\n(aviso ${i + 1} de ${max} de hoy)` }));
}
// 2.22.0 (J) · La app guarda en iniciativas4.items solo las 5 de siempre; las demás (organización del tiempo, ideas y journaling) en
// iniciativas4Mas del mismo día. Aquí se leen juntas, sin tocar el estado recibido.
function iniUnir(st) {
  try { const E = st?.enfoque, I = E?.iniciativas4, M = E?.iniciativas4Mas;
    if (!I || typeof I !== 'object' || !Array.isArray(I.items) || !M || typeof M !== 'object' || M.dia !== I.dia || !Array.isArray(M.items)) return st;
    const mas = M.items.filter(x => x && typeof x === 'object' && typeof x.k === 'string' && !I.items.some(y => y && y.k === x.k));
    return mas.length ? { ...st, enfoque: { ...E, iniciativas4: { ...I, items: [...I.items, ...mas] } } } : st; } catch { return st; }
}
// 2.25.3 (VAC) · Modo vacaciones (enfoque.vacaciones): mientras está activo (desde su hora t hasta el final de su último día, si lo tiene;
// sin último día, hasta que la persona vuelve) no sale ningún aviso de esa cuenta, y vuelven solos al pasar su último día. En la simulación
// de un día pasado, los tramos ya terminados (hist: de t a f) también callan. El día de volver y el siguiente no piden agenda de la víspera.
function enVacaciones(st, ms, tz) {
  try {
    const V = st?.enfoque?.vacaciones; if (!V || typeof V !== 'object') return false;
    const a = V.act, f = fechaEn(ms, tz);
    if (a && typeof a === 'object' && fechaOk(a.desde) && ms >= (+a.t || 0) && f >= a.desde && (!fechaOk(a.hasta) || f <= a.hasta)) return true;
    for (const h of acota(V.hist, 200)) if (h && typeof h === 'object' && +h.t > 0 && ms >= +h.t && ms < (+h.f || 0)) return true;
  } catch {}
  return false;
}
function vacVuelta(E, d) {
  try {
    const V = E?.vacaciones; if (!V || typeof V !== 'object' || !fechaOk(d)) return false;
    const es = v => fechaOk(v) && (d === v || d === masDias(v, 1));
    if (V.act && typeof V.act === 'object' && fechaOk(V.act.hasta) && (es(masDias(V.act.hasta, 1)) || (d >= V.act.desde && d <= V.act.hasta))) return true;
    for (const h of acota(V.hist, 200)) if (h && typeof h === 'object' && (es(fechaOk(h.vuelta) ? h.vuelta : h.hasta) || (fechaOk(h.desde) && fechaOk(h.hasta) && d >= h.desde && d <= h.hasta))) return true;
  } catch {}
  return false;
}
// Un día de vacaciones (de desde a la vuelta; las de ahora, de desde en adelante): en los días pasados no cuenta como aviso ignorado
// (pausado, pausaFija) ni para el 70 % de los últimos 14 días (tasaBaja).
function vacDiaSrv(st, d) {
  try {
    const V = st?.enfoque?.vacaciones; if (!V || typeof V !== 'object' || !fechaOk(d)) return false;
    const a = V.act; if (a && typeof a === 'object' && fechaOk(a.desde) && d >= a.desde && (!fechaOk(a.hasta) || d <= masDias(a.hasta, 1))) return true;
    for (const h of acota(V.hist, 200)) if (fechaOk(h.desde) && fechaOk(h.hasta) && d >= h.desde && d <= [h.hasta, fechaOk(h.vuelta) ? h.vuelta : h.hasta].sort().pop()) return true;
  } catch {}
  return false;
}
// Desconexión del teléfono. Cada posición corresponde al día local de inicio
// (lunes = 0). La franja termina ese día o el siguiente si cruza medianoche.
function desconexionValida(d, tz) {
  if (!Array.isArray(d?.dias) || d.dias.length !== 7 || !d.dias.some(Boolean) || ![0, 5, 10, 15, 30, 60].includes(d.antes) ||
      typeof tz !== 'string' || !tz) return false;
  for (const h of d.dias) {
    if (h === null) continue;
    if (typeof h?.inicio !== 'string' || typeof h.fin !== 'string' ||
        !hmOk(h.inicio) || !hmOk(h.fin) || h.inicio === h.fin) return false;
  }
  try { fmtDe(tz); } catch { return false; }
  return true;
}

function franjaDesconexion(tz, d, fecha) {
  const h = d.dias[wd(fecha)];
  if (!h) return null;
  const inicio = aMs(fecha, h.inicio, tz);
  const fin = aMs(h.fin < h.inicio ? masDias(fecha, 1) : fecha, h.fin, tz);
  // El adelanto del reloj puede consumir una franja corta. El anticipo se
  // mide en minutos reales, aunque cambie la fecha o el desfase horario.
  return fin > inicio ? { inicio, fin, aviso: inicio - d.antes * 60000 } : null;
}

// Franja en curso [inicio, fin) o próxima. Las tres horas son instantes en ms.
export function estadoDesconexion(tz, desconexion, ahora = Date.now()) {
  if (!desconexionValida(desconexion, tz) || !Number.isFinite(ahora)) return null;
  const hoy = fechaEn(ahora, tz);
  let activa = null;
  // Ayer puede seguir en curso y la primera repetición podría coincidir con
  // una hora inexistente. En ese caso miramos también la semana siguiente.
  for (let i = -1; i <= 14; i++) {
    const f = franjaDesconexion(tz, desconexion, masDias(hoy, i));
    if (!f || f.fin <= ahora) continue;
    if (f.inicio > ahora) return activa || f;
    activa = f;
  }
  return activa;
}

// Devuelve los avisos de (desde, hasta]. Al programar por adelantado se pasa
// también la hora actual. El servidor omite anticipos y franjas ya vencidos.
export function avisosDesconexion(st, tz, prefs, desde, hasta, ahora = hasta) {
  const d = prefs?.desconexion;
  if (!desconexionValida(d, tz) || !Number.isSafeInteger(d.desde) || d.desde <= 0 ||
      ![desde, hasta, ahora].every(Number.isFinite)) return [];
  desde = Math.max(desde, d.desde);
  if (desde >= hasta) return [];
  // También puede tocar el anticipo de una franja que empieza mañana.
  const primera = fechaEn(desde, tz), ultima = fechaEn(hasta + d.antes * 60000, tz);
  const n = Math.min(366, dias(primera, ultima)), out = [];
  for (let i = 0; i <= n; i++) {
    const f = franjaDesconexion(tz, d, masDias(primera, i));
    if (!f || f.fin <= ahora || f.aviso > hasta || f.inicio <= desde) continue;
    const { inicio, fin, aviso } = f;
    const instantes = aviso < inicio && ahora < inicio ? [aviso, inicio] : [inicio];
    for (const previsto of instantes) {
      if (previsto <= desde || previsto > hasta || enVacaciones(st, previsto, tz)) continue;
      // Si cambia el reloj, el anticipo en minutos reales podría caer dentro
      // de la franja anterior. Nunca sustituye a la notificación de inicio.
      if (previsto < inicio && estadoDesconexion(tz, d, previsto)?.inicio !== inicio) continue;
      const antes = previsto < inicio, hora = hora12(fechaHM(inicio, tz)), final = fechaHM(fin, tz);
      out.push({
        title: (antes ? 'Se acerca la desconexión' : 'Hora de desconectar') + ' · ' + hora,
        body: antes ? 'Termina lo pendiente antes de dejar el teléfono.' : `Tiempo sin teléfono hasta ${art(final)} ${hora12(final)}.`,
        tag: 'op-desconexion', url: './?v=agenda', desconexion: antes ? 'antes' : 'inicio',
        previsto, inicio, fin, revision: d.desde
      });
    }
  }
  return out.sort((a, b) => a.previsto - b.previsto);
}

// Los avisos que se crean en el teléfono tienen su propia hora, fuera del
// agrupamiento y del cupo de sugerencias automáticas. Las vacaciones sí los pausan.
// Android puede pedir varios días de una vez sin simular el resto de la agenda.
export function avisosPersonales(st, tz, prefs, desde, hasta, ahora = hasta) {
  const lista = prefs?.personales;
  const out = avisosDesconexion(st, tz, prefs, desde, hasta, ahora);
  if (!Array.isArray(lista) || !lista.length || !Number.isFinite(desde) || !Number.isFinite(hasta) || hasta <= desde) return out;
  const unicos = new Map();
  for (const a of lista.slice(0, 64)) {
    if (typeof a?.id !== 'string' || !/^[a-zA-Z0-9_-]{1,64}$/.test(a.id) ||
        typeof a.texto !== 'string' || !a.texto.trim() || a.texto.length > 120 ||
        typeof a.hora !== 'string' || !hmOk(a.hora) ||
        typeof a.fecha !== 'string' || !fechaOk(a.fecha) || !Number.isFinite(Date.parse(a.fecha)) || masDias(a.fecha, 0) !== a.fecha ||
        !Array.isArray(a.dias) || a.dias.length > 7 || !a.dias.every(i => Number.isInteger(i) && i >= 0 && i < 7) ||
        !Number.isSafeInteger(a.desde) || a.desde < 0) continue;
    if (!unicos.has(a.id) || a.desde >= unicos.get(a.id).desde) unicos.set(a.id, a);
  }
  const primera = fechaEn(desde, tz), ultima = fechaEn(hasta, tz);
  for (const a of unicos.values()) {
    if (a.fecha > ultima || a.desde >= hasta) continue;
    const repetido = a.dias.length > 0;
    if (!repetido && a.fecha < primera) continue;
    const inicio = a.fecha > primera ? a.fecha : primera;
    const n = repetido ? Math.min(366, dias(inicio, ultima)) : 0;
    for (let i = 0; i <= n; i++) {
      const fecha = masDias(inicio, i);
      if (repetido && !a.dias.includes(wd(fecha))) continue;
      const previsto = aMs(fecha, a.hora, tz);
      if (previsto <= desde || previsto <= a.desde || previsto > hasta || enVacaciones(st, previsto, tz)) continue;
      out.push({ title: a.texto.trim(), body: 'Recordatorio · ' + hora12(fechaHM(previsto, tz)),
        tag: 'personal-' + a.id, url: './?v=agenda', previsto });
    }
  }
  return out.sort((a, b) => a.previsto - b.previsto);
}

const automaticos = ['manana', 'habitos', 'planes', 'proyectos', 'agenda', 'constantes', 'mediodia', 'noche', 'semana'];

// Intervalo abierto por la izquierda (desde, hasta], con instantes en milisegundos y zona IANA.
// En Android se programan las próximas 24 h. La vigencia se comprueba al programar,
// no al final de esa ventana. El servidor sigue calculando hasta el instante de envío.
export function avisos(st, tz, prefs, desde, hasta, ahora = hasta) {
  // Una pasada atrasada nunca entrega recordatorios anteriores a una pausa o a la vuelta.
  if (enVacaciones(st, hasta, tz)) return [];
  const V = st?.enfoque?.vacaciones;
  let reanudar = 0;
  for (const h of acota(V?.hist, 200)) if (+h?.f > reanudar && +h.f <= hasta) reanudar = +h.f;
  if (V?.act && fechaOk(V.act.hasta)) {
    const vuelta = aMs(masDias(V.act.hasta, 1), '00:00', tz);
    if (vuelta > reanudar && vuelta <= hasta) reanudar = vuelta;
  }
  desde = Math.max(desde, reanudar - 1);
  const out = avisosPersonales(st, tz, prefs, desde, hasta, ahora);
  if (automaticos.every(k => prefs?.[k] === false)) return out;
  // La app puede editar el mismo objeto entre pasadas. Las cachés solo valen para esta lectura.
  st = iniUnir(st);
  if (!st || typeof st !== 'object') st = {};
  ESTUDIO.delete(st);
  for (const h of habitosDe(st)) { HORAS.delete(h); FASE.delete(h); }
  const C = { st: st && typeof st === 'object' ? st : {}, tz, prefs: prefs && typeof prefs === 'object' ? prefs : {}, desde, reanudar, ahora, t0: performance.now(), horariosPasados: new Map(), pausasAgenda: new Map() };
  for (const fecha of [...new Set([fechaEn(desde, tz), fechaEn(hasta, tz)])])
    for (const a of planDia(C, fecha)) if (a.t > desde && a.t <= hasta && !enVacaciones(C.st, a.t, tz)) { const { t, franja, seguro, ...x } = a; out.push({ ...x, previsto: t }); }
  return out.sort((a, b) => a.previsto - b.previsto);
}
