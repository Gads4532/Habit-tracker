import test from 'node:test';
import assert from 'node:assert/strict';
import { avisos } from '../plan-avisos.mjs';

const lunes = '2026-12-14';
const hora = (fecha, hm) => Date.parse(fecha + 'T' + hm + ':00-04:00');
const prefs = { max: 8, manana: false, mediodia: false, semana: false, noche: false, agenda: false };
function horas(st, fecha = lunes) {
  const inicio = hora(fecha, '00:00');
  return avisos(st, 'America/Caracas', prefs, inicio, hora(fecha, '23:59'))
    .map(a => [a.tag, a.previsto]);
}
const estado = () => ({
  habits: [
    { id: 'r', rutina: true },
    { id: 'a', nombre: 'Preparar', padre: 'r', orden: 0, horas: ['07:00'], min: 10,
      horarioSemanal: { 0: { h: '08:00', min: 12 }, 6: { h: '21:00', min: 20 } } },
    { id: 'b', nombre: 'Leer', padre: 'r', orden: 1,
      horarioSemanal: { 0: { h: '08:12', min: 5 }, 6: { h: '21:20', min: 5 } } }
  ],
  enfoque: { agendaHoy: { fecha: lunes, organizado: 1, items: [] } }
});

test('Los avisos de la rutina usan el día local cada semana y conservan la plantilla para el resto', () => {
  const st = estado(), copia = structuredClone(st);
  for (const [fecha, a, b] of [
    [lunes, '08:00', '08:12'], ['2026-12-15', '07:00', '07:10'],
    ['2026-12-20', '21:00', '21:20'], ['2026-12-21', '08:00', '08:12']
  ]) {
    assert.deepEqual(horas(st, fecha), [['h-a', hora(fecha, a)], ['h-b', hora(fecha, b)]]);
  }
  assert.deepEqual(st, copia);
});

test('Un día añadido a la rutina se repite a partir de su fecha de inicio y desaparece al restablecerlo', () => {
  const st = estado();
  for (const h of st.habits.slice(1)) {
    h.dias = [2];
    h.horarioSemanal[0].desde = lunes;
  }
  assert.deepEqual(horas(st, '2026-12-07'), []);
  for (const fecha of [lunes, '2026-12-21']) {
    assert.deepEqual(horas(st, fecha), [['h-a', hora(fecha, '08:00')], ['h-b', hora(fecha, '08:12')]]);
  }
  assert.deepEqual(horas(st, '2026-12-20'), []); // Cambiar una hora sin «desde» no activa otro día.
  st.habits[1].horarioSemanal[0] = { en: 15 };
  st.habits[2].horarioSemanal[0] = { en: 15 };
  assert.deepEqual(horas(st), []);
});

test('Un día activo o puntual anterior a la nueva regla sigue usando la hora habitual', () => {
  const st = estado();
  st.habits[1].dias = [2];
  st.habits[1].diasPuntuales = { [lunes]: true };
  for (const h of st.habits.slice(1)) h.horarioSemanal[0].desde = '2026-12-15';
  assert.deepEqual(horas(st), [['h-a', hora(lunes, '07:00')], ['h-b', hora(lunes, '07:10')]]);
});

test('Una copia automática sigue la semana actualizada y conserva las demás citas del hábito', () => {
  const st = estado();
  st.habits[1].horas.push('13:00');
  st.enfoque.agendaHoy.items = [
    { tipo: 'habito', ref: 'a', h: '07:00', hf: '07:00', min: 10 },
    { tipo: 'habito', ref: 'b', h: '07:10', hf: '', cad: 1 }
  ];
  assert.deepEqual(horas(st), [['h-a', hora(lunes, '08:00')], ['h-b', hora(lunes, '08:12')], ['h-a', hora(lunes, '13:00')]]);
  st.habits[1].horarioSemanal[0] = { en: 15 };
  st.habits[2].horarioSemanal[0] = { en: 15 };
  assert.deepEqual(horas(st), [['h-a', hora(lunes, '07:00')], ['h-b', hora(lunes, '07:10')], ['h-a', hora(lunes, '13:00')]]);
});

test('La hora de un hábito suelto se puede cambiar sin romper los pasos encadenados', () => {
  const st = estado();
  delete st.habits[1].padre;
  delete st.habits[2].padre;
  st.habits[2].despues = 'a';
  st.enfoque.agendaHoy.items = [{ tipo: 'habito', ref: 'a', h: '10:00', horaHoy: 1 }];
  assert.deepEqual(horas(st), [['h-a', hora(lunes, '10:00')], ['h-b', hora(lunes, '10:12')]]);
  st.enfoque.agendaHoy.items[0].minMan = 1;
  st.enfoque.agendaHoy.items[0].min = 30;
  assert.deepEqual(horas(st), [['h-a', hora(lunes, '10:00')], ['h-b', hora(lunes, '10:30')]]);
  const siguiente = '2026-12-21';
  assert.deepEqual(horas(st, siguiente), [['h-a', hora(siguiente, '08:00')], ['h-b', hora(siguiente, '08:12')]]);
});

test('Prevalecen las excepciones por fecha, los ajustes de agenda y las marcas de completado', () => {
  const st = estado();
  st.calMas = { dias: { [lunes]: { 'rutina:r': { h: '09:00' } } } };
  st.calendario = { dias: { [lunes]: { 'hab:a': { min: 18 } } } };
  assert.deepEqual(horas(st), [['h-a', hora(lunes, '09:00')], ['h-b', hora(lunes, '09:18')]]);
  delete st.calMas;
  st.enfoque.agendaHoy.items.push({ tipo: 'habito', ref: 'b', h: '11:00', horaHoy: 1 });
  st.calendario.dias[lunes]['hab:a'].h = '09:30';
  assert.deepEqual(horas(st), [['h-a', hora(lunes, '09:30')], ['h-b', hora(lunes, '11:00')]]);
  st.log = { a: { [lunes]: 'full' }, b: { [lunes]: 'min' } };
  assert.deepEqual(horas(st), []);
  st.habits[1].dias = st.habits[2].dias = [2];
  assert.deepEqual(horas(st, '2026-12-21'), []);
});
