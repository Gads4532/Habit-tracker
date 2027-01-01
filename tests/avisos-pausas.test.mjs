import test from 'node:test';
import assert from 'node:assert/strict';
import { avisos } from '../plan-avisos.mjs';

const lunes = '2026-12-14';
const hora = (fecha, hm) => Date.parse(fecha + 'T' + hm + ':00-04:00');
const prefs = { max: 8, manana: false, mediodia: false, semana: false, noche: false };
const regla = (clave, cambios = {}) => ({ clave, desde: lunes, hasta: '', dias: [], m: 1, ...cambios });
const estado = (items = [], agPausas = {}) => ({
  enfoque: { agendaHoy: { fecha: lunes, organizado: 1, items }, agPausas }
});
const plan = (st, fecha = lunes, opciones = {}) =>
  avisos(st, 'America/Caracas', { ...prefs, ...opciones }, hora(fecha, '00:00'), hora(fecha, '23:59'));
const tags = (...args) => plan(...args).map(a => a.tag);

test('Los límites son inclusivos y los días se interpretan en la fecha local de cada rutina', () => {
  const st = estado([], { r: regla('rutina:am', { hasta: '2026-12-20', dias: [0, 6] }) });
  st.habits = [
    { id: 'am', rutina: true },
    { id: 'a', nombre: 'Estirar', horas: ['07:00'], min: 10, padre: 'am', orden: 0 },
    { id: 'b', nombre: 'Correr', horas: ['07:10'], padre: 'am', orden: 1 },
    { id: 'c', nombre: 'Leer', horas: ['09:00'] }
  ];
  const copia = structuredClone(st);
  for (const fecha of [lunes, '2026-12-20']) assert.deepEqual(tags(st, fecha), ['h-c']);
  for (const fecha of ['2026-12-13', '2026-12-15', '2026-12-21']) assert.deepEqual(tags(st, fecha), ['h-a', 'h-b', 'h-c']);
  assert.deepEqual(st, copia);
  st.enfoque.agPausas.r.baja = 1;
  st.enfoque.agPausas.paso = regla('habito:b');
  assert.deepEqual(tags(st), ['h-a', 'h-c']);
});

test('Las pausas de una copia libre, un espacio y una serie dejan intactas las filas homónimas', () => {
  const libre = (id, h, extra) => ({ id, tipo: 'libre', h, t: 'Paseo', ...extra });
  const st = estado([
    libre('uno', '08:00'), libre('dos', '10:00', { esp: 'patio', serieAgenda: 'grupo' }),
    libre('tres', '12:00', { serieAgenda: 'grupo' }), libre('cuatro', '14:00')
  ]);
  assert.deepEqual(tags(st), ['ag-uno', 'ag-dos', 'ag-tres', 'ag-cuatro']);
  st.enfoque.agPausas = { a: regla('libre:uno'), b: regla('libre:esp:patio'), c: regla('libre:serie:grupo') };
  assert.deepEqual(tags(st), ['ag-cuatro']);
  st.enfoque.agPausas.b.baja = 2;
  assert.deepEqual(tags(st), ['ag-dos', 'ag-cuatro']);
});

test('Descarta reglas anuladas o mal formadas sin silenciar el resto del día', () => {
  const clave = 'libre:id';
  const st = estado([{ tipo: 'libre', id: 'id', h: '09:00', t: 'Paseo' }], {
    a: regla(clave, { baja: true }), b: regla(clave, { dias: [0, 7] }), c: regla(clave, { m: 0 }),
    d: regla(clave, { hasta: 'mañana' }), e: null
  });
  assert.deepEqual(tags(st), ['ag-id']);
});

test('Una pausa alcanza a descendientes de tareas y series, sin suprimir otras ramas', () => {
  const fila = (ref, h) => ({ id: ref, tipo: 'tarea', ref, h });
  const st = estado([fila('hija', '08:00'), fila('prima', '10:00'), fila('copia', '12:00')]);
  st.tareas = { items: [
    { id: 'hija', titulo: 'Hija', origen: 'madre' }, { id: 'madre', origen: 'rama' },
    { id: 'rama', origen: 'raiz' }, { id: 'prima', titulo: 'Prima', origen: 'raiz' },
    { id: 'copia', titulo: 'Copia', serieAgenda: 'serie' }
  ] };
  assert.deepEqual(tags(st), ['ag-hija', 'ag-prima', 'ag-copia']);
  st.enfoque.agPausas = { a: regla('tarea:rama'), b: regla('tarea:serie') };
  assert.deepEqual(tags(st), ['ag-prima']);
  st.enfoque.agPausas.a.clave = 'tarea:raiz';
  assert.deepEqual(tags(st), []);
});

test('El plan de la víspera respeta una pausa de la tarea que reemplazó a la completada', () => {
  const st = estado();
  st.enfoque.agendaHoy.fecha = '2026-12-13';
  st.enfoque.agendaPlanes = { [lunes]: { organizado: 1, items: [{ id: 'fila', tipo: 'tarea', ref: 'ayer', h: '09:00' }] } };
  st.tareas = { items: [
    { id: 'ayer', hecha: true, repite: 'diaria' }, { id: 'hoy', origen: 'ayer', fecha: lunes, titulo: 'Leer' }
  ] };
  assert.deepEqual(tags(st), ['ag-fila']);
  st.enfoque.agPausas.a = regla('tarea:hoy');
  assert.deepEqual(tags(st), []);
});

test('También filtra las fuentes de estudio, constantes y bloques, sin editar avisos personales', () => {
  const st = estado();
  st.enfoque.estudio = { rutas: [{ id: 'r', nombre: 'Curso', fecha: '2026-12-20', plan: [{ id: 'a', d: lunes, h: '09:00', min: 25 }] }] };
  st.enfoque.constantes = [{ id: 'b', t: 'Repasar', h: '11:00' }];
  st.enfoque.bloquesT = [{ id: 'c', fecha: lunes, t: 'Escribir', h: '15:00', min: 30 }];
  const opts = { personales: [{ id: 'a', texto: 'Curso', fecha: lunes, hora: '09:00', dias: [], desde: hora(lunes, '06:00') }] };
  assert.deepEqual(tags(st), ['est-a', 'cons-b', 'ag-bt:c']);
  st.enfoque.agPausas = { a: regla('estudio:a'), b: regla('cons:b'), c: regla('bt:c') };
  assert.deepEqual(tags(st, lunes, opts), ['personal-a']);
  st.enfoque.agPausas.a.baja = true;
  assert.deepEqual(tags(st), ['est-a']);
});

test('El resumen de hoy y la reserva de mañana usan las pausas de cada día', () => {
  const item = { tipo: 'libre', id: 'viaje', h: '10:00', t: 'Viaje' };
  const st = estado([item], { a: regla('libre:viaje', { hasta: lunes }) });
  st.enfoque.agendaPlanes = { '2026-12-15': { organizado: 1, items: [item] } };
  const opciones = { manana: true, noche: true };
  const cuerpo = tag => plan(st, lunes, opciones).find(a => a.tag === tag).body;
  assert.doesNotMatch(cuerpo('resumen'), /Viaje/);
  assert.match(cuerpo('noche'), /Viaje/);
  st.enfoque.agPausas.a.hasta = '';
  assert.doesNotMatch(cuerpo('noche'), /Viaje/);
});
