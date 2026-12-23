import assert from 'node:assert/strict';
import test from 'node:test';
import { readFileSync } from 'node:fs';
import { runInNewContext } from 'node:vm';

const html = readFileSync(new URL('../index.html', import.meta.url), 'utf8');
const recorte = (a,b) => html.slice(html.indexOf(a),html.indexOf(b,html.indexOf(a)));
const { segPregunta, segUnir } = runInNewContext(
  recorte('function segPregunta(', '// La hoja puede seguir abierta') +
  recorte('function segUnir(', 'function normEnfoque(') + '({segPregunta,segUnir})'
);

test('combina dos teléfonos sin perder respuestas ni reactivar una actividad excluida', () => {
  const x={t:'Leer',tipo:'libre',clave:'libre:a',dia:'2026-10-12',en:12,estado:'curso',mod:12};
  const a={seleccion:{a:{on:true,mod:2}},registros:{m:{...x,nota:'original'}},huellas:{p:{...x,estado:'sin'}}};
  const b={seleccion:{a:{on:false,mod:3}},registros:{m:{...x,mod:15,nota:'corrección'},n:{...x,mod:16}},
    huellas:{p:{...x,mod:17,estado:'hecho'},otra:{...x,estado:'evite'}}};
  for (const s of [segUnir(a,b),segUnir(b,a),segUnir(segUnir(a,b),a)]) {
    assert.equal(s.seleccion.a.on,false);
    assert.deepEqual(Object.keys(s.registros).sort(),['m','n']);
    assert.equal(s.registros.m.nota,'corrección');
    assert.equal(s.registros.m.en,12);
    assert.equal(s.huellas.p.estado,'hecho');
    assert.equal(s.huellas.otra,undefined);
  }
});

test('personaliza preguntas por actividad y distingue la oración del descanso', () => {
  const ejemplos=[
    ['habito','Oración antes de dormir',/oración/i],
    ['habito','Vestirme',/vestir/],
    ['habito','Meditación',/respiración/],
    ['habito','Planificar mañana',/mañana/],
    ['libre','Leer',/leer/],
    ['tarea','Enviar factura',/factura/],
    ['estudio','Práctica',/2 ejercicios pendientes/],
    ['bt','Diseño',/diseño/i],
    ['sueno','Dormir',/descansar/],
    ['evento','Clase',/clase/i],
    ['libre','Journaling',/escribir/],
    ['examen','Historia',/historia/i],
    ['ini','Ensayo',/ensayo/i],
  ];
  for (const [tipo,t,esperado] of ejemplos) {
    for (const fase of ['antes','durante','despues','parcial','hecho','evite','mover']) {
      const texto=segPregunta({tipo,t,min:40},fase,{cantidad:5,restantes:2});
      assert.match(texto,/^¿.+\?$/);
      assert.doesNotMatch(texto,/undefined|NaN|\[object/);
      if (fase==='durante') assert.match(texto,esperado);
    }
  }
});
