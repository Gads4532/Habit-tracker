import test from 'node:test';
import assert from 'node:assert/strict';
import { avisos } from '../plan-avisos.mjs';

const fecha = '2026-12-12';
const instante = h => Date.parse(fecha + 'T' + h + ':00-04:00');
const prefs = { max: 8, manana: false, mediodia: false, semana: false, noche: false };
const plan = (st, desde = '06:00', hasta = '14:00', opciones = {}) =>
  avisos(st, 'America/Caracas', { ...prefs, ...opciones }, instante(desde), instante(hasta));
const estado = () => ({
  habits: [],
  enfoque: { agendaHoy: { fecha, organizado: 1, items: [] } }
});
const horas = lista => lista.map(x => [x.tag, x.previsto]);

test('Android conserva el aviso de sueño futuro y el servidor descarta el que ya venció', () => {
  const st = estado(), ahora = instante('07:30'), hasta = ahora + 24 * 3600000;
  st.enfoque.horaDormir = '22:30';
  st.enfoque.sueno = {avisoOn: true, avisoMin: 30};
  const parametros = [st, 'America/Caracas', {...prefs, noche:true}, ahora, hasta];
  const dormir = lista => horas(lista.filter(a => a.tag === 'dormir'));
  assert.deepEqual(dormir(avisos(...parametros, ahora)), [['dormir', instante('22:00')]]);
  assert.deepEqual(dormir(avisos(...parametros)), []);
});

test('avisa una sola vez, en la franja correcta y con el destino de cada aviso', () => {
  const st = estado();
  st.habits.push({ id: 'h1', nombre: 'Leer', horas: ['07:00', '13:00'] });
  st.enfoque.agendaHoy.items.push(
    { tipo: 'habito', ref: 'h1', h: '09:00', horaHoy: 1 },
    { tipo: 'libre', id: 'recado', h: '09:30', t: 'Recado' }
  );
  const original = structuredClone(st);
  const a = plan(st, '06:00', '09:00');
  const b = plan(st, '09:00');
  assert.deepEqual(horas([...a, ...b]), [
    ['h-h1', instante('09:00')], ['ag-recado', instante('09:20')], ['h-h1', instante('13:00')]
  ]);
  assert.equal(a[0].url, './?v=hoy');
  assert.equal(b[0].url, './?v=agenda');
  assert.deepEqual(st, original);
  assert.deepEqual(plan(st, '06:00', '14:00', { habitos: false }).map(x => x.tag), ['ag-recado']);
  st.habits[0].horas = ['08:00'];
  st.enfoque.agendaHoy.items = [];
  assert.deepEqual(horas(plan(st)), [['h-h1', instante('08:00')]]);
  st.habits[0].archivado = true;
  assert.deepEqual(plan(st), []);
});

test('respeta el orden, la hora y los minutos de los pasos de la rutina de hoy', () => {
  const st = estado();
  st.habits.push(
    { id: 'r', rutina: true },
    { id: 'dos', nombre: 'Paso dos', padre: 'r', orden: 2 },
    { id: 'uno', nombre: 'Paso uno', padre: 'r', orden: 1, horas: ['08:30'] }
  );
  st.calMas = { dias: { [fecha]: { 'rutina:r': { h: '09:00' } } } };
  st.enfoque.agendaHoy.items.push({ tipo: 'habito', ref: 'uno', h: '09:00', min: 20 });
  assert.deepEqual(horas(plan(st)), [['h-uno', instante('09:00')], ['h-dos', instante('09:20')]]);
  st.log = { uno: { [fecha]: 'full' }, dos: { [fecha]: 'skip' } };
  assert.deepEqual(plan(st), []);
});

test('respeta los silencios, la baja de un aviso y el tope diario', () => {
  const st = estado();
  st.habits.push({ id: 'h1', nombre: 'Leer', horas: ['07:00', '09:00', '10:00'] });
  st.enfoque.enfoqueLog = [{ a: instante('06:30'), b: instante('07:05') }];
  assert.deepEqual(horas(plan(st, '06:00', '14:00', { max: 2 })), [['h-h1', instante('07:05')], ['h-h1', instante('09:00')]]);
  st.enfoque.vacaciones = { act: { desde: fecha, t: instante('06:15') } };
  assert.deepEqual(plan(st), []);
  delete st.enfoque.vacaciones;
  st.habits[0].sinAviso = true;
  assert.deepEqual(plan(st), []);
});

test('estudio por cantidad sin minutos ni tema, jornada atrasada y dos turnos sin duplicados', () => {
  const st = estado();
  const ruta = {
    id: 'r', materia: 'm', fecha: '2026-12-17', metaTipo: 'ej', metaEj: 14, hechos: {},
    turnos: { [fecha]: { horas: ['08:00', '10:00'] } },
    plan: [
      { id: 'uno', d: '2026-12-11', h: '07:00', min: 0, ej: 8, sn: 1 },
      { id: 'dos', d: fecha, h: '10:00', min: 25, ej: 6, sn: 2 },
      { id: 'tres', d: fecha, h: '11:00', min: 25, ej: 6, sn: 3 }
    ]
  };
  st.enfoque.estudio = { materias: [{ id: 'm', nombre: 'Cálculo II' }], rutas: [ruta] };
  st.enfoque.agendaHoy.items.push({ id: 'est', tipo: 'estudio', ref: 'uno', h: '08:00', t: 'Estudio' });
  const a = plan(st);
  assert.deepEqual(horas(a), [['est-uno', instante('08:00')]]);
  assert.match(a[0].title, /Cálculo II/);
  assert.match(a[0].body, /8 ejercicios/);
  assert.equal(a[0].url, './?v=estudio');
  const resumen = plan(st, '06:00', '07:30', { manana: true })[0];
  assert.match(resumen.body, /8 ejercicios/);
  assert.doesNotMatch(resumen.body, /\d+ min/);
  ruta.hechos.uno = { en: instante('08:45'), ej: 8 };
  assert.deepEqual(horas(plan(st, '08:45')), [['est-dos', instante('10:00')]]);
  ruta.hechos.dos = { en: instante('10:25'), ej: 6 };
  assert.deepEqual(plan(st, '10:25'), []);
});

test('al mover, ocultar o terminar una ruta se actualiza el aviso en la misma sesión', () => {
  const st = estado();
  const ruta = { id: 'r', nombre: 'Parcial', fecha: '2026-12-20', plan: [{ id: 'a', d: fecha, h: '09:00', min: 25 }] };
  st.enfoque.estudio = { rutas: [ruta] };
  const A = st.enfoque.agendaHoy;
  A.items.push({ tipo: 'estudio', ref: 'a', h: '10:00', id: 'i1' });
  assert.deepEqual(horas(plan(st)), [['est-a', instante('10:00')]]);
  A.ocultos = ['a'];
  assert.deepEqual(plan(st), []);
  A.ocultos = [];
  ruta.terminada = true;
  assert.deepEqual(plan(st), []);
});

test('las sesiones preparadas conservan su fecha, hora y ejercicios al moverlas', () => {
  const st = estado(), manana = '2026-12-13';
  const bloque = (id, d, h, cantidad) => ({ id, d, h, min: 35, ej: 15,
    preparada: { min: 40, cantidad, titulo: 'Preparación ' + id, claves: [], mod: 1 } });
  const ruta = { id: 'r', nombre: 'Parcial', fecha: '2026-12-19', metaTipo: 'ambas', metaEj: 50,
    hechos: {}, turnos: { [fecha]: { horas: ['07:05'] }, [manana]: { horas: [] } },
    plan: [bloque('ayer', '2026-12-11', '08:20', 1), bloque('a', fecha, '10:10', 5),
      bloque('b', fecha, '11:25', 2), bloque('c', manana, '11:00', 3)] };
  st.enfoque.estudio = { rutas: [ruta] };
  const A = st.enfoque.agendaHoy;
  A.items.push({ tipo: 'estudio', ref: 'a', id: 'i1', h: '09:45', horaHoy: 1, minMan: 1, min: 17 });
  const programados = plan(st);
  assert.deepEqual(horas(programados), [['est-a', instante('10:10')], ['est-b', instante('11:25')]]);
  assert.match(programados[0].body, /5 ejercicios/);
  assert.match(programados[1].body, /2 ejercicios/);
  const resumen = plan(st, '06:00', '07:30', { manana: true })[0];
  assert.match(resumen.body, /35 min/);
  Object.assign(ruta.plan[1], { d: manana, h: '09:15' });
  assert.deepEqual(plan(st).map(a => a.tag), ['est-b']);
  const dia = 86400000;
  const siguientes = avisos(st, 'America/Caracas', prefs, instante('06:00') + dia, instante('14:00') + dia);
  assert.deepEqual(horas(siguientes), [['est-a', instante('09:15') + dia], ['est-c', instante('11:00') + dia]]);
  A.ocultos = ['b'];
  assert.deepEqual(plan(st), []);
  A.ocultos = [];
  ruta.hechos.b = { en: instante('07:51'), min: 42, ej: 2 };
  assert.deepEqual(plan(st), []);
});

test('los intervalos de Patrones y las excepciones de un día llegan al plan de avisos', () => {
  const st = estado();
  const h = { id: 'h1', nombre: 'Leer', creado: '2026-12-01', horas: ['09:00'],
    intervalo: { de: '2026-12-10', n: 3 } };
  st.habits.push(h);
  const citas = () => plan(st).filter(a => a.previsto === instante('09:00'));
  assert.equal(citas().length, 0);
  h.intervalo.n = 2;
  assert.equal(citas().length, 1);
  h.intervalo.n = 3;
  h.diasPuntuales = { [fecha]: true };
  assert.equal(citas().length, 1);
  delete h.diasPuntuales;
  h.intervalosAnteriores = [{...h.intervalo, hasta:'2026-12-13'}];
  h.intervalo = { de:'2026-12-13', n: 2 };
  assert.equal(citas().length, 0);
});
