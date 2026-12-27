import {test} from 'node:test';
import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {mkdtempSync, rmSync, symlinkSync, writeFileSync} from 'node:fs';

const servidor=fileURLToPath(new URL('../herramientas/patrones-mcp.mjs',import.meta.url));
const carpeta=mkdtempSync(join(tmpdir(),'patrones-'));
process.on('exit',()=>rmSync(carpeta,{recursive:true,force:true}));
const ruta=join(carpeta,'resumen.json');
const base={formato:'patrones-resumen-v1',fecha:'2026-09-10',estadisticas:{previstos:5,hechos:3}};
const peticion=(id,method,params)=>({jsonrpc:'2.0',id,method,params});
const inicio=[peticion(1,'initialize',{protocolVersion:'2025-03-26',capabilities:{},clientInfo:{name:'prueba',version:'1'}}),
  peticion(undefined,'notifications/initialized'),peticion(2,'tools/list')];
const leer=(id,name,args={})=>peticion(id,'tools/call',{name,arguments:args});
function ejecutar(lineas,archivo=ruta) {
  const input=lineas.map(x=>typeof x==='string'?x:JSON.stringify(x)).join('\r\n')+'\n';
  const s=spawnSync(process.execPath,[servidor,archivo],{input,encoding:'utf8',timeout:5000});
  assert.ifError(s.error);return s;
}
function respuestas(datos,lineas) {
  writeFileSync(ruta,JSON.stringify(datos));
  const s=ejecutar(lineas);
  assert.equal(s.status,0); assert.equal(s.stderr,'');
  return s.stdout.trim().split('\n').map(l=>JSON.parse(l));
}
test('negocia MCP, publica únicamente los apartados elegidos y devuelve cada uno por separado',()=>{
  const datos={...base,habitos:[{nombre:'🏃 Café',hecho:true}],metas:[{nombre:'Leer',porcentaje:80}]};
  const r=respuestas(datos,[...inicio,leer(3,'resumen_habitos'),leer(4,'resumen_metas'),leer(5,'resumen_estadisticas'),peticion(6,'ping')]);
  assert.deepEqual(r.map(x=>x.id),[1,2,3,4,5,6]);
  assert.equal(r[0].result.protocolVersion,'2025-03-26');
  const lista=r[1].result.tools;
  assert.equal(lista.length,3);
  assert.ok(lista.every(x=>x.annotations.readOnlyHint && !x.annotations.openWorldHint && !x.inputSchema.additionalProperties));
  ['habitos','metas','estadisticas'].forEach((k,i)=>assert.deepEqual(JSON.parse(r[i+2].result.content[0].text),{fecha:datos.fecha,[k]:datos[k]}));
  assert.deepEqual(r[5].result,{});
});
test('rechaza rutas MCP, escritura, apartados sin autorización y peticiones sin inicializar',()=>{
  const r=respuestas(base,[leer(0,'resumen_estadisticas'),...inicio,
    leer(3,'resumen_habitos'),leer(4,'resumen_estadisticas',{archivo:ruta}),leer(5,'escribir'),peticion(6,'resources/read',{uri:'file://'+ruta})]);
  assert.equal(r[0].error.code,-32002);
  assert.deepEqual(r[2].result.tools.map(t=>t.name),['resumen_estadisticas']);
  assert.ok(r.slice(3).every(x=>x.error && !x.result));
  assert.ok(!JSON.stringify(r).includes(ruta));
});
test('rechaza copias completas, propiedades ajenas, nombres inválidos, fechas y mediciones individuales',()=>{
  for (const o of [{...base,diario:'PRIVADO'},{...base,metas:[{nombre:'A',porcentaje:101}]},
    {...base,metas:[{nombre:'A',porcentaje:10,peso:60}]},{...base,habitos:[{nombre:'x\nPRIVADO',hecho:true}]},
    {...base,estadisticas:{previstos:0,hechos:1}}, {...base,fecha:'2026-02-29'},
    {formato:base.formato,fecha:base.fecha},{habits:[],log:{},secret:'PRIVADO'},null,'x'.repeat(65536)]) {
    writeFileSync(ruta,JSON.stringify(o));
    const s=ejecutar(inicio);
    assert.equal(s.status,1);assert.equal(s.stdout,'');
    assert.ok(!s.stderr.includes('PRIVADO')&&!s.stderr.includes(ruta));
  }
});
test('no abre enlaces simbólicos, direcciones web ni rutas relativas',()=>{
  writeFileSync(ruta,JSON.stringify(base));
  const rutas=['resumen.json','https://app.test/resumen.json'];
  if (process.platform!=='win32') {
    const enlace=join(carpeta,'enlace.json');symlinkSync(ruta,enlace);rutas.push(enlace);
  }
  for(const archivo of rutas)assert.equal(ejecutar(inicio,archivo).status,1);
});
test('una línea JSON dañada o demasiado larga no interrumpe las demás',()=>{
  const r=respuestas(base,['{','x'.repeat(70000),...inicio]);
  assert.deepEqual(r.slice(0,2).map(x=>x.error.code),[-32700,-32600]);
  assert.equal(r.at(-1).result.tools.length,1);
});
