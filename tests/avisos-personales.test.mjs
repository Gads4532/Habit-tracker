import test from 'node:test';
import assert from 'node:assert/strict';
import { avisos, avisosPersonales } from '../plan-avisos.mjs';

const zona = 'America/Caracas';
const fecha = '2026-12-14'; // lunes
const ms = (hora, dia = fecha) => Date.parse(dia + 'T' + hora + ':00-04:00');
const aviso = { id: 'lunes_1', texto: 'Preparar la mochila', fecha, hora: '08:15', dias: [], desde: ms('07:30') };
const soloPersonal = {
  manana: false, habitos: false, planes: false, proyectos: false, agenda: false,
  constantes: false, mediodia: false, noche: false, semana: false, personales: [aviso]
};
const tiempos = lista => lista.map(x => x.previsto);

test('solo envía la notificación de este teléfono al llegar su hora, una sola vez', () => {
  const st = { habits: [{ id: 'a', nombre: 'Lectura', horas: ['08:00'] }] };
  const a = ms('08:15');
  const recorrer = (desde, hasta) => avisos(st, zona, soloPersonal, desde, hasta);
  assert.deepEqual(recorrer(ms('00:00'), a - 1), []);
  assert.deepEqual(recorrer(a - 1, a), [{
    title: aviso.texto, body: 'Recordatorio · 8:15 AM', tag: 'personal-lunes_1', url: './?v=agenda', previsto: a
  }]);
  assert.deepEqual(recorrer(a, a + 86400000), []);
  assert.deepEqual(avisos(st, zona, {...soloPersonal, personales: []}, a - 1, a), []);
});

test('edición, campos inválidos y borrado impiden enviar avisos obsoletos', () => {
  const nuevo = {...aviso, hora: '09:00', desde: ms('08:05')};
  const invalidos = [
    { fecha: '2026-02-31', dias: [0] }, { fecha: '2026-13-31' }, { dias: [0,7] }, { hora: '24:00' },
    { texto: '   ' }, { texto: 'a'.repeat(121) }, { id: 'a|b' }, { desde: ms('08:16') }
  ].map((datos, i) => ({...aviso, id: 'a' + i, ...datos}));
  const ejecutar = personales => avisosPersonales({}, zona, {personales}, ms('08:00'), ms('10:00'));
  assert.deepEqual(tiempos(ejecutar([nuevo, aviso, nuevo, ...invalidos, null])), [ms('09:00')]);
  assert.deepEqual(ejecutar([]), []);
});

test('la repetición respeta la fecha inicial, los días escogidos, vacaciones y el cambio de año', () => {
  const st = {enfoque: {vacaciones: {act: {desde: '2026-12-31', hasta: '2027-01-03'}}}};
  const personales = [
    {...aviso, fecha: '2026-12-28', hora: '00:00', dias: [0, 4, 6]},
    {...aviso, id: 'lejana', fecha: '2029-01-01'}
  ];
  assert.deepEqual(tiempos(avisosPersonales(st, zona, {personales}, ms('00:00','2026-12-25'), ms('00:00','2027-01-04'))),
    [ms('00:00','2026-12-28'), ms('00:00','2027-01-04')]);
  assert.deepEqual(tiempos(avisosPersonales(st, zona, {personales: [personales[1]]}, ms('00:00'), ms('12:00','2029-01-01'))),
    [ms('08:15','2029-01-01')]);
  assert.deepEqual(avisos({enfoque: {vacaciones: {act: {desde: fecha}}}}, zona, soloPersonal, ms('08:00'), ms('10:00')), []);
});

test('el aviso personal conserva la hora y no gasta el cupo de avisos automáticos', () => {
  const st = {habits: [{id: 'h', nombre: 'Leer', horas: ['08:00', '09:00', '10:00']}],
    enfoque: {enfoqueLog: [{a: ms('08:10'), b: ms('08:45')}]}};
  const prefs = {...soloPersonal, max: 2, habitos: true};
  const lista = avisos(st, zona, prefs, ms('07:00'), ms('11:00'));
  assert.deepEqual(tiempos(lista), [ms('08:00'), ms('08:15'), ms('09:00')]);
  assert.deepEqual(lista.map(a => a.tag), ['h-h', 'personal-lunes_1', 'h-h']);
});

test('al cambiar la hora local se conserva la hora elegida sin duplicarla en otoño', () => {
  const plan = (fecha, hora, tz) => avisosPersonales({}, tz, {personales: [{...aviso, fecha, hora}]},
    Date.parse(fecha + 'T00:00Z'), Date.parse(fecha + 'T23:59Z'));
  assert.deepEqual(tiempos(plan('2027-03-14','03:15','America/New_York')), [Date.parse('2027-03-14T07:15Z')]);
  assert.deepEqual(tiempos(plan('2027-03-28','02:15','Europe/Madrid')), [Date.parse('2027-03-28T01:15Z')]);
  assert.equal(plan('2027-11-07','01:15','America/New_York').length, 1);
});
