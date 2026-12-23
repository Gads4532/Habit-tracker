import test from 'node:test';
import assert from 'node:assert/strict';
import { avisos } from '../plan-avisos.mjs';

test('solo estudio mantiene los avisos de la ruta y omite el aviso nocturno del 80 %', () => {
  const fecha = '2026-10-28';
  const hora = h => Date.parse(fecha + 'T' + h + ':00-04:00');
  const enfoque = {
    agendaRegla: { desde: '2026-10-27', ev: { [fecha]: { r: 'ok' } } },
    agendaHoy: { fecha, items: [{ tipo: 'libre', t: 'Lectura', id: '1' }] },
    estudio: { materias: [{ id: 'a', nombre: 'Álgebra' }], rutas: [{
      id: 'r', materia: 'a', fecha: '2026-11-10',
      plan: [{ id: 'x', d: fecha, h: '09:00', min: 40 }],
    }] },
  };
  const prefs = { max: 8, manana: false, mediodia: false, semana: false, noche: false };
  const tags = () => avisos({ habits: [], enfoque }, 'America/Caracas', prefs, hora('08:00'), hora('22:00')).map(a => a.tag);
  assert.ok(tags().includes('racha'));
  enfoque.soloEstudio = { desde: fecha, mod: hora('08:00') };
  assert.ok(!tags().includes('racha'));
  assert.ok(tags().includes('est-x'));
  enfoque.soloEstudio = { desde: '', mod: hora('08:01') };
  assert.ok(tags().includes('racha'));
});
