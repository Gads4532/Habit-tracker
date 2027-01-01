import assert from 'node:assert/strict';
import test from 'node:test';
import {readFileSync} from 'node:fs';
import {runInNewContext} from 'node:vm';

const html=readFileSync(new URL('../index.html',import.meta.url),'utf8');
const fn=nombre=>{
  const i=html.indexOf('function '+nombre+'(');
  assert.notEqual(i,-1,nombre);
  return html.slice(i,html.indexOf('\n}',i)+2);
};
const dia='2027-01-02', ms=(h,d=dia)=>new Date(d+'T'+h+':00').getTime();
const bloque=(id,h='10:00',d=dia)=>({id,h,d,min:60});
const regla=(registros={})=>({activa:true,desde:'2027-01-01',mod:1,registros});
function entorno(...plan) {
  const ruta={id:'r',plan,fecha:'2027-01-11',hechos:{}};
  const ES={estudio:{rutas:[ruta]},agendaHoy:{fecha:dia,items:[]},reglasEstudio:regla()};
  const reloj={en:ms('09:55'),guardados:0};
  const app={
    ES,window:{},Date:class extends Date {static now(){return reloj.en;}},
    today:()=>dia, estRutas:()=>ES.estudio.rutas, estRutaDeBloque:()=>ruta,
    estBloque:id=>ruta.plan.find(b=>b.id===id), estEnriquecer:(r,b)=>({...b,ruta:r.id}),
    estH:h=>h||'', estF:d=>d, estSesCron:(a,b)=>a.d.localeCompare(b.d),
    estRepartido:(_,b)=>!!b.repartido,agEnPausa:it=>it.ref==='pausa',
    agQuitado:(plan,k)=>plan.quit?.[k]>0,
    filaDuracionDia:(_,id,d)=>ES.agendaHoy.fecha===d?ES.agendaHoy.items.find(it=>it.ref===id):ES.agendaHist?.[d]?.find(it=>it.ref===id),
    guardar:()=>{if (reloj.fallo) throw Error('sin espacio'); reloj.guardados++;},
    guardarAlPintar:f=>f(),estVencido:()=>false,estOrdenarPlan:()=>{},estSesRenum:()=>{},
    estAvisar:()=>{},segMovimiento:()=>{},estEjC:null,estSesC:null,spRuta:()=>false
  };
  runInNewContext(['hbFechaValida','reFusion','estAcumulado','estSesFueraSet','reActiva',
    'reRegistro','reElegible','reAplica','reHorario','rePendientes','reLimite','reAnotar',
    'reAntesDeMover','reTrasMover','reIniciar','reRevisar','reCerrar','estMover','estGuardarTurno']
    .map(fn).join('\n'),app);
  return {...app,ruta,reloj};
}

test('solo exige bloques de la cuenta activa, con los acumulados vigentes y sin los excluidos',()=>{
  const a=entorno(bloque('hoy'),bloque('ayer','','2027-01-01'),bloque('viejo','11:00','2026-12-30'),
    bloque('futuro','','2027-01-03'),bloque('hecho'),bloque('pausa'),bloque('oculto'),bloque('movido'),
    bloque('fuera'),bloque('quitado'),{...bloque('repartido','','2027-01-01'),repartido:true});
  a.ruta.hechos.hecho={en:10};
  a.ruta.sesFuera={[dia]:['fuera']};
  a.ES.agendaHoy.ocultos=['oculto'];
  a.ES.agendaHoy.quit={'estudio:quitado':1};
  a.ES.agendaHoy.items=[{ref:'movido',mov:1}];
  assert.deepEqual(Array.from(a.rePendientes(),x=>x.id),['viejo','ayer','hoy']);
  assert.equal(a.reLimite(a.estBloque('viejo')),0,'Sin penalizaciones anteriores a la activación');
  assert.equal(a.reRevisar(),false);
  assert.equal(a.reRegistro('viejo'),null);
  a.ruta.fecha='2027-01-01';
  assert.deepEqual(Array.from(a.rePendientes(),x=>x.id),['viejo','ayer','hoy'],'El examen no cancela los acumulados.');
  a.ruta.terminada=true;
  assert.equal(a.rePendientes().length,0);
  a.ruta.terminada=false;
  a.ruta.fecha='2027-01-11';
  delete a.ES.reglasEstudio;
  assert.equal(a.reIniciar('hoy'),false);
  assert.equal(a.reRevisar(),false);
  assert.equal(a.reloj.guardados,0);
});

test('inicio real único, plazo de la excepción de Agenda, cierre e historial al deshacer',()=>{
  const a=entorno(bloque('x'));
  a.ES.agendaHoy.items=[{ref:'x',h:'10:15',min:40,horaHoy:1,minMan:1}];
  assert.ok(a.reIniciar('x','Lock In'));
  a.reloj.en=ms('11:54');
  assert.ok(a.reIniciar('x'));
  assert.equal(a.reRegistro('x').modo,'Lock In');
  assert.equal(a.reRegistro('x').inicio,ms('09:55'));
  assert.equal(a.reRegistro('x').limite,ms('11:55'));
  assert.equal(a.reRevisar(),false);
  assert.equal(a.reloj.guardados,1);
  a.reloj.en=ms('11:55');
  assert.ok(a.reRevisar());
  assert.equal(a.reRevisar(),false);
  assert.equal(a.reloj.guardados,2);
  a.ruta.hechos.x={en:ms('11:00')};
  a.reCerrar('x',true,ms('12:01'));
  assert.equal(a.reRegistro('x').fin,ms('12:01'));
  assert.equal(a.reAplica('x'),false);
  const cierre=a.reRegistro('x');
  delete a.ruta.hechos.x;
  a.reCerrar('x',false,ms('12:02'));
  assert.equal(a.reAplica('x'),true);
  for (const par of [[cierre,a.reRegistro('x')],[a.reRegistro('x'),cierre]]) {
    const r=a.reFusion(...par.map(x=>regla({x}))).registros.x;
    assert.equal(r.fin,0);
    assert.equal(r.tardio,ms('11:55'));
    assert.equal(r.inicio,ms('09:55'));
  }
  assert.equal(a.reloj.guardados,2);
});

test('reabrir reconstruye el vencimiento sin crear inicios ni imputar tiempo o XP',()=>{
  const a=entorno(bloque('sin',''),bloque('cerrada'),bloque('pasada','13:30','2027-01-01'));
  a.ES.agendaHist={'2027-01-01':[{ref:'pasada',h:'23:00',min:45}]};
  a.reloj.en=ms('22:00');
  assert.ok(a.reRevisar());
  assert.equal(a.reRegistro('pasada').tardio,ms('00:45'));
  assert.equal(a.reRegistro('cerrada').tardio,ms('12:00'));
  assert.equal(a.reRegistro('cerrada').inicio,undefined);
  assert.equal(a.reRegistro('sin'),null);
  a.reloj.fallo=true;
  assert.equal(a.reIniciar('sin'),false);
  assert.equal(a.reRegistro('sin'),null);
  assert.deepEqual(a.ruta.hechos,{});
  assert.equal(a.ES.xp,undefined);
});

test('editar antes del umbral recalcula el fin, mover después conserva la tardanza',()=>{
  const a=entorno(bloque('x'),bloque('y'));
  a.reIniciar('x');
  a.estMover('x',dia,'11:00',45);
  assert.equal(a.reRegistro('x').limite,ms('12:45'));
  a.reloj.en=ms('12:40');
  assert.equal(a.reRevisar(),true);
  assert.equal(a.reRegistro('x').tardio,undefined);
  a.reloj.en=ms('12:46');
  a.estMover('x','2027-01-03','09:00',60);
  assert.equal(a.reRegistro('x').tardio,ms('12:45'));
  assert.equal(a.reAplica('x'),false);
  a.estGuardarTurno(a.ruta,a.estBloque('y'),'2027-01-03','14:00',30);
  assert.equal(a.reRegistro('y').tardio,ms('12:00'));
});

test('importa curso y anotadoEn una sola vez, incluidos cierres sin inicio verificable',()=>{
  const a=entorno(bloque('x'),bloque('y'),bloque('z'));
  const curso={dia,tipo:'estudio',clave:'estudio:x',estado:'curso',en:ms('10:07')};
  a.ES.seguimiento={registros:{
    primero:curso, segundo:{...curso,en:ms('10:50')}, anulado:{...curso,en:ms('10:00'),anulado:true},
    previo:{...curso,en:ms('09:00','2026-12-30')}, futuro:{...curso,clave:'estudio:y',en:ms('13:05')},
    ajeno:{...curso,clave:'estudio:y',estado:'resultado'}
  }};
  a.reloj.en=ms('12:30');
  a.ruta.hechos.y={anotadoEn:ms('12:03'),en:ms('11:00')};
  assert.ok(a.reRevisar());
  assert.equal(a.reRegistro('x').modo,'Estudio');
  assert.equal(a.reRegistro('x').inicio,ms('10:07'));
  assert.equal(a.reRegistro('x').fin,undefined);
  assert.equal(a.reRegistro('y').inicio,undefined);
  assert.equal(a.reRegistro('y').fin,ms('12:03'));
  assert.equal(a.reRegistro('y').tardio,ms('12:00'));
  // El otro teléfono había cerrado z a tiempo aunque esta copia no lo sabía.
  const sinConexion=a.reRegistro('z');
  assert.equal(sinConexion.tardio,ms('12:00'));
  a.ruta.hechos.z={anotadoEn:ms('11:45')};
  a.ruta.hechos.x={anotadoEn:ms('12:24')};
  assert.ok(a.reRevisar());
  assert.equal(a.reRegistro('x').fin,ms('12:24'));
  assert.equal(a.reRegistro('z').tardio,undefined);
  const fusion=a.reFusion(regla({z:sinConexion}),regla({z:a.reRegistro('z')}));
  assert.equal(fusion.registros.z.tardio,undefined);
  assert.equal(a.reRevisar(),false);
  assert.equal(a.reloj.guardados,2);
  assert.equal(a.rePendientes().length,0);
});
