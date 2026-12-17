import test from 'node:test';
import assert from 'node:assert/strict';
import { identificar } from '../libro.mjs';

test('El ejemplo de Soluciones separa situación, emoción, pensamiento y reacción', () => {
  assert.deepEqual(identificar('Cuando vi mi nota, sentí miedo. Pensé que no podría mejorar y cerré el libro.'), {
    motivo:'Cuando vi mi nota', sentimiento:'miedo', pensamiento:'no podría mejorar', conducta:'cerré el libro'
  });
});

test('El motivo puede estar antes o después de la emoción, sin comas', () => {
  assert.deepEqual(identificar('Me siento triste porque discutí con mi amigo y tengo un nudo en la garganta.'), {
    sentimiento:'triste', motivo:'discutí con mi amigo', cuerpo:'tengo un nudo en la garganta'
  });
  assert.deepEqual(identificar('Cuando vi la nota me sentí triste y me fui'), {
    motivo:'Cuando vi la nota', sentimiento:'triste', conducta:'me fui'
  });
  assert.deepEqual(identificar('Me sentí feliz cuando terminé mi trabajo.'), {
    sentimiento:'feliz', motivo:'cuando terminé mi trabajo'
  });
});

test('Los campos etiquetados tienen prioridad y no se inventan resultados', () => {
  assert.deepEqual(identificar('Emoción:rabia. Reacción:grité. Señal corporal: calor. Pensamiento: que no sirve.'), {
    sentimiento:'rabia', conducta:'grité', cuerpo:'calor', pensamiento:'no sirve'
  });
  assert.deepEqual(identificar('Escribí todo en una hoja.'), {});
  assert.deepEqual(identificar(''), {});
});
