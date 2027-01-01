import test from 'node:test';
import assert from 'node:assert/strict';
import { avisos } from '../plan-avisos.mjs';

const lunes = '2026-12-14', martes = '2026-12-15';
const ms = (d, hm) => Date.parse(d + 'T' + hm + ':00-04:00');
const prefs = {
  manana: false, planes: false, proyectos: false, constantes: false, mediodia: false,
  noche: false, semana: false, agenda: true, habitos: true, max: 8,
};
const habito = { id: 'a', nombre: 'Lectura', horas: ['07:00'], avisoDiario: true };
const fila = (ref, h, extra) => ({ id: 'fila-' + ref, ref, tipo: 'habito', h, horaHoy: 1, ...extra });
const hoy = (items, extra) => ({ agendaHoy: { fecha: lunes, items, ...extra } });
function dia(st, fecha = lunes, opciones = {}) {
  return avisos(st, 'America/Caracas', { ...prefs, ...opciones }, ms(fecha, '00:00'), ms(fecha, '23:59'))
    .map(a => [a.tag, a.previsto]);
}

test('La hora de Agenda sustituye solo esa cita del día, sin duplicar ni mutar la plantilla', () => {
  const st = { habits: [{ ...habito, horas: ['07:00', '19:00'] }], enfoque: hoy([fila('a', '15:40')]) };
  const copia = structuredClone(st);
  const esperado = [['h-a', ms(lunes, '15:40')], ['h-a', ms(lunes, '19:00')]];
  assert.deepEqual(dia(st), esperado);
  assert.deepEqual(dia(st, lunes, { agenda: false }), esperado);
  assert.deepEqual(dia(st, lunes, { habitos: false }), []);
  assert.deepEqual(dia(st, martes), [['h-a', ms(martes, '07:00')], ['h-a', ms(martes, '19:00')]]);
  assert.deepEqual(st, copia);
});

test('La hora, el nombre, la señal, el lugar y el mínimo de una fecha llegan al aviso de ese día', () => {
  const campo = valor => ({ valor, en: ms(lunes, '06:00') });
  const h = { ...habito, despuesDe: 'desayunar', lugar: 'casa', minima: 'Leer una página', detallesDia: {
    [lunes]: { nombre: campo('Repasar álgebra'), despuesDe: campo('al salir'), lugar: campo('la biblioteca'), minima: campo('Abrir la guía') },
    [martes]: { nombre: campo(null), lugar: campo(null), minima: campo('') },
  } };
  const st = { habits: [h], enfoque: hoy([fila('a', '15:40')]) };
  const copia = structuredClone(st);
  const texto = d => avisos(st, 'America/Caracas', { ...prefs, manana: true, hora: '08:00' }, ms(d, '00:00'), ms(d, '23:59'));
  const avisosHoy = texto(lunes), a = avisosHoy.find(x => x.tag === 'h-a');
  assert.equal(a.previsto, ms(lunes, '15:40'));
  assert.match(a.title, /Repasar álgebra/);
  assert.match(a.body, /Al salir · En la biblioteca/);
  assert.match(a.body, /Abrir la guía/);
  assert.match(avisosHoy.find(x => x.tag === 'resumen').body, /Repasar álgebra/);
  const b = texto(martes).find(x => x.tag === 'h-a');
  assert.equal(b.previsto, ms(martes, '07:00'));
  assert.match(b.title, /Lectura/);
  assert.match(b.body, /Después de desayunar · En casa/);
  assert.doesNotMatch(b.body, /Abrir la guía|Leer una página/);
  assert.deepEqual(st, copia);
});

test('Los hábitos encadenados y los planes para volver usan los detalles de su fecha', () => {
  const nombre = { valor: 'Ordenar apuntes', en: ms(lunes, '06:00') };
  const a = { ...habito, padre:'r', detallesDia: { [lunes]: { nombre } } };
  const b = { ...habito, id: 'b', padre:'r' };
  const st = { habits:[a,b], enfoque: hoy([fila('a', '13:00', { min: 25 })]) };
  const lista = () => avisos(st, 'America/Caracas', prefs, ms(lunes, '00:00'), ms(lunes, '23:59'));
  assert.match(lista().find(x => x.tag === 'h-b').title, /después de Ordenar apuntes/);
  a.retomar = { d:lunes, hora:'10:00' };
  assert.match(lista().find(x => x.tag === 'rt-a').title, /Ordenar apuntes/);
});

test('Si la nueva hora coincide con otro aviso solo sale una vez, incluso entre pasadas', () => {
  const st = { habits: [{ ...habito, horas: ['07:00', '19:00'] }], enfoque: hoy([fila('a', '19:00')]) };
  const pasada = (desde, hasta) => avisos(st, 'America/Caracas', prefs, ms(lunes, desde), ms(lunes, hasta));
  assert.deepEqual(pasada('06:50', '07:05'), []);
  assert.deepEqual(pasada('18:45', '19:00').map(x => x.tag), ['h-a']);
  assert.deepEqual(pasada('19:00', '19:15'), []);
});

test('Una fecha añadida fuera de los días habituales usa el plan guardado antes de abrir la app', () => {
  const st = {
    habits: [{ ...habito, dias: [2], diasPuntuales: { [lunes]: true } }],
    enfoque: { agendaPlanes: { [lunes]: { items: [fila('a', '10:00')], organizado: 0 } } },
  };
  assert.deepEqual(dia(st), [['h-a', ms(lunes, '10:00')]]);
  assert.deepEqual(dia(st, martes, { agenda: false }), []);
});

test('Los hábitos de una meta profunda avisan solo en los días de su fase, incluidos inicio y fin', () => {
  const mp = { id: 'm', desde: lunes, hasta: martes, pausas: [] };
  const st = { habits: [{ ...habito, mp }], enfoque: hoy([fila('a', '10:00')]) };
  const opts = { agenda: false };
  assert.deepEqual(dia(st, '2026-12-13', opts), []);
  assert.deepEqual(dia(st, lunes, opts), [['h-a', ms(lunes, '10:00')]]);
  assert.deepEqual(dia(st, martes, opts), [['h-a', ms(martes, '07:00')]]);
  assert.deepEqual(dia(st, '2026-12-16', opts), []);
});

test('Ni las citas puntuales ni el plan para volver reactivan una fase pausada o bloqueada', () => {
  for (const mp of [
    { id: 'm', desde: '', hasta: '', pausas: [] },
    { id: 'm', desde: lunes, hasta: '', pausas: [{ de: lunes, a: '' }] },
    { id: 'm', desde: '2026-12-01', hasta: '', pausas: [{ de: '2026-12-02', a: '2026-12-03' }, { de: '2026-12-13', a: lunes }] },
  ]) {
    const h = { ...habito, mp, dias: [1], diasPuntuales: { [lunes]: true }, retomar: { d: lunes, hora: '11:00' } };
    const st = { habits: [h, { ...habito, id: 'otro' }], enfoque: hoy([fila('a', '10:00')]) };
    assert.deepEqual(dia(st), [['h-otro', ms(lunes, '07:00')]]);
    const avisos = dia(st, martes);
    assert.equal(avisos.some(([tag]) => tag === 'h-a'), mp.pausas.at(-1)?.a === lunes);
  }
});

test('La rutina sigue el inicio y la duración editados, salvo pasos con hora propia ese día', () => {
  const habits = ['a', 'b', 'c', 'd'].map(id => ({ ...habito, id, padre: 'rutina' }));
  const st = { habits, enfoque: hoy([
    fila('a', '13:00', { min: 25 }), fila('c', '17:00', { cad: 1, min: 10 }),
  ]) };
  assert.deepEqual(dia(st), [
    ['h-a', ms(lunes, '13:00')], ['h-b', ms(lunes, '13:25')],
    ['h-c', ms(lunes, '17:00')], ['h-d', ms(lunes, '17:10')],
  ]);
});

test('Quitar, deshacer y dejar sin hora se aplican solamente al día indicado', () => {
  const st = { habits: [habito], enfoque: hoy([], { quit: { 'habito:a': 100 } }) };
  const opts = { agenda: false };
  assert.deepEqual(dia(st, lunes, opts), []);
  st.enfoque.agendaHoy.quit['habito:a'] = -200;
  assert.deepEqual(dia(st, lunes, opts), [['h-a', ms(lunes, '07:00')]]);
  st.enfoque.agendaHoy.items = [fila('a', '')];
  assert.deepEqual(dia(st, lunes, opts), []);
  assert.deepEqual(dia(st, martes, opts), [['h-a', ms(martes, '07:00')]]);
});

test('Los hábitos completados, justificados, archivados, protegidos o silenciados no avisan', () => {
  for (const marca of ['full', 'min', 'just', 'skip']) {
    const st = { habits: [habito], log: { a: { [lunes]: marca } }, enfoque: hoy([fila('a', '10:00')]) };
    assert.deepEqual(dia(st, lunes, { agenda: false }), []);
  }
  for (const extra of [{ archivado: true }, { protegidos: [lunes] }, { sinAviso: true }]) {
    const st = { habits: [{ ...habito, ...extra }], enfoque: hoy([fila('a', '10:00')]) };
    assert.deepEqual(dia(st, lunes, { agenda: false }), []);
  }
});

test('El aviso de agenda vacía respeta la confirmación y las actividades con hora', () => {
  assert.deepEqual(dia({}), [['agenda', ms(lunes, '09:30')]]);
  assert.deepEqual(dia({ enfoque: { agendaRegla: { ev: { [lunes]: { r: 'ok' } } } } }), []);
  const libre = { tipo: 'libre', id: 'x', t: 'Reunión', h: '11:00' };
  assert.deepEqual(dia({ enfoque: hoy([libre]) }), [['ag-x', ms(lunes, '10:50')]]);
});

test('La hora puntual sigue respetando los eventos, las vacaciones y el tope diario', () => {
  const evento = { tipo: 'evento', id: 'evt', h: '15:30', min: 30 };
  const st = { habits: [{ ...habito, horas: ['07:00', '17:00', '19:00'] }], enfoque: hoy([evento, fila('a', '15:40')]) };
  assert.deepEqual(dia(st, lunes, { max: 2 }), [['h-a', ms(lunes, '16:00')], ['h-a', ms(lunes, '17:00')]]);
  st.enfoque.vacaciones = { act: { desde: lunes, hasta: martes } };
  assert.deepEqual(dia(st), []);
});

test('El horario confirmado de una tarea recurrente y una jornada solo afecta a esa fecha', () => {
  const items = [
    { id: 't', tipo: 'tarea', ref: 'a', h: '09:30', min: 35, horaHoy: 1, minMan: 1 },
    { id: 'e', tipo: 'estudio', ref: 'sesion', h: '10:10', min: 45, horaHoy: 1, minMan: 1 },
    { id: 'c', tipo: 'cons', ref: 'constante', h: '11:40', min: 20, horaHoy: 1, minMan: 1 },
  ];
  const plan = { fecha: lunes, organizado: 1, items };
  const st = {
    tareas: { items: [{ id: 'a', titulo: 'Preparar la clase', repite: 'dia', hora: '08:00' }] },
    enfoque: {
      agendaPlanes: { [lunes]: plan },
      constantes: [{ id: 'constante', t: 'Revisar apuntes', h: '18:30', min: 15 }],
      estudio: { rutas: [{
        id: 'r', nombre: 'Dibujo', fecha: '2026-12-19',
        plan: [{ id: 'sesion', d: lunes, h: '13:00', min: 25 }],
        turnos: { [lunes]: { horas: ['14:00'] }, [martes]: { horas: ['15:00'] } },
      }] },
    },
  };
  const previsto = [
    ['ag-t', ms(lunes, '09:20')], ['est-sesion', ms(lunes, '10:10')], ['cons-constante', ms(lunes, '11:40')],
  ];
  const opciones = { constantes: true };
  assert.deepEqual(dia(st, lunes, opciones), previsto);
  st.tareas.items[0].hecha = true;
  st.tareas.items.push({ id: 'siguiente', origen: 'a', repite: 'dia', fecha: lunes, hora: '08:00' });
  assert.deepEqual(dia(st, lunes, opciones), previsto);
  st.enfoque.agendaHoy = plan;
  delete st.enfoque.agendaPlanes[lunes];
  assert.deepEqual(dia(st, lunes, opciones), previsto);
  const avisosHoy = avisos(st, 'America/Caracas', { ...prefs, ...opciones }, ms(lunes, '00:00'), ms(lunes, '23:59'));
  assert.match(avisosHoy.find(x => x.tag === 'cons-constante').body, /20 min/);
  assert.deepEqual(dia(st, martes, opciones), [
    ['est-sesion', ms(martes, '15:00')], ['cons-constante', ms(martes, '18:30')],
  ]);
});

test('La pausa por tres avisos ignorados usa la hora de cada agenda guardada', () => {
  const anteriores = ['2026-12-11', '2026-12-12', '2026-12-13'];
  const estado = (hora, hoyAMediodia = false) => ({
    habits: [habito],
    enfoque: {
      avisosDesde: anteriores[0],
      agendaHist: Object.fromEntries(anteriores.map(d => [d, [{ tipo: 'habito', ref: 'a', h: hora }]])),
      ...hoy(hoyAMediodia ? [fila('a', '12:00')] : []),
    },
  });
  assert.deepEqual(dia(estado('12:00')), [['h-a', ms(lunes, '07:00')]]);
  assert.deepEqual(dia(estado('12:00', true)), []);
  assert.deepEqual(dia(estado('07:00')), []);
});
