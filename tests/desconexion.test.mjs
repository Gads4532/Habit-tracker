import test from 'node:test';
import assert from 'node:assert/strict';
import { avisos, avisosPersonales, avisosDesconexion, estadoDesconexion } from '../plan-avisos.mjs';

const tz = 'America/Caracas';
const ms = (hora, fecha = '2026-12-14') => Date.parse(fecha + 'T' + hora + ':00-04:00'); // lunes
const laboral = { inicio: '22:00', fin: '06:00' };
const finde = { inicio: '23:30', fin: '08:00' };
const semana = [laboral, laboral, laboral, laboral, laboral, finde, finde];
const plan = { dias: semana, antes: 15, desde: ms('07:00', '2026-12-01') };
const prefs = {
  manana: false, habitos: false, planes: false, proyectos: false, agenda: false, constantes: false,
  mediodia: false, noche: false, semana: false, desconexion: plan
};
const momentos = lista => lista.map(x => [x.desconexion, x.previsto]);

test('el día de inicio fija el horario hasta la mañana siguiente, incluso al cambiar de semana', () => {
  const antes = estadoDesconexion(tz, plan, ms('07:59'));
  assert.deepEqual(antes, {
    inicio: ms('23:30', '2026-12-13'), fin: ms('08:00'), aviso: ms('23:15', '2026-12-13')
  });
  const lunes = {inicio: ms('22:00'), fin: ms('06:00', '2026-12-15'), aviso: ms('21:45')};
  for (const t of [ms('08:00'), lunes.aviso, lunes.inicio, lunes.fin - 1])
    assert.deepEqual(estadoDesconexion(tz, plan, t), lunes);
  assert.equal(estadoDesconexion(tz, plan, lunes.fin).inicio, ms('22:00', '2026-12-15'));
  assert.equal(estadoDesconexion(tz, plan, ms('07:00', '2026-12-19')).inicio, ms('23:30', '2026-12-19'));
});

test('la notificación de inicio reemplaza el preaviso en la bandeja y solo se entrega una vez por turno', () => {
  const inicio = ms('22:00'), fin = ms('06:00', '2026-12-15'), aviso = ms('21:45');
  const emitir = (desde, hasta) => avisos({}, tz, prefs, desde, hasta);
  assert.deepEqual(emitir(ms('20:00'), aviso - 1), []);
  const previo = emitir(aviso - 1, aviso);
  const aTiempo = emitir(aviso, inicio);
  assert.deepEqual(momentos(previo), [['antes', aviso]]);
  assert.deepEqual(momentos(aTiempo), [['inicio', inicio]]);
  assert.deepEqual(emitir(inicio, inicio + 60000), []);
  for (const n of [...previo, ...aTiempo]) {
    assert.equal(n.tag, 'op-desconexion');
    assert.equal(n.url, './?v=agenda');
    assert.equal(n.inicio, inicio);
    assert.equal(n.fin, fin);
    assert.equal(n.revision, plan.desde);
    assert.match(n.title, /10:00 PM/);
  }
  assert.match(aTiempo[0].body, /6:00 AM/);
  assert.deepEqual(avisosPersonales({}, tz, prefs, aviso, inicio), aTiempo);
  // Un envío atrasado no presenta un preaviso fuera de hora ni una desconexión que ya terminó.
  assert.deepEqual(emitir(aviso - 1, inicio + 30000), aTiempo);
  assert.deepEqual(emitir(aviso - 1, fin), []);
});

test('el anticipo de una hora puede caer el año anterior y no depende del día en que se entrega', () => {
  const viernes = {inicio:'00:05', fin:'01:00'};
  const d = {...plan, dias:[null, null, null, null, viernes, null, null], antes:60};
  const aviso = ms('23:05', '2026-12-31'), inicio = ms('00:05', '2027-01-01');
  const f = estadoDesconexion(tz, d, aviso);
  assert.deepEqual(f, {aviso, inicio, fin:ms('01:00', '2027-01-01')});
  const pre = avisosDesconexion({}, tz, {desconexion:d}, aviso - 1, aviso);
  assert.deepEqual(momentos(pre), [['antes', aviso]]);
  assert.match(pre[0].title, /12:05 AM/);
  const ahora = avisosDesconexion({}, tz, {desconexion:d}, aviso, inicio);
  assert.deepEqual(momentos(ahora), [['inicio', inicio]]);
  assert.match(ahora[0].body, /hasta la 1:00 AM/);
  assert.equal(estadoDesconexion(tz, d, f.fin).inicio, ms('00:05', '2027-01-08'));
});

test('el cambio de horario, desactivar el anticipo y las vacaciones nunca producen avisos retroactivos', () => {
  const desde = ms('21:00'), hasta = ms('22:00'), aviso = ms('21:45');
  const programar = (d, st = {}) => avisos(st, tz, {...prefs, desconexion:d}, desde, hasta, desde);
  assert.deepEqual(momentos(programar(plan)), [['antes', aviso], ['inicio', hasta]]);
  assert.deepEqual(momentos(programar({...plan, antes:0})), [['inicio', hasta]]);
  assert.deepEqual(momentos(programar({...plan, desde:aviso})), [['inicio', hasta]]);
  assert.deepEqual(programar({...plan, desde:hasta}), []);
  assert.deepEqual(programar(null), []);
  const vacaciones = {enfoque:{vacaciones:{act:{t:desde, desde:'2026-12-14'}}}};
  assert.deepEqual(programar(plan, vacaciones), []);
  const vuelta = {enfoque:{vacaciones:{hist:[{t:desde, f:aviso + 60000}]}}};
  assert.deepEqual(momentos(programar(plan, vuelta)), [['inicio', hasta]]);
});

test('los recordatorios personales coexisten con la desconexión y los datos inválidos no alteran la suscripción', () => {
  const personales = [{id:'unico', fecha:'2026-12-14', hora:'21:50', dias:[], texto:'Preparar la mochila', desde:1}];
  const crear = d => avisosPersonales({}, tz, {desconexion:d, personales}, ms('21:30'), ms('22:00'), ms('21:30'));
  assert.deepEqual(crear(plan).map(n => n.tag), ['op-desconexion', 'personal-unico', 'op-desconexion']);
  const todos = h => Array(7).fill(h);
  for (const d of [null, {}, {...plan, antes:61}, {...plan, antes:'15'}, {...plan, dias:[]},
    {...plan, dias:todos(null)}, {...plan, dias:todos({inicio:'06:00', fin:'06:00'})},
    {...plan, dias:todos({inicio:'24:00', fin:'06:00'})}, {...plan, dias:todos({inicio:'22:00', fin:'06:70'})}]) {
    assert.equal(estadoDesconexion(tz, d, ms('21:30')), null);
    assert.deepEqual(crear(d).map(n => n.tag), ['personal-unico']);
  }
  assert.deepEqual(crear({...plan, desde:NaN}).map(n => n.tag), ['personal-unico']);
  assert.deepEqual(crear({...plan, desde:0}).map(n => n.tag), ['personal-unico']);
  assert.equal(estadoDesconexion('Zona/no-valida', plan, ms('21:30')), null);
});

test('los cambios de horario usan minutos reales, evitan repeticiones y no anulan la semana siguiente', () => {
  const zona = 'America/New_York';
  const domingo = (inicio, fin) => ({...plan, dias:[null,null,null,null,null,null,{inicio,fin}]});
  const desde = Date.parse('2027-03-14T05:00Z'), hasta = Date.parse('2027-03-14T10:00Z');
  const primavera = domingo('03:00', '04:00');
  const f = estadoDesconexion(zona, primavera, desde);
  assert.deepEqual(f, {
    inicio: Date.parse('2027-03-14T07:00Z'), fin: Date.parse('2027-03-14T08:00Z'),
    aviso: Date.parse('2027-03-14T06:45Z')
  });
  assert.deepEqual(momentos(avisosDesconexion({}, zona, {desconexion:primavera}, desde, hasta, desde)),
    [['antes', f.aviso], ['inicio', f.inicio]]);
  const omitida = domingo('02:30','03:00');
  assert.equal(estadoDesconexion(zona, omitida, desde).inicio, Date.parse('2027-03-21T06:30Z'));
  const anterior = Date.parse('2027-11-07T04:00Z'), posterior = Date.parse('2027-11-07T08:00Z');
  const otono = {desconexion:domingo('01:15', '02:30')};
  const lote = avisosDesconexion({}, zona, otono, anterior, posterior, anterior);
  assert.deepEqual(momentos(lote), [['antes', Date.parse('2027-11-07T05:00Z')], ['inicio', Date.parse('2027-11-07T05:15Z')]]);
  assert.equal(lote[1].fin, Date.parse('2027-11-07T07:30Z'));
});

test('el salto del reloj no permite que el anticipo interrumpa una desconexión activa', () => {
  const d = {...plan, dias:[null,null,null,null,null,
    {inicio:'22:00', fin:'01:50'}, {inicio:'03:00', fin:'04:00'}]};
  const desde = Date.parse('2027-03-14T06:44Z'), hasta = Date.parse('2027-03-14T07:00Z');
  const lote = avisosDesconexion({}, 'America/New_York', {desconexion:d}, desde, hasta, desde);
  assert.deepEqual(momentos(lote), [['inicio', hasta]]);
});
