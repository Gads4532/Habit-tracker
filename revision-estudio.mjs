// Visor de cursos privados. El contenido original no se incorpora al paquete de la app.
const estilo = `
:host{font:16px/1.45 system-ui,sans-serif;color-scheme:light dark;--f:#f6f7f9;--c:#fff;--l:#e0e5e9;--t:#192a30;--m:#52646c;--a:#00675e;--suave:#d8f1ea;--az:#38537a}
@media(prefers-color-scheme:dark){:host{--f:#101415;--c:#1b2122;--l:#303a3d;--t:#f3f6f7;--m:#aebdc0;--a:#89e1ce;--suave:#143b36;--az:#b2ccfb}}
*{box-sizing:border-box}
dialog{background:var(--f);color:var(--t);border:0;width:min(850px,100%);height:96dvh;max-height:100dvh;max-width:100%;margin:auto;border-radius:20px;padding:0;box-shadow:0 12px 60px #0004}
dialog::backdrop{background:#07141ac0}
dialog[open]{display:flex;flex-direction:column;overflow:hidden}
header,footer,.linea,nav,.barra{display:flex;align-items:center;gap:8px;flex-shrink:0}
header{padding:10px 15px;justify-content:space-between;border-bottom:1px solid var(--l);background:var(--c)}
header b,.seccion b{display:block;line-height:1.26}
small,.meta{display:block;color:var(--m);font-size:.84rem;line-height:1.42}
h1,h2,p{margin:0}h1{font-size:1.44rem;line-height:1.21;letter-spacing:-.03em}h2{font-size:1.02rem;line-height:1.35}
button,select,input,a{font:inherit;color:inherit;min-height:44px;min-width:0;background:var(--c);padding:8px 13px;border:1px solid var(--l);border-radius:12px;cursor:pointer;text-decoration:none}
button,a{font-size:.92rem;font-weight:600;touch-action:manipulation}
button:hover,a:hover{border-color:var(--a)}
:focus-visible{outline:3px solid var(--a);outline-offset:1px}
button:disabled{opacity:.42;cursor:default}
.primary{background:#006b5f;color:white;border:1px solid #006b5f}
.primary:hover{background:#005a50}
.icono{border:0;padding:0;font-size:1.35rem;min-width:44px}
main{overflow:auto;overscroll-behavior:contain;flex:1;padding:18px 20px 30px}
.hero{padding:21px;border-radius:20px;background:#103e3d;color:#fff;display:grid;gap:15px}
.hero small{color:#c6e0df}
.hero .primary{background:#c0f1df;color:#103e3d;text-align:left;display:flex;align-items:center;justify-content:space-between;gap:6px;min-height:49px}
.hero .medida{font-size:1.85rem;letter-spacing:-.04em;font-weight:740;line-height:1.15}
.sesion h1,.sesion button,.sesion .hero{min-width:0;overflow-wrap:anywhere}
.sesion .tema{margin-block:14px}
.sesion .seccion:first-child{border-top:0}
.sesion .seccion{grid-template-columns:minmax(0,1fr) auto}
.sesion .seccion .cuenta{font-size:.8rem}
.sesion .pendiente{font-size:.8rem;color:var(--m)}
footer .regreso{width:100%;display:flex;justify-content:space-between;align-items:center;color:var(--a)}
.izq{margin-right:auto}.hero .linea{justify-content:space-between;flex-wrap:wrap}
progress{display:block;border:0;height:7px;appearance:none;width:100%;border-radius:12px;overflow:hidden;background:var(--l)}
progress::-webkit-progress-bar{background:var(--l)}progress::-webkit-progress-value{background:var(--a);border-radius:12px}
.hero progress{height:9px;--l:#37615f;--a:#8ef0c8}
nav{display:grid;grid-template-columns:1fr 1fr;margin:12px 0 21px}
nav button{line-height:1.25;min-height:50px}
.tema{background:var(--c);border:1px solid var(--l);border-radius:16px;margin-block:10px;overflow:hidden}
summary{display:flex;align-items:center;gap:10px;padding:15px;cursor:pointer;line-height:1.3}
summary::-webkit-details-marker{display:none}
summary:after{content:'⌄';color:var(--m);font-size:1.2rem;align-self:center}
details[open] summary:after{transform:rotate(180deg)}
.numero{background:var(--suave);color:var(--a);border-radius:13px;font-weight:740;display:grid;place-items:center;min-width:38px;height:40px}
.cuenta{color:var(--a);font-size:.85rem;font-weight:700;white-space:nowrap}
.seccion{border:0;border-top:1px solid var(--l);border-radius:0;text-align:left;width:100%;padding:14px 15px;display:grid;grid-template-columns:1fr auto;align-items:center;gap:7px 10px;font-weight:500}
.seccion:hover{background:var(--f)}.seccion progress{height:4px;grid-column:1/-1}
.seccion small,summary small{margin-top:4px}.seccion small{font-weight:400}
.grupo small{font-weight:450}
.sub{margin:20px 0 8px}
.cab{display:grid;gap:10px;margin-bottom:12px}
.cab .linea{justify-content:space-between;flex-wrap:wrap}
.cab select{width:100%;font-size:.92rem}
.cab .linea button{flex:1;padding-inline:8px}
[aria-pressed=true]{color:var(--a);background:var(--suave);border-color:var(--a)}
.numeros{display:grid;grid-template-columns:repeat(auto-fill,minmax(52px,1fr));gap:7px}
.numeros button{padding:6px 0;min-height:49px;font-variant-numeric:tabular-nums}
.numeros button small{font-size:.7rem;font-weight:400}
.numeros.libro{grid-template-columns:repeat(auto-fill,minmax(84px,1fr))}
.numeros.libro button{padding:7px 4px;overflow-wrap:anywhere;font-size:.86rem}
.busqueda{width:100%;margin-bottom:10px;cursor:text}
.historial{grid-column:1/-1;color:var(--a);background:var(--suave);border-color:transparent}
.auditoria h2{margin:18px 0 7px;font-size:.96rem}
.auditoria .conteo{color:var(--m);font-size:.87rem}
.auditoria article{background:var(--c);border:1px solid var(--l);border-radius:14px;margin-bottom:8px;overflow:hidden}
.auditoria .referencia{display:grid;grid-template-columns:1fr auto;align-items:center;text-align:left;width:100%;border:0;gap:10px;padding:12px;overflow-wrap:anywhere}
.auditoria .referencia small{font-weight:400;margin-top:3px}
.auditoria .referencia span:last-child{font-size:1.3rem;color:var(--a)}
.auditoria .sellos{padding:0 12px 10px;overflow-wrap:anywhere;font-variant-numeric:tabular-nums}
.auditoria .sellos time{font-weight:550;color:var(--t)}
#ri-retirados{margin-top:12px}
#ri-retirados article{padding-top:10px}
#ri-retirados b{display:block;padding:0 12px 5px;font-size:.92rem;overflow-wrap:anywhere}
.ajustes{display:flex;align-items:center;justify-content:space-between;border-top:1px solid var(--l);padding:0 10px;gap:6px;flex-wrap:wrap}
.ajustes small{font-variant-numeric:tabular-nums}
.ajustes button{font-size:.84rem;border:0;padding:4px 5px;color:var(--a)}
.ajustes input{flex:1;min-width:110px;padding:6px;font-size:.88rem}
.ajustes:has(input){padding-block:7px}
.auditoria .mas{width:100%;margin-block:10px}
.correccion{display:flex;align-items:center;justify-content:space-between;gap:7px;width:100%;font-size:.87rem;overflow-wrap:anywhere}
.correccion button{color:var(--a);flex-shrink:0}
#ri-intentos{display:flex;gap:8px;flex-wrap:wrap}
#ri-intentos:empty{display:none}
#ri-intentos button{flex:1;padding:4px 7px;min-height:40px;font-size:.84rem;color:var(--a)}
#ri-intentos button:last-child{background:var(--suave);border-color:transparent}
.archivos .documento[hidden],.archivos h2[hidden]{display:none}
.archivos .documento b{font-size:.78rem;color:var(--a)}
.plan .lectura{margin:4px 5px 3px 0;font-size:.84rem;text-align:left;color:var(--a);background:var(--suave);border-color:transparent}
.archivo-pag{font-size:.85rem;display:flex;align-items:center;gap:4px;color:var(--m)}
.archivo-pag input{width:59px;font-size:1rem;text-align:center;padding:3px}
.barra .linea{gap:5px}
.ficha h2{overflow-wrap:anywhere}
footer{padding:10px 13px;border-top:1px solid var(--l);background:var(--c);justify-content:space-between;flex-wrap:wrap}
footer .primary,footer .marcar{flex:1;min-width:100px}
footer .marcar{font-size:1rem}
footer .completar-seccion{flex:1 1 15rem;overflow-wrap:anywhere}
footer .correccion button{min-height:44px}
footer [role=alert]{width:100%;font-size:.9rem}
@media(max-width:480px){footer:has(.completar-seccion) > button{width:100%}}
.lector{padding:0;display:flex;flex-direction:column;min-height:0;overflow:hidden}
.pestanas:not([hidden]){display:grid;grid-template-columns:1fr 1fr;flex:none;background:var(--c);border-bottom:1px solid var(--l)}
.pestanas button{display:flex;align-items:center;justify-content:center;gap:8px;min-height:46px;padding:7px 4px;color:var(--m);border:0;border-radius:0}
.pestanas button[aria-selected=true]{color:var(--a);box-shadow:inset 0 -3px var(--a);font-weight:730}
@media(hover:hover){.pestanas button:hover{background:var(--f)}}
.lector.teoria .papel{display:flex;flex-direction:column;background:var(--l)}
.lector.teoria .hoja{flex:none;margin:auto}
.pestanas button:focus-visible{outline-offset:-4px}
.ficha{padding:12px 15px 6px;display:grid;grid-template-columns:minmax(0,1fr);gap:5px}
.ficha select{width:100%;text-overflow:ellipsis;font-size:.92rem;font-weight:600}
.barra{padding:6px 12px 10px;justify-content:space-between;flex-wrap:wrap}
.barra button{min-height:39px;padding:6px 10px}
.barra input{width:68px;padding:5px;min-height:39px}
.papel{flex:1;overflow:auto;overscroll-behavior:contain;background:#c6cfce;position:relative;min-height:0}
.hoja{position:relative;margin:0 auto;background:white}.hoja img{width:100%;height:auto;display:block}
.marca{position:absolute;background:#fff0a824;outline:2px solid #008574;pointer-events:none;border-radius:5px}
.documento{display:flex;justify-content:space-between;align-items:center;text-align:left;width:100%;margin:7px auto;gap:12px}
.documento span{min-width:0;overflow-wrap:anywhere}
.archivos h2{margin-top:20px}
.plan{background:var(--c);padding:12px 14px;border:1px solid var(--l);border-radius:14px;margin-bottom:16px}
.plan p{margin:5px 0}
.ficha .linea{justify-content:space-between;flex-wrap:wrap}
.ficha .linea button{min-height:36px;font-size:.84rem;padding:5px 9px}
.marca:before{content:'';position:absolute;top:3px;left:-15px;border:6px solid transparent;border-left:9px solid #008574}
.aviso{padding:12px;text-align:center;margin:15px;border-radius:12px;background:var(--c);color:var(--t)}
.aviso button{margin:10px auto 0;display:block}
.pista{color:var(--m);font-size:.81rem;padding:5px 13px;background:var(--c)}
.visor a{font-size:.8rem;display:inline-flex;align-items:center;padding:6px 9px}
@media(max-width:600px){
 dialog{height:100dvh;width:100%;border-radius:0;padding-top:env(safe-area-inset-top);padding-bottom:env(safe-area-inset-bottom)}
 main{padding:13px}header{padding:7px 9px}footer{padding:9px;gap:6px}footer button{padding:7px 10px}
 .hero{padding:17px;gap:14px}.hero .medida{font-size:1.6rem}
 summary{padding:14px 12px;gap:9px}.barra{gap:5px}.ficha{padding:10px 12px 4px}
 .ficha h2{font-size:.96rem} .ficha small{font-size:.79rem}
}
@media(max-width:370px){main{padding:10px}.numero{min-width:29px;height:35px}summary{font-size:.94rem}.hero{padding:14px}.barra button{font-size:.82rem;padding-inline:8px}.pista{font-size:.77rem}nav button{font-size:.84rem}footer .marcar{min-width:92px}}
@media(min-width:380px){.visor[role=tabpanel] .barra button{min-width:44px;min-height:44px}}
@media(max-height:520px){
 header,footer,.visor .barra,.visor .ficha{padding-block:3px}
 .visor[role=tabpanel] .ficha{max-height:23dvh;overflow:auto;flex:none}
}
@media(max-height:520px) and (min-width:680px){
 .visor[role=tabpanel]{display:grid;grid-template-columns:minmax(0,1fr) auto;grid-template-rows:auto minmax(0,1fr) auto}
 .visor .ficha{align-self:center}.visor .papel,.visor .pista{grid-column:1/-1}
}
`;
const esc = s => String(s ?? '').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const boton = (accion,t,cls='') => `<button type="button" class="${cls}" data-a="${accion}">${t}</button>`;
const clave = x => x.seccion+'-'+x.n;
const normal=s=>s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'');
const fechaLocal=()=>{
  const d=new Date();
  return new Date(d.getTime()-d.getTimezoneOffset()*60000).toISOString().slice(0,10);
};
const b64json = s => JSON.parse(new TextDecoder().decode(Uint8Array.from(atob(s),c=>c.charCodeAt(0))));
const seg = (n,t) => `<progress max="${t || 1}" value="${n}" aria-label="${n} de ${t} hechos"></progress>`;

// Referencias por tema, independientes del orden y la paginación de los archivos.
const teoriaGuias = {
  D1:['media aritmetica'], D2:['desviacion media','varianza','media aritmetica','mediana'],
  D3:['posicion'], D4:['reglas de probabilidad','conceptos basicos de probabilidad'],
  D5:['tablas de contingencia','reglas de probabilidad'], D6:['bayes','diagrama de arbol'],
  D7:['diagrama de arbol','reglas de probabilidad','tablas de contingencia'],
  D8:['distribucion binomial','tabla b9'], D9:['probabilidad normal','tabla z'],
  D10:['probabilidad normal','tabla z'], D11:['regla empirica','probabilidad normal'],
  D12:['mediana','moda','media aritmetica'], D13:['media geometrica'],
  D14:['varianza'], D15:['asimetria'], D16:['chebyshev','regla empirica','varianza'],
  D17:['varianza','media geometrica','asimetria','posicion','desviacion media','chebyshev','media aritmetica','mediana','moda'],
  D18:['reglas de probabilidad','conceptos basicos de probabilidad'],
  D19:['diagrama de arbol','reglas de probabilidad'], D20:['reglas de probabilidad','tablas de contingencia'],
  D21:['probabilidad discretas'], D22:['distribucion de poisson','tabla b5'], T19:['diagrama de arbol']
};
const prioridadTeoria = {'D7-2':1,'D7-3':2,'D16-2':1,'D17-2':1,'D17-3':1};

export function lecturasDeEjercicio(libro,x){
  const archivo=libro.archivos?.find(a=>a.start<=x.p && x.p<=a.end);
  if(archivo && archivo.tipo!=='Libro'){
    const materiales=libro.archivos.filter(a=>['Teoría','Presentación','Tabla'].includes(a.tipo));
    const porNombre=new Map(materiales.map(a=>[normal(a.nombre),a]));
    const claves=teoriaGuias[x.seccion] || [];
    const primera=claves[prioridadTeoria[clave(x)]];
    const buscar=k=>porNombre.get(k) || materiales.find(a=>normal(a.nombre).includes(k));
    const lecturas=[...new Set((primera?[primera,...claves]:claves).map(buscar).filter(Boolean))];
    if(lecturas.length)return lecturas;
    const iguales=porNombre.get(normal(archivo.nombre));
    return iguales?[iguales]:materiales.filter(a=>a.tema && a.tema===archivo.tema);
  }
  // En los libros, el primer ejercicio puede compartir página con el final de la explicación.
  const seccion=libro.secciones.find(t=>t.id===x.seccion);
  if(!seccion)return [];
  const [capitulo,codigo]=seccion.id.split('.');
  const repaso=['P','R','C','B','BD'].includes(codigo);
  const temas=repaso?libro.secciones.filter(t=>t.id.startsWith(capitulo+'.') && /^\d+$/.test(t.id.split('.')[1])):[];
  return (temas.length?temas:[seccion]).map(t=>({
    nombre:t.id+' · '+t.name, start:t.start, end:Math.min(t.end,t.ex[0]?.p??t.end)
  }));
}

export function abrirRevision({nombre,directo,pedir,vigente,marcas,marcar,salir,seleccion,tituloSesion,
  auditoria=false,intentos,anotarIntento,completarSeccion,hoy,ejercicioInicial,indiceInicial,buscar}) {
  if (document.querySelector('revision-privada')) return;
  const host=document.createElement('revision-privada'), raiz=host.attachShadow({mode:'open'});
  document.body.append(host);
  raiz.innerHTML=`<style>${estilo}</style><dialog aria-label="Revisión de contenidos">
    <header></header>
    <div class="pestanas" role="tablist" aria-label="Contenido del ejercicio" hidden>
      <button type="button" id="ri-ejercicio" role="tab" data-pestana="ejercicio" aria-controls="ri-panel">
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 20l1-5L17 3l4 4L9 19l-5 1ZM14 6l4 4M13 20h8"/></svg>Ejercicio
      </button>
      <button type="button" id="ri-teoria" role="tab" data-pestana="teoria" aria-controls="ri-panel">
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" aria-hidden="true"><path d="M12 6C9 4 5 4 2 5v14c3-1 7-1 10 1 3-2 7-2 10-1V5c-3-1-7-1-10 1Zm0 0v14"/></svg>Teoría
      </button>
    </div>
    <main id="ri-panel"></main><footer></footer></dialog>`;
  const $=q=>raiz.querySelector(q), dlg=$('dialog'), main=$('main'), pie=$('footer');
  let libro, grupos=[], lista=[], planCurso=[], paginas=[], conjunto=[], seleccionado=null, filtro='Todos', vista='inicio', modo='', pagina=0, zoom=1, revision=0;
  let abiertos = new Set([0]), posicion=0, lector, buscarMaterial='', posicionMaterial=0, origen='';
  const pestanas=$('.pestanas');
  let lecturas=[], lectura=0, posiciones={}, origenTeoria='';
  let moduloMaterial=-1;
  let sesion=[], enSesion=false, posicionSesion=0;
  let historial=null, ultimaCorreccion=null, abrirBuscador=false;
  const lotes=new Map();
  const recorrido=()=>historial?.orden || (enSesion?sesion:lista);
  const pendienteSesion=()=>sesion.find(x=>!hecho(x));
  const temporal=new Map();
  const hecho=x=>!!marcas()[clave(x)]?.d;
  const contar=l=>l.reduce((s,x)=>s+Number(hecho(x)),0);
  const archivoDe=p=>libro.archivos?.find(a=>a.start<=p&&a.end>=p);
  const numero=p=>p-(archivoDe(p)?.start || 1)+1;
  const guiasHechas=()=>conjunto.filter(t=>libro.guias?.[t.id]&&t.ex.every(hecho)).length;
  const etiqueta=x=>esc(x.label || x.n);
  const foco=()=>{
    const registros=marcas();
    const ultimo=planCurso.reduce((a,x)=>hecho(x) && (!a || registros[clave(x)].mod>=registros[clave(a)].mod)?x:a,null);
    return (ultimo && planCurso.find(x=>x.seccion===ultimo.seccion&&!hecho(x))) || planCurso.find(x=>!hecho(x));
  };
  // La consulta de teoría no cambia las marcas. También se puede repasar una sesión terminada.
  function referenciaTeoria(){
    if(vista==='tema') return tema.ex.find(x=>hecho(x)===(filtro==='Hechos')) || tema.ex[0];
    if(enSesion) return pendienteSesion() || sesion[0];
    return foco() || planCurso[0] || lista[0];
  }
  const ok=()=>dlg.open && vigente();
  const cerrar=()=>dlg.close();
  const scrollPrevio=document.body.style.overflow;
  document.body.style.overflow='hidden';
  dlg.showModal();
  dlg.onclose=()=>{ ++revision; lector?.cerrar(); temporal.clear(); host.remove(); document.body.style.overflow=scrollPrevio; salir(); if(abrirBuscador && vigente()) buscar?.(vista==='tema'?tema?.id:''); };
  dlg.oncancel=e=>{e.preventDefault(); atras()};
  function cabecera(t,sub,volver=true){
    $('header').innerHTML=`${volver?'<button class="icono" data-a="atras" aria-label="Volver">‹</button>':''}
       <div class="izq"><b>${esc(t)}</b><small>${esc(sub)}</small></div>
       ${buscar?'<button class="icono" data-a="buscar" aria-label="Buscar ejercicios"><svg width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6.8"/><path d="m16 16 5 5"/></svg></button>':''}
       <button class="icono" data-a="cerrar"  aria-label="Cerrar">×</button>`;
    pestanas.hidden=true;
    main.removeAttribute('role');main.removeAttribute('aria-labelledby');
    main.className=''; main.scrollTop=0; pie.innerHTML='';pie.hidden=true;
    pie.style.display='none';
  }
  function acciones(html){pie.innerHTML=html;pie.hidden=false;pie.style.display='flex'}
  function fallo(el,t,accion){el.innerHTML=`<div role="alert" class="aviso">${t}${boton(accion,'Reintentar')}</div>`}
  async function iniciar(){
    cabecera('Revisión de contenidos',nombre,false);
    main.innerHTML='<div class="aviso" role="status">Abriendo el material…</div>';
    try{
      libro=indiceInicial || b64json(await pedir('indice'));
      const porId=new Map(libro.secciones.map(s=>[s.id,s]));
      grupos=libro.grupos.map(g=>({...g,temas:g.ids.map(id=>{
        const s=porId.get(id);
        const ex=s.ex.filter(x=>!!(x.extra||s.extra)===!!g.extra).map(x=>({...x,seccion:id,nombre:s.name,extra:!!g.extra}));
        return {...s,ex};
      }).filter(t=>t.ex.length)}));
      conjunto=grupos.flatMap(g=>g.temas);
      lista=conjunto.flatMap(t=>t.ex);
      planCurso=lista.filter(x=>!x.extra);
      paginas=(libro.rangos || [[libro.inicio,libro.fin]]).flatMap(([a,b])=>Array.from({length:b-a+1},(_,i)=>a+i));
      if(!ok())return;
      if(Array.isArray(seleccion) && seleccion.length){
        const porClave=new Map(lista.map(x=>[clave(x),x]));
        sesion=[...new Set(seleccion)].map(k=>porClave.get(k)).filter(Boolean);
        enSesion=!!sesion.length;
      }
      if(ejercicioInicial){
        const ejercicio=lista.find(x=>clave(x)===ejercicioInicial);
        if(ejercicio){abrir(ejercicio);return}
      }
      if(auditoria){auditar();return}
      if(directo==='teoria' && lista.length){abrir(referenciaTeoria(),true);return}
      if(enSesion){
        const prox=pendienteSesion();
        if(directo && prox) abrir(prox); else irSesion();
      }else if(directo && !seleccion?.length && foco()) abrir(foco()); else inicio();
    }catch{if(ok())fallo(main,'No se pudo cargar el índice. Comprueba tu conexión y tu cuenta.','cargar')}
  }
  function irSesion(){
    vista='sesion';enSesion=true;historial=null;++revision;
    cabecera('Ejercicios de la sesión',nombre,false);
    main.className='sesion';
    const n=contar(sesion), total=sesion.length, prox=pendienteSesion();
    main.innerHTML=`<div class="hero">
      ${tituloSesion?`<h1>${esc(tituloSesion)}</h1>`:''}
      <div class="linea"><b>${n} de ${total} hechos</b>${prox?'':'<span>✓ Lista completa</span>'}</div>
      ${seg(n,total)}
      ${prox?boton('seguir',`<span>Continuar · ${esc(prox.seccion)} · Ej. ${etiqueta(prox)}</span><span>→</span>`,'primary'):''}
      ${lecturasDeEjercicio(libro,prox || sesion[0]).length?boton('teoria','Ver teoría'):''}
      </div>
      <div class="tema">${sesion.map((x,i)=>`<button class="seccion" data-sesion="${i}">
        <span><b>${esc(x.seccion)} · Ejercicio ${etiqueta(x)}</b><small>${esc(x.nombre)} · p. ${numero(x.p)}</small></span>
        ${hecho(x)?'<span class="cuenta">✓ Hecho</span>':'<span class="pendiente">Pendiente</span>'}
      </button>`).join('')}</div>
      <p class="meta">Registra el tiempo real de estudio al terminar la sesión.</p>`;
    acciones(boton('inicio','Todos los temas')+boton('auditoria','Revisar hechos','historial'));
    main.scrollTop=posicionSesion;
  }
  function inicio(){
    vista='inicio';enSesion=false;historial=null;++revision;
    cabecera('Revisión de contenidos',nombre,false);
    const total=planCurso.length,n=contar(planCurso), prox=foco();
    const fila=(g,i)=>{
      const todos=g.temas.flatMap(t=>t.ex), hechos=contar(todos);
      const archivos=g.material?.length || 0;
      return `<details class="tema" data-g="${i}" ${abiertos.has(i)?'open':''}>
        <summary><span class="numero">${esc(g.icono)}</span><span class="izq grupo"><b>${esc(g.nombre)}</b><small>${esc(g.detalle)}</small></span>${todos.length?`<span class="cuenta">${hechos}/${todos.length}</span>`:''}</summary>
        ${archivos?`<button type="button" class="seccion" data-modulo="${i}"><b>Ver material del módulo</b><span class="cuenta">${archivos}${archivos===1?' archivo':' archivos'}</span></button>`:''}
        ${g.temas.map(t=>{
          const h=contar(t.ex);
          return `<button class="seccion" data-tema="${conjunto.indexOf(t)}">
          <span><b>${esc(t.id)} · ${esc(t.name)}</b><small>${libro.archivos?esc(archivoDe(t.start)?.tipo)+' · '+t.ex.length+(t.ex.length===1?' ejercicio':' ejercicios'):'Págs. '+t.start+'–'+t.end}</small></span>
          <span class="cuenta">${h}/${t.ex.length}</span>${seg(h,t.ex.length)}</button>`;
        }).join('')}</details>`;
    };
    const guias=libro.guias && conjunto.filter(t=>libro.guias[t.id]).flatMap(t=>t.ex);
    main.innerHTML=`<div class="hero">
      <div class="linea"><div><div class="medida">${n} <span style="font-size:.56em;font-weight:500">de ${total}</span></div><small>Ejercicios hechos</small></div>
        <div style="text-align:right"><div class="medida">${total-n}</div><small>Pendientes</small></div></div>
      ${seg(n,total)}
      ${guias?`<small>${guiasHechas()} de ${Object.keys(libro.guias).length} guías completas · ${contar(guias)}/${guias.length} ejercicios de guía</small>`:''}
      ${prox?boton('seguir',`<span>Continuar · ${esc(prox.seccion)} · Ej. ${etiqueta(prox)}</span><span>→</span>`,'primary'):'<strong>Completaste los ejercicios del plan.</strong>'}
      </div>
      <nav>${boton('auditoria','Revisar hechos','historial')}
        ${libro.archivos?boton('archivos','Material · '+libro.archivos.length+' archivos')+(libro.evaluacion?boton('evaluacion',esc(libro.evaluacion.titulo)):''):
          (lista.length?boton('teoria','Ver teoría'):'')+boton('libro','Libro de cálculo')+boton('plan','Plan de evaluación')}</nav>
      ${grupos[0]?.bloque?'':'<h2>'+(libro.archivos?'Ejercicios por tema':'Temas por parcial')+'</h2>'}
      ${grupos.map((g,i)=>(g.bloque?'<h2 class="sub">'+esc(g.bloque)+'</h2>':g.extra?'<h2 class="sub">Fuera del plan</h2><small>Práctica opcional. Se cuenta por separado.</small>':i===3&&!libro.archivos?'<h2 class="sub">Repaso del curso</h2>':'')+fila(g,i)).join('')}
      <p class="meta">${libro.guias?'Al terminar todos los ejercicios de una guía sumas un documento.':'Cada ejercicio cuenta una vez.'} Registra el tiempo real de estudio al terminar la sesión.</p>`;
    if(sesion.length) acciones(boton('sesion',`<span>Volver a la sesión</span><span>${contar(sesion)}/${sesion.length}</span>`,'regreso'));
    main.scrollTop=posicion;
    main.querySelectorAll('details').forEach(el=>el.ontoggle=()=>el.open?abiertos.add(+el.dataset.g):abiertos.delete(+el.dataset.g));
  }
  // El plan cuenta ejercicios distintos. El historial conserva cada intento por separado.
  const registros=x=>{
    const k=clave(x), m=marcas()[k];
    if(intentos) return intentos(k);
    return m?.d?[{id:'',d:m.d,en:m.mod}]:[];
  };
  const veces=n=>n+(n===1?' vez':' veces');
  const formatoDia=new Intl.DateTimeFormat('es',{day:'numeric',month:'long',year:'numeric'});
  const diaTexto=d=>formatoDia.format(new Date(d+'T12:00:00'));
  // La fecha de práctica es editable. El sello conserva fecha, hora y zona del toque.
  function sellos(v){
    const textos=[];
    const hora=(n,z)=>{
      if(!Number.isSafeInteger(n)||n<1||n>8640000000000000-86400000)return '';
      const iso=new Date(n).toISOString();
      const texto=window.regHoraTexto?.(n,z) ||
        new Date(n-(z??new Date(n).getTimezoneOffset())*60000).toISOString().slice(0,19).replace('T',' ');
      textos.push(texto);
      return `<time datetime="${iso}" title="${iso}">${esc(texto)}</time>`;
    };
    // Los intentos anteriores con UUID sí conservaban el instante de alta en «en».
    // En las marcas migradas «inicial», ese campo era la última modificación.
    const alta=hora(v.anotadoEn,v.desfase);
    const anterior=!alta && v.id && v.id!=='inicial' && v.en>=1e12 ? hora(v.en) : '';
    const edicion=hora(v.editadoEn,v.desfaseEdicion);
    const accion=!v.d?'Retirado':v.restaurado?'Restaurado':'Corregido';
    const html=`<div class="sellos"><small>${alta?'Anotado · '+alta:anterior?
      'Anotado (hora local) · '+anterior:'Hora de anotación no disponible'}</small>
      ${edicion?`<small>${accion} · ${edicion}</small>`:''}</div>`;
    return {html,texto:textos.join(' ')};
  }
  function auditar(solo=null){
    historial={solo,previo:historial,texto:'',tope:40,pos:0};
    revisarHechos();
  }
  function revisarHechos(){
    vista='auditoria';++revision;
    const h=historial;
    cabecera(h.solo?'Intentos del ejercicio':'Ejercicios hechos',h.solo?
      h.solo.seccion+' · Ejercicio '+(h.solo.label||h.solo.n):enSesion?tituloSesion||'Esta sesión':nombre);
    main.className='auditoria';
    const unicos=new Map(), marcasActuales=marcas();
    for(const x of h.solo?[h.solo]:enSesion?sesion:lista) if(marcasActuales[clave(x)]) unicos.set(clave(x),x);
    const filas=[], retirados=[];
    for(const x of unicos.values()){
      const todos=registros(x);
      todos.forEach((v,i)=>filas.push({x,...v,numero:i+1,total:todos.length}));
      for(const v of marcasActuales[clave(x)].intentos||[]) if(!v.d && v.editadoEn) retirados.push({x,...v});
    }
    filas.sort((a,b)=>b.d.localeCompare(a.d)||b.en-a.en);
    retirados.sort((a,b)=>b.editadoEn-a.editadoEn);
    main.innerHTML=`${h.solo?`<h2>${esc(h.solo.nombre)}</h2>`:'<input class="busqueda" type="search" aria-label="Buscar en hechos" placeholder="Tema, número, fecha u hora">'}
      <p class="conteo" role="status"></p><div id="ri-filas"></div>`;
    const campo=$('.busqueda');
    const dias=new Map(), tiempos=new Map();
    const fecha=d=>{if(!dias.has(d))dias.set(d,diaTexto(d));return dias.get(d)};
    const tiempo=v=>{if(!tiempos.has(v))tiempos.set(v,sellos(v));return tiempos.get(v)};
    const pintar=()=>{
      const palabras=normal(h.texto).trim().split(/\s+/).filter(Boolean);
      const coincide=v=>{
        const {x}=v,d=v.d||v.diaQuitado||'';
        const texto=normal([clave(x),x.label,x.nombre,x.extra?'extra':'',d,d&&fecha(d),d.split('-').reverse().join('/'),
          archivoDe(x.p)?.nombre,tiempo(v).texto].join(' '));
        return palabras.every(w=>texto.includes(w));
      };
      h.filas=palabras.length?filas.filter(coincide):filas;
      const bajas=palabras.length?retirados.filter(coincide):retirados;
      h.orden=[...new Set(h.filas.map(v=>v.x))];
      const n=h.orden.length,m=h.filas.length;
      $('.conteo').textContent=!m?(bajas.length?'Solo hay intentos retirados.':filas.length?'Sin coincidencias.':'Aún no hay ejercicios hechos.') :
        n+(n===1?' ejercicio':' ejercicios')+' · '+m+(m===1?' intento':' intentos');
      let anterior='';
      $('#ri-filas').innerHTML=h.filas.slice(0,h.tope).map(({x,d,numero:i,total},j)=>{
        const grupo=d!==anterior?`<h2>Práctica del <time datetime="${esc(d)}">${fecha(d)}</time></h2>`:'';
        anterior=d;
        return `${grupo}<article data-registro="${j}">
          <button type="button" class="referencia" data-a="enunciado" title="Ver enunciado">
            <span>${esc(x.seccion)} · Ejercicio ${etiqueta(x)}${x.extra?' · Extra':''}
            <small>${esc(x.nombre)} · p. ${numero(x.p)}</small></span><span aria-hidden="true">›</span>
          </button>
          ${tiempo(h.filas[j]).html}
          <div class="ajustes"><small>Intento ${i}/${total}</small>
            ${boton('fecha','Cambiar fecha')}${boton('quitar','Quitar')}</div></article>`;
      }).join('')+(m>h.tope?boton('masHechos','Mostrar más','mas'):'')+
        (bajas.length?`<details id="ri-retirados" ${h.bajasAbiertas||palabras.length?'open':''}>
          <summary>Intentos retirados · ${bajas.length}</summary>
          ${bajas.slice(0,h.tope).map(v=>`<article>
            <b>${esc(v.x.seccion)} · Ejercicio ${etiqueta(v.x)}
            ${v.diaQuitado?`<small>Práctica del ${diaTexto(v.diaQuitado)}</small>`:''}</b>
            ${tiempo(v).html}</article>`).join('')}
          ${bajas.length>h.tope?boton('masHechos','Mostrar más','mas'):''}</details>`:'');
      const detalles=$('#ri-retirados');
      if(detalles) detalles.ontoggle=()=>{h.bajasAbiertas=detalles.open};
    };
    if(campo){
      campo.value=h.texto;
      campo.oninput=()=>{h.texto=campo.value;h.tope=40;h.pos=0;pintar()};
    }
    pintar();
    acciones(avisoCambio()||boton('atras',h.solo?'Volver al ejercicio':enSesion?'Volver a la sesión':'Todos los temas'));
    main.scrollTop=h.pos;
  }
  function avisoCambio(){
    return ultimaCorreccion?`<div class="correccion" role="status"><span>${esc(ultimaCorreccion.mensaje)}</span>${boton('deshacer','Deshacer')}</div>`:'';
  }
  function corregir(registro,d,deshacer=false){
    const {x,id,d:antes}=registro, k=clave(x);
    try{
      if(id || !anotarIntento){
        const actual=registros(x).find(v=>v.id===id);
        if((actual?.d||'')!==antes)throw Error();
      }
      const extra=registro.extra??marcas()[k]?.extra??x.extra;
      let nuevoId=id;
      if(anotarIntento) nuevoId=anotarIntento(k,extra,{id,d});
      else marcar(k,extra,d);
      const aviso=!d?'Intento quitado':antes?'Fecha corregida':'Nuevo intento guardado';
      ultimaCorreccion=deshacer?null:{x,id:nuevoId,d,antes,extra,mensaje:aviso+' · '+x.seccion+' · Ej. '+(x.label||x.n)};
      if(vista==='auditoria') revisarHechos();
      else{
        actualizarPie();
        $('.pista').innerHTML=avisoCambio()||'Cambio deshecho.';
      }
    }catch{
      const aviso='No se guardó el cambio. Revisa el ejercicio e inténtalo de nuevo.';
      if(vista==='auditoria') $('.conteo').textContent=aviso;
      else $('.pista').textContent=aviso;
    }
  }
  function accionRegistro(b,fila){
    const r=historial.filas[+fila.dataset.registro];
    switch(b.dataset.a){
      case 'enunciado':if(historial.solo) atras();else abrir(r.x);break;
      case 'quitar':corregir(r,'');break;
      case 'fecha':{
        const zona=fila.querySelector('.ajustes');
        zona.innerHTML=`<input type="date" required aria-label="Fecha del intento" max="${esc(hoy||fechaLocal())}" value="${esc(r.d)}">
          ${boton('guardarFecha','Guardar')}${boton('cancelarFecha','Cancelar')}`;
        zona.querySelector('input').focus();break;
      }
      case 'guardarFecha':{
        const dia=fila.querySelector('input');
        if(!dia.reportValidity())return;
        if(dia.value!==r.d)corregir(r,dia.value);else revisarHechos();
        break;
      }
      case 'cancelarFecha':revisarHechos();break;
    }
  }
  function biblioteca(indice=moduloMaterial){
    if(indice!==moduloMaterial||vista==='inicio'||vista==='evaluacion'){
      moduloMaterial=indice;buscarMaterial='';posicionMaterial=0;
    }
    vista='archivos';++revision;
    const grupo=grupos[moduloMaterial];
    const indices=grupo?[...new Set(grupo.material)].filter(i=>libro.archivos[i]):libro.archivos.map((_,i)=>i);
    cabecera('Material de estudio',grupo?.nombre||nombre);
    main.className='archivos';
    main.innerHTML='<input class="busqueda" type="search" aria-label="Buscar material" placeholder="Buscar por tema o archivo">'+
      '<p class="meta" role="status" id="ri-resultados"></p>'+indices.map((i,j)=>{
      const a=libro.archivos[i];
      const t=conjunto.find(t=>t.id===a.seccion);
      return (libro.archivos[indices[j-1]]?.tema===a.tema?'':'<h2 data-carpeta="'+esc(a.tema)+'">'+esc(a.tema)+'</h2>')+
      `<button class="documento" data-archivo="${i}"><span><small>${esc(a.tipo)} · ${esc((a.formato||'pdf').toUpperCase())} · ${a.end-a.start+1} pág.</small>${esc(a.nombre)}
        ${t?`<b> · ${contar(t.ex)}/${t.ex.length} hechos</b>`:''}</span>›</button>`;
    }).join('');
    const campo=$('.busqueda');
    campo.value=buscarMaterial;
    campo.oninput=()=>{
      buscarMaterial=campo.value;
      const palabras=normal(buscarMaterial).trim().split(/\s+/), carpetas=new Set();
      let n=0;
      for (const b of main.querySelectorAll('[data-archivo]')) {
        const a=libro.archivos[+b.dataset.archivo];
        const texto=normal([a.tema,a.nombre,a.original,a.tipo,a.formato,a.seccion].join(' '));
        b.hidden=!palabras.every(w=>texto.includes(w));
        if(!b.hidden){ n++; carpetas.add(a.tema); }
      }
      main.querySelectorAll('[data-carpeta]').forEach(h=>h.hidden=!carpetas.has(h.dataset.carpeta));
      $('#ri-resultados').textContent=n?(n===1?'1 archivo':n+' archivos')+' · '+carpetas.size+(carpetas.size===1?' carpeta':' carpetas'):'Sin resultados';
    };
    campo.oninput();
    main.scrollTop=posicionMaterial;
    acciones(boton('inicio',grupo?'Ver temas':'Ver ejercicios')+(grupo?boton('archivos','Todos los archivos'):''));
  }
  function evaluacion(){
    vista='evaluacion';++revision;
    cabecera('Próxima evaluación',nombre);
    const ev=libro.evaluacion;
    main.innerHTML=`<div class="plan"><h1>${esc(ev.titulo)}</h1><p>${esc(ev.fecha)}</p><small>${esc(ev.fuente)}</small></div>`+
      ev.temas.map(t=>{
        const secciones=conjunto.filter(s=>t.ids.includes(s.id));
        const docs=(t.material||[]).map(i=>`<button class="lectura" data-archivo="${i}">${esc(libro.archivos[i].nombre)}</button>`).join('');
        return `<div class="plan"><h2>${esc(t.nombre)}</h2><p class="meta">${esc(t.detalle)}</p>`+docs+secciones.map(s=>
          `<button class="documento" data-tema="${conjunto.indexOf(s)}"><span>${esc(s.name)}</span><small>${contar(s.ex)}/${s.ex.length}</small></button>`).join('')+'</div>';
      }).join('');
    acciones(boton('inicio','Todos los temas')+boton('archivos','Material'));
  }
  let tema;
  function irTema(t){
    tema=t;vista='tema';++revision;
    cabecera('Ejercicios',nombre);
    const n=contar(t.ex), esLibro=archivoDe(t.start)?.tipo==='Libro';
    const visibles=t.ex.filter(x=>filtro==='Todos'||hecho(x)===(filtro==='Hechos'));
    main.innerHTML=`<div class="cab"><small>Sección ${esc(t.id)} · ${libro.archivos?esc(archivoDe(t.start)?.tipo):'Págs. '+t.start+'–'+t.end}</small>
      <h1>${esc(t.name)}</h1>${seg(n,t.ex.length)}<div class="linea"><span>${n} de ${t.ex.length} hechos</span>${libro.archivos&&!esLibro?boton('leer','Ver PDF'):boton('teoria','Ver teoría')}</div>
      <div class="linea">${['Todos','Pendientes','Hechos'].map(k=>`<button data-filtro="${k}" aria-pressed="${filtro===k}">${k}</button>`).join('')}</div>
      </div><div class="numeros${esLibro?' libro':''}">${visibles.map(x=>`<button title="Ejercicio ${etiqueta(x)}" data-n="${x.n}" aria-pressed="${hecho(x)}">${hecho(x)?'✓ ':''}${etiqueta(x)}<small>p. ${numero(x.p)}</small></button>`).join('')}</div>
      ${visibles.length?'':`<p class="aviso">${filtro==='Pendientes'?'Sección completada.':'Aún no has marcado ejercicios en esta sección.'}</p>`}`;
    const lote=lotes.get(t);
    const completar=completarSeccion && n<t.ex.length && filtro!=='Hechos'
      ? boton('completarSeccion','Marcar todos como hechos','primary completar-seccion') : '';
    const aviso=lote ? `<div class="correccion" role="status"><span>${lote.cantidad} ${lote.cantidad===1?'ejercicio marcado':'ejercicios marcados'}</span>${boton('deshacerSeccion','Deshacer')}</div>` : '';
    acciones(aviso+boton('inicio','Ver todos los temas')+completar);
  }
  function cambiarSeccion(deshacer){
    if(vista!=='tema'||!completarSeccion)return;
    const posicion=main.scrollTop;
    try{
      if(deshacer){
        lotes.get(tema).deshacer();
        lotes.delete(tema);
      }else{
        const lote=completarSeccion(tema.id,tema.ex);
        if(lote.cantidad){
          lotes.set(tema,lote);
          // Evitar que una baja anterior restaure un segundo intento en el historial.
          if(ultimaCorreccion && !ultimaCorreccion.d && tema.ex.includes(ultimaCorreccion.x))ultimaCorreccion=null;
        }
      }
    }catch{
      pie.querySelector('[role=alert]')?.remove();
      pie.insertAdjacentHTML('afterbegin','<div role="alert">No se guardó el cambio. Inténtalo de nuevo.</div>');
      return;
    }
    irTema(tema);
    main.scrollTop=posicion;
    (pie.querySelector('[data-a=deshacerSeccion], [data-a=completarSeccion]') || pie.querySelector('button')).focus({preventScroll:true});
  }
  function abrir(x,verTeoria=false){
    if (!x) return;
    seleccionado=x;
    lecturas=lecturasDeEjercicio(libro,x);
    lectura=0;posiciones={};
    tema=conjunto.find(t=>t.ex.includes(x));
    origenTeoria=verTeoria?(enSesion?'sesion':vista):'';
    if(verTeoria){
      if(!lecturas.length){
        if(libro.archivos) biblioteca(-1);
        else mostrar('tema',tema.start);
        return;
      }
      mostrar('teoria',lecturas[0].start);
      return;
    }
    mostrar('ejercicio',x.p);
  }
  function atras(){
    if(vista==='auditoria'){
      const {solo,previo}=historial;
      historial=previo;
      if(solo) abrir(solo);else if(enSesion)irSesion();else inicio();
    }
    else if(vista==='inicio' && sesion.length) irSesion();
    else if(vista==='inicio'||vista==='sesion') cerrar();
    else if(vista!=='visor') inicio();
    else if(modo==='teoria' && origenTeoria==='tema') irTema(tema);
    else if(modo==='teoria' && origenTeoria==='sesion') irSesion();
    else if(modo==='teoria' && origenTeoria==='inicio') inicio();
    else if(modo==='teoria') cambiarPestana('ejercicio');
    else if(historial) revisarHechos();
    else if(ejercicioInicial && modo==='ejercicio') cerrar();
    else if(enSesion) irSesion();
    else if(modo==='archivo') origen==='evaluacion'?evaluacion():biblioteca();
    else if(modo==='ejercicio'||modo==='tema') irTema(tema);
    else inicio();
  }
  function actualizarPie(){
    const x=seleccionado,orden=recorrido(),i=orden.indexOf(x),m=hecho(x);
    const n=m?registros(x).length:0;
    $('#ri-intentos').innerHTML=n&&anotarIntento?
      boton('intentos','Historial · '+veces(n))+boton('repetir','Repetir'):
      marcas()[clave(x)]?.intentos?.some(i=>!i.d && i.editadoEn)?boton('intentos','Ver intentos retirados'):'';
    acciones(`<button data-a="prev" aria-label="Ejercicio anterior" ${i<1?'disabled':''}>‹</button>
       <button class="marcar ${m?'':'primary'}" data-a="hecho" aria-pressed="${m}">${n>1?'Quitar último':m?'✓ Hecho':'Marcar hecho'}</button>
       <button data-a="sig" ${i===orden.length-1?'disabled':''}>Siguiente ›</button>`);
    $('#ri-progreso').textContent=enSesion?`${contar(sesion)} de ${sesion.length} en la sesión`:`${contar(tema.ex)} de ${tema.ex.length} en esta sección`;
  }
  function centrar(ajustar=true){
    const visor=$('.papel'), img=$('.hoja img'),hoja=$('.hoja');
    if(!img||!img.naturalWidth||!visor.clientWidth)return;
    const x=modo==='ejercicio'&&seleccionado.p===pagina ? seleccionado:null;
    const anterior=hoja.offsetWidth;
    const ratio=anterior ? (visor.scrollTop+visor.clientHeight/2)/anterior : 0;
    const horizontal=anterior ? (visor.scrollLeft+visor.clientWidth/2)/anterior : 0;
    hoja.style.width=Math.round(visor.clientWidth*zoom)+'px';
    const ancho=hoja.offsetWidth;
    visor.scrollTop=ajustar ? x?x.y*img.offsetHeight-Math.min(visor.clientHeight*.31,170):0 : ratio*ancho-visor.clientHeight/2;
    visor.scrollLeft=ajustar ? x?(libro.archivos&&zoom<=1.24?(ancho-visor.clientWidth)/2:x.x*ancho-25):0 : horizontal*ancho-visor.clientWidth/2;
  }
  function cambiarPestana(tipo){
    if(tipo===modo || pestanas.hidden)return;
    origenTeoria='';
    const visor=$('.papel');
    // Conservar solo la página visible de la otra pestaña, sin volver a pedir el PDF.
    const destino=posiciones[tipo];
    posiciones={[modo]:{pagina,zoom,hoja:$('.hoja'),ancho:visor.clientWidth,
      arriba:visor.scrollTop,izquierda:visor.scrollLeft,pista:$('.pista')}};
    mostrar(tipo,destino?.pagina??(tipo==='teoria'?lecturas[lectura].start:seleccionado.p),destino);
    $('#ri-'+tipo).focus({preventScroll:true});
  }
  pestanas.onkeydown=e=>{
    if(!['ArrowLeft','ArrowRight','Home','End'].includes(e.key))return;
    e.preventDefault();
    cambiarPestana(e.key==='Home'?'ejercicio':e.key==='End'?'teoria':modo==='teoria'?'ejercicio':'teoria');
  };
  function mostrar(tipo,p,anterior){
    const continuar=tipo==='teoria' && vista==='visor' && modo==='teoria' && pagina>=lecturas[lectura].start && pagina<=lecturas[lectura].end;
    const desplazamiento=continuar?$('.papel').scrollLeft:0;
    modo=tipo;pagina=p;vista='visor';
    const ej=modo==='ejercicio',plan=modo==='plan',x=seleccionado;
    const teoria=modo==='teoria'?lecturas[lectura]:null;
    const archivo=archivoDe(p), esLibro=archivo?.tipo==='Libro';
    const min=plan?1:teoria?.start??archivo?.start??paginas[0],max=plan?2:teoria?.end??archivo?.end??paginas.at(-1);
    cabecera(ej||teoria?`Ejercicio ${x.label || x.n} · ${x.seccion}`:plan?'Plan de evaluación':archivo?'Material de estudio':'Libro de cálculo',ej||teoria||archivo?nombre:plan?libro.plan:libro.autor);
    main.className=teoria?'lector visor teoria':'lector visor';
    if((ej||teoria) && lecturas.length){
      pestanas.hidden=false;
      for(const b of pestanas.children){
        const activa=b.dataset.pestana===modo;
        b.setAttribute('aria-selected',activa);
        b.tabIndex=activa?0:-1;
      }
      main.setAttribute('role','tabpanel');
      main.setAttribute('aria-labelledby','ri-'+modo);
    }
    const url=archivo?.enlace || libro.enlace;
    const enlace=/^https:\/\/drive\.google\.com\/file\/d\/[A-Za-z0-9_-]+\/view/.test(url)
      ? `<a rel="noopener noreferrer" target="_blank" href="${esc(url)}">${archivo?'PDF original':'Libro completo'} ↗</a>`:'';
    main.innerHTML=`<div class="ficha">
        ${ej?`<h2>${esc(x.nombre)}</h2><div class="linea"><small id="ri-progreso" aria-live="polite"></small>${historial?boton('atras','Hechos'):enSesion?boton('sesion','Lista'):''}${boton('inicio','Temas')}</div><div id="ri-intentos"></div>`:
          teoria && lecturas.length>1?`<select aria-label="Material de teoría" id="ri-lectura">${lecturas.map((a,i)=>
            `<option value="${i}"${i===lectura?' selected':''}>${esc(a.nombre)}</option>`).join('')}</select>`:
          !plan?`<h2>${esc(teoria?.nombre || archivo?.nombre || libro.titulo)}</h2>`:''}
        ${ej&&x.nota?`<small>${esc(x.nota)}</small>`:''}
        ${!ej&&!plan&&!teoria&&libro.rangos?`<small>Páginas disponibles · ${libro.rangos.map(([a,b])=>a+'–'+b).join(' · ')}</small>`:''}
        ${ej&&(x.ctx||x.next||p!==x.p)?`<div class="linea">
          ${x.ctx&&p!==x.ctx?boton('contexto','Ver consigna'):''}${x.next&&p!==x.next?boton('sigue','Continuación'):''}
          ${p!==x.p?boton('original','Volver al ejercicio'):''}</div>`:''}
      </div>
      <div class="barra">
        <div class="linea">
        <button data-a="menosPagina" aria-label="Página anterior" ${p<=min?'disabled':''}>‹</button>
        ${teoria?`<small aria-live="polite">Pág. ${numero(p)}${archivo&&!esLibro?' / '+(max-min+1):''}</small>`:
          esLibro&&!ej?`<label class="archivo-pag"><input type="number" aria-label="Página del PDF" inputmode="numeric" min="1" max="${max-min+1}" value="${numero(p)}" id="ri-pag"> / ${max-min+1}</label>`:
          ej||plan||archivo?`<small>Pág. ${numero(p)}${plan?' / 2':archivo?' / '+(max-min+1):''}</small>`:
          `<input type="number" aria-label="Página impresa" inputmode="numeric" min="${min}" max="${max}" value="${p}" id="ri-pag">`}
        <button data-a="masPagina" aria-label="Página siguiente" ${p>=max?'disabled':''}>›</button></div>
        <div class="linea"><button data-a="menos" aria-label="Reducir">−</button>
        ${boton('ajustar','Ajustar')}<button data-a="mas" aria-label="Ampliar">+</button></div>
      </div>
      <div class="papel" tabindex="0" aria-label="Página del material"><div class="aviso" role="status">Abriendo la página…</div></div>
      ${ej?`<div class="pista" role="status">${p===x.p?'Pulsa + para ampliar el ejercicio resaltado.':'Consultando otra página del material.'}</div>`:''}`;
    if(ej) actualizarPie();
    else if(teoria){
      if(!libro.archivos) acciones(boton(enSesion?'sesion':'inicio',enSesion?'Ver sesión':'Ver temas')+boton('leer','Abrir libro'));
      const selector=$('#ri-lectura');
      if(selector)selector.onchange=()=>{
        lectura=+selector.value;
        mostrar('teoria',lecturas[lectura].start);
        $('#ri-lectura').focus({preventScroll:true});
      };
    }
    else if(plan) acciones(boton('inicio','Temas')+boton('descargar','Descargar plan'));
    else {
      const t=archivo && conjunto.find(t=>t.id===archivo.seccion);
      const ejercicios=t?`<button data-tema="${conjunto.indexOf(t)}" class="primary">Ejercicios</button>`:'';
      acciones(boton(archivo?'archivos':'inicio',archivo?'Material':'Temas')+ejercicios+
        (archivo?.partes?boton('originalArchivo','Descargar'):enlace));
    }
    const campo=$('#ri-pag');
    if(campo){
      const buscar=()=>{const n=campo.valueAsNumber+(esLibro?min-1:0);if(n>=min&&n<=max&&paginas.includes(n)){if(n!==pagina)mostrar(modo,n)}
        else{campo.value=numero(pagina);campo.setCustomValidity('Elige una de las páginas disponibles.');campo.reportValidity();campo.setCustomValidity('')}};
      campo.onkeydown=e=>{if(e.key==='Enter'){e.preventDefault();buscar()}};
      campo.onchange=buscar;
    }
    const el=$('.papel'),id=++revision,k=(plan?'plan':'p')+pagina;
    if(anterior?.pista)$('.pista').replaceWith(anterior.pista);
    if(anterior?.hoja){
      el.replaceChildren(anterior.hoja);
      zoom=anterior.zoom;
      const escala=el.clientWidth/(anterior.ancho||el.clientWidth);
      anterior.hoja.style.width=Math.round(el.clientWidth*zoom)+'px';
      el.scrollTo(anterior.izquierda*escala,anterior.arriba*escala);
      return;
    }
    const render=async()=>{
      try{
        const visible=()=>id===revision&&ok();
        let src;
        if(archivo?.partes){
          const {lectorDeMaterial}=await import('./revision-pdf.mjs');
          if(!visible())return;
          lector??=lectorDeMaterial(pedir,ok);
          src=await lector.imagen(archivo,numero(p),visible);
        }else{
          const contenido=temporal.get(k)||await pedir(k);
          if(!visible())return;
          if(!temporal.has(k)&&temporal.size>=8)temporal.delete(temporal.keys().next().value);
          temporal.set(k,contenido);
          src='data:image/'+(contenido.startsWith('/9j/')?'jpeg':'png')+';base64,'+contenido;
        }
        if(!visible())return;
        const marca=ej&&x.p===pagina?x:null;
        const hoja=document.createElement('div'), img=new Image();
        hoja.className='hoja';img.alt=(plan?'Plan de evaluación':archivo?.nombre || 'Libro de cálculo')+', página '+numero(p);
        img.src=src;
        await img.decode();
        if(id!==revision||!ok())return;
        hoja.append(img);
        if(marca){
          const resalte=document.createElement('span');
          resalte.className='marca';
          const ancho=esLibro?Math.min(5.2,Math.max(3.2,1.12*String(marca.label||marca.n).split(' ').pop().length)):marca.n<10?2.9:3.85;
          resalte.style.cssText=`top:${(marca.y-.005)*100}%;left:${(marca.x-.006)*100}%;height:2.05%;width:${ancho}%`;
          hoja.append(resalte);
        }
        el.replaceChildren(hoja);
        if(continuar){
          centrar();
          el.scrollLeft=desplazamiento;
          return;
        }
        zoom=marca&&el.clientWidth<680
          ? archivo ? (archivo.tipo==='Guía'?1.24:esLibro?1.08:1) : Math.min(2.13,Math.max(1.86,760/el.clientWidth))
          : 1;
        centrar();
      }catch{if(id===revision&&ok())fallo(el,'No se pudo abrir esta página. Comprueba tu conexión.','pagina')}
    };
    render();
  }
  async function descargar(b){
    b.disabled=true;
    try{
      const data=await pedir('planpdf');
      if(!ok())return;
      const link=document.createElement('a');
      link.href='data:application/pdf;base64,'+data;
      link.download='Plan de evaluación.pdf';link.click();
    }catch{b.textContent='Reintentar descarga'}finally{b.disabled=false}
  }
  dlg.addEventListener('click',e=>{
    const b=e.target.closest('button');
    if(!b||b.disabled)return;
    if(!ok()){cerrar();return}
    const {a,tema:t,filtro:f,n}=b.dataset;
    if(vista==='inicio')posicion=main.scrollTop;
    if(vista==='sesion')posicionSesion=main.scrollTop;
    if(vista==='auditoria'){
      historial.pos=main.scrollTop;
      const fila=b.closest('[data-registro]');
      if(fila){accionRegistro(b,fila);return}
    }
    if(b.dataset.pestana){cambiarPestana(b.dataset.pestana);return}
    if(b.dataset.sesion!=null){abrir(sesion[+b.dataset.sesion]);return}
    if(b.dataset.modulo!=null){biblioteca(+b.dataset.modulo);return}
    if(b.dataset.archivo!=null){
      origen=vista;
      if(vista==='archivos') posicionMaterial=main.scrollTop;
      mostrar('archivo',libro.archivos[+b.dataset.archivo].start);return
    }
    if(t!=null){filtro='Todos';irTema(conjunto[+t]);return}
    if(f){filtro=f;irTema(tema);return}
    if(n){abrir(tema.ex.find(x=>x.n===+n));return}
    switch(a){
      case 'buscar':abrirBuscador=true;cerrar();break;
      case 'cargar':iniciar();break;
      case 'atras':atras();break;
      case 'cerrar':cerrar();break;
      case 'inicio':inicio();break;
      case 'sesion':irSesion();break;
      case 'auditoria':auditar();break;
      case 'completarSeccion':cambiarSeccion(false);break;
      case 'deshacerSeccion':cambiarSeccion(true);break;
      case 'intentos':auditar(seleccionado);break;
      case 'masHechos':historial.tope+=40;revisarHechos();break;
      case 'deshacer':if(ultimaCorreccion)corregir(ultimaCorreccion,ultimaCorreccion.antes,true);break;
      case 'repetir':corregir({x:seleccionado,id:'',d:''},hoy||fechaLocal());break;
      case 'archivos':biblioteca(vista==='visor'?moduloMaterial:-1);break;
      case 'evaluacion':evaluacion();break;
      case 'seguir':abrir(enSesion?pendienteSesion():foco());break;
      case 'teoria':abrir(referenciaTeoria(),true);break;
      case 'leer':mostrar('tema',vista==='visor'?pagina:tema.start);break;
      case 'libro':mostrar('libro',libro.inicio);break;
      case 'plan':mostrar('plan',1);break;
      case 'descargar':descargar(b);break;
      case 'originalArchivo':
        b.disabled=true;
        import('./revision-pdf.mjs').then(({lectorDeMaterial})=>{
          if(!ok())return;
          lector??=lectorDeMaterial(pedir,ok);
          if (b.isConnected) return lector.descargar(archivoDe(pagina));
        }).catch(()=>{b.textContent='Reintentar descarga'}).finally(()=>{b.disabled=false});
        break;
      case 'prev':
      case 'sig':{
        const orden=recorrido();
        abrir(orden[orden.indexOf(seleccionado)+(a==='sig'?1:-1)]);break;
      }
      case 'pagina':mostrar(modo,pagina);break;
      case 'contexto':mostrar(modo,seleccionado.ctx);break;
      case 'sigue':mostrar(modo,seleccionado.next);break;
      case 'original':mostrar(modo,seleccionado.p);break;
      case 'menosPagina':mostrar(modo,modo==='plan'?pagina-1:paginas[paginas.indexOf(pagina)-1]);break;
      case 'masPagina':mostrar(modo,modo==='plan'?pagina+1:paginas[paginas.indexOf(pagina)+1]);break;
      case 'menos':zoom=Math.max(1,zoom-.5);centrar(false);break;
      case 'mas':{
        const enfocar=modo==='ejercicio'&&pagina===seleccionado.p&&zoom<=1.24;
        zoom=Math.min(4,zoom+.5);centrar(enfocar);break;
      }
      case 'ajustar':zoom=1;centrar();break;
      case 'hecho':
        try{
          if(hecho(seleccionado)&&anotarIntento){
            corregir({x:seleccionado,...registros(seleccionado).at(-1)},'');
            break;
          }
          marcar(clave(seleccionado),seleccionado.extra);actualizarPie();
          ultimaCorreccion=null;
          $('.pista').textContent=hecho(seleccionado)?'Guardado. Toca Hecho para desmarcarlo.':'Ejercicio pendiente de nuevo.';
          $('[data-a="hecho"]').focus({preventScroll:true});
        }catch{$('.pista').textContent='No se pudo guardar. Inténtalo otra vez.'}
        break;
    }
  });
  // Un cambio de altura del pie no debe recentrar el ejercicio al volver de la teoría.
  const cambios=new ResizeObserver(()=>{
    const hoja=$('.hoja');
    if(hoja && hoja.offsetWidth!==Math.round($('.papel').clientWidth*zoom))centrar(false);
  });
  cambios.observe(main);
  dlg.addEventListener('close',()=>cambios.disconnect(),{once:true});
  iniciar();
}
