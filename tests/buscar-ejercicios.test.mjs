import {test} from 'node:test';
import assert from 'node:assert/strict';
import {catalogo,adjuntarTextos,filtrar} from '../buscar-ejercicios.mjs';

const filas=catalogo({id:'c',nombre:'Cálculo II'},{
  grupos:[{nombre:'Integración',ids:['5.1']},{nombre:'Otros',ids:['5.1'],extra:true}],
  secciones:[{id:'5.1',name:'Integral indefinida',ex:[
    {n:3,p:20},{n:30,p:21},{n:12,p:22,extra:true}
  ]}]
}).concat(catalogo({id:'e',nombre:'Estadística básica'},{
  grupos:[{nombre:'Probabilidad',ids:['L5.1','D1']}],
  secciones:[{id:'L5.1',name:'Variables aleatorias',ex:[{n:1,label:'EA 5-1',p:55},{n:2,label:'5-1',p:57}]},
    {id:'D1',name:'Teorema de Bayes',ex:[{n:3,p:101}]}],
  archivos:[{start:45,end:80,tipo:'Libro'},{start:100,end:102,tipo:'Guía'}]
}));
const ids=(q,c,t,estado)=>filtrar(filas,q,c,t,estado,(curso,k)=>k==='D1-3'?2:k==='5.1-3'?1:0).map(h=>h.x.clave);

test('un número exacto no incluye otros que contengan el mismo dígito',()=>{
  assert.deepEqual(ids('calculo 2 sección 5.1 ejercicio 3'),['5.1-3']);
  assert.deepEqual(ids('5.1-12'),['5.1-12']);
  assert.deepEqual(ids('estadistica bayes 3'),['D1-3']);
  assert.deepEqual(ids('pág. 2'),['D1-3']);
  assert.deepEqual(ids('3'),['5.1-3','D1-3']);
  assert.equal(ids('5-1')[0],'L5.1-2');
  assert.deepEqual(ids('EA 5-1'),['L5.1-1']);
  assert.deepEqual(ids('L5.1-1'),['L5.1-1']);
});

test('la materia, el tema y el progreso se combinan con la búsqueda',()=>{
  assert.deepEqual(ids('','','','repetidos'),['D1-3']);
  assert.deepEqual(ids('','c','c:5.1','pendientes'),['5.1-30','5.1-12']);
  assert.deepEqual(ids('3','e','','hechos'),['D1-3']);
  assert.deepEqual(ids('bayes','c'),[]);
  assert.equal(filas.filter(x=>x.extra).length,1);
});

test('si faltan enunciados, se conserva la búsqueda en el índice',()=>{
  assert.deepEqual(ids('integral 30'),['5.1-30']);
  assert.deepEqual(ids('produccion'),[]);
  adjuntarTextos(filas,{'5.1-30':'El índice de producción mensual'});
  assert.deepEqual(ids('produccion mensual'),['5.1-30']);
  assert.deepEqual(ids('integral 30'),['5.1-30']);
});
