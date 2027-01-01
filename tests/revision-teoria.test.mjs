import test from 'node:test';
import assert from 'node:assert/strict';
import {lecturasDeEjercicio} from '../revision-estudio.mjs';

test('La teoría de una guía respeta el tema aunque cambie el orden de archivos',()=>{
  const guia={tipo:'Guía',nombre:'Mediana y moda',tema:'Tendencia central',start:1,end:3};
  const media={tipo:'Teoría',nombre:'Media aritmética',start:4,end:7};
  const mediana={tipo:'Teoría',nombre:'Mediana',start:8,end:12};
  const moda={tipo:'Teoría',nombre:'Moda',start:13,end:16};
  const libro={archivos:[guia,moda,media,mediana]};
  assert.deepEqual(lecturasDeEjercicio(libro,{seccion:'D12',n:1,p:2}),[mediana,moda,media]);
});

test('Poisson abre la presentación antes de la tabla de consulta',()=>{
  const tabla={tipo:'Tabla',nombre:'Tabla B5 · Distribución de Poisson',start:1,end:2};
  const clase={tipo:'Presentación',nombre:'Distribución de Poisson',start:3,end:9};
  const guia={tipo:'Guía',nombre:'Probabilidad de Poisson',start:10,end:10};
  assert.deepEqual(lecturasDeEjercicio({archivos:[tabla,clase,guia]},{seccion:'D22',n:1,p:10}),[clase,tabla]);
});

test('Un repaso ofrece solo los temas del capítulo, hasta la página compartida con los ejercicios',()=>{
  const tema=(id,start)=>({id,name:'Tema',start,end:start+8,ex:[{n:1,p:start+4}]});
  const libro={secciones:[tema('5.1',10),tema('5.2',20),tema('5.R',30),tema('6.1',40)]};
  const lecturas=lecturasDeEjercicio(libro,{seccion:'5.R',n:1,p:34});
  assert.deepEqual(lecturas.map(t=>[t.start,t.end]),[[10,14],[20,24]]);
  assert.deepEqual(lecturasDeEjercicio(libro,{seccion:'5.2',n:1,p:24}),[lecturas[1]]);
});
