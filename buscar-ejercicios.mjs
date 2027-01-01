// Los catálogos y los fragmentos se mantienen en el diálogo de la cuenta actual.
// El enunciado siempre se abre con el lector original, en la página y marca del índice.
const esc = s => String(s ?? '').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const normal = s => String(s || '').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'')
  .replace(/[–—−]/g,'-').replace(/(\d),(\d)/g,'$1.$2').replace(/[^a-z0-9.-]+/g,' ').replace(/\s+/g,' ').trim();
const decodificar = base64 => JSON.parse(new TextDecoder().decode(Uint8Array.from(atob(base64),c=>c.charCodeAt(0))));
const miles = n => new Intl.NumberFormat('es-VE').format(n);
const palabras = s => ' '+normal(s).replace(/[.-]/g,' ')+' ';

export function catalogo(curso,libro) {
  const temas=new Map(libro.secciones.map(t=>[t.id,t])), vistos=new Set(), lista=[];
  for(const grupo of libro.grupos) for(const id of grupo.ids) {
    const t=temas.get(id);
    if(!t) continue;
    for(const x of t.ex) {
      const clave=id+'-'+x.n, extra=!!(x.extra||t.extra);
      if(vistos.has(clave) || extra!==!!grupo.extra) continue;
      vistos.add(clave);
      const archivo=libro.archivos?.find(a=>a.start<=x.p && x.p<=a.end);
      const pagina=x.p-(archivo?.start||1)+1;
      const fuente=archivo?.tipo || 'Libro', etiqueta=String(x.label||x.n);
      const titulo=palabras(t.name), asignatura=palabras(curso.nombre);
      const contexto=palabras([grupo.nombre,grupo.detalle,archivo?.nombre,archivo?.original,
        archivo?.tema,fuente,libro.autor,libro.titulo,extra?'adicional opcional':'',x.nota].join(' '));
      lista.push({curso:curso.id,nombre:curso.nombre,tema:t.name,id,clave,extra,etiqueta,fuente,pagina,
        titulo,asignatura,contexto,seccion:normal(id),referencia:normal(clave),codigo:normal(etiqueta).replace(/\.$/,''),
        texto:'',fragmento:''});
    }
  }
  return lista;
}

export function adjuntarTextos(filas,textos) {
  for(const x of filas) {
    const s=textos?.[x.clave];
    if(typeof s!=='string') continue;
    x.fragmento=s.replace(/\s+/g,' ').trim().slice(0,600);
    x.texto=palabras(x.fragmento);
  }
}

function consulta(s) {
  let pagina=0;
  const tokens=normal(s).replace(/\bcalculo\s+2\s+(?=(?:\d|ej|tema|seccion))/g,'calculo ii ')
    .replace(/\b(?:paginas?|pags?|p)\.?\s*(\d+)\b/g,(_,n)=>{pagina=+n;return ' '})
    .replace(/\b(?:ejercicios?|ej|ejerc|problemas?|numero|num|nro|n|seccion|tema)\b\.?/g,' ')
    .replace(/(\d+\.\d+)\.(\d+)\b/g,'$1 $2')
    .replace(/\s*-\s*/g,'-').split(/\s+/).map(t=>t.replace(/^[.-]+|[.-]+$/g,''))
    .filter(t=>t && !/^(?:de|del|en|el|la|los|las|un|una|y|por|para|con|al)$/.test(t));
  return {pagina,tokens};
}

export function filtrar(filas,q,curso,tema,estado,intentos) {
  const {tokens,pagina}=consulta(q);
  const hits=[];
  siguiente: for(const x of filas) {
    if(curso && curso!==x.curso || tema && tema!==x.curso+':'+x.id || pagina && x.pagina!==pagina) continue;
    const veces=intentos(x.curso,x.clave);
    if(estado==='hechos' && !veces || estado==='pendientes' && veces || estado==='repetidos' && veces<2) continue;
    let puntos=0, extracto='';
    for(const t of tokens) {
      if(t===x.referencia) puntos+=1000;
      else if(t===x.codigo) puntos+=100;
      else if(t===x.seccion) puntos+=80;
      else if(x.codigo.includes(' ') && x.codigo.split(' ').includes(t)) puntos+=50;
      else if(/^\d+$/.test(t)) {
        // En el libro con numeración de capítulo se admite también la parte tras el guion.
        if(x.codigo.endsWith('-'+t)) puntos+=20;
        else continue siguiente;
      }
      else if(/^[a-z]?\d+[.-]/.test(t) || /^[a-z]\d+$/.test(t)) continue siguiente;
      else {
        const buscar=' '+t.replace(/[.-]/g,' ');
        if(x.titulo.includes(buscar)) puntos+=x.titulo.includes(buscar+' ')?32:23;
        else if(x.asignatura.includes(buscar)) puntos+=14;
        else if(x.contexto.includes(buscar)) puntos+=9;
        else if(x.texto.includes(buscar)) {
          puntos+=4;
          if(!extracto) extracto=t;
        } else continue siguiente;
      }
    }
    hits.push({x,puntos,veces,extracto});
  }
  return hits.sort((a,b)=>b.puntos-a.puntos);
}

function fragmento(x,t) {
  if(!t) return '';
  // Solo se muestra una pista de texto cuando aportó la coincidencia.
  const s=x.fragmento, i=s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'').indexOf(t);
  if(i<0) return '';
  const inicio=Math.max(0,i-35), fin=Math.min(s.length,i+t.length+58);
  return `<span class="extracto">${inicio?'…':''}${esc(s.slice(inicio,i))}<mark>${esc(s.slice(i,i+t.length))}</mark>${esc(s.slice(i+t.length,fin))}${fin<s.length?'…':''}</span>`;
}


const estilo=`
:host{font:16px/1.4 system-ui,sans-serif;--f:#f6f7f9;--c:#fff;--l:#dbe4e6;--t:#182c30;--m:#51656c;--a:#00675e;--suave:#d8f1ea;color-scheme:light dark}
@media(prefers-color-scheme:dark){:host{--f:#101415;--c:#1c2224;--l:#344246;--t:#f5f7f7;--m:#afbdc1;--a:#8ee4cf;--suave:#153e37}}
*{box-sizing:border-box}
dialog{background:var(--f);color:var(--t);border:0;width:min(760px,100%);height:92dvh;max-height:100dvh;max-width:100%;margin:auto;border-radius:20px;padding:0;box-shadow:0 12px 60px #0004}
dialog::backdrop{background:#07141ac0}
dialog[open]{display:flex;flex-direction:column;overflow:hidden}
header,form,.barra,.filtros,.fila{display:flex;align-items:center;gap:8px}
.arriba{padding:10px 18px 12px;background:var(--c);border-bottom:1px solid var(--l);flex:none}
header,.barra,.fila{justify-content:space-between}
h1,p{margin:0}h1{font-size:1.16rem;line-height:1.25}
button,input,select{min-height:44px;font:inherit;color:inherit;min-width:0;border:1px solid var(--l);background:var(--c);border-radius:11px;cursor:pointer}
button{font-size:.92rem;font-weight:600;touch-action:manipulation}
button:hover,select:hover{border-color:var(--a)}
:focus-visible{outline:2px solid var(--a);outline-offset:1px}
header button{min-width:44px;font-size:1.4rem;border:0}
form{margin:6px 0 10px}
input{cursor:text;padding:0 12px;width:100%;background:var(--f);height:48px}
.filtros{flex-wrap:wrap}
select{font-size:.9rem;flex:1;padding:0 6px}
#be-tema{flex:1.4}
main{flex:1;min-height:0;overflow:auto;overscroll-behavior:contain;padding:0 18px 24px}
.barra{min-height:48px}
.barra button,.error button,#be-mas{border:0;background:transparent;color:var(--a)}
small,.barra,.nota{color:var(--m);font-size:.84rem;line-height:1.4}
#be-lista{display:grid;gap:8px}
.item{display:grid;gap:5px;text-align:left;width:100%;padding:12px 14px;overflow-wrap:anywhere;line-height:1.35}
.item b{font-size:1rem}
.item small,.extracto{font-weight:400}
.item .fila span{color:var(--a);font-size:.83rem;border-radius:7px;background:var(--suave);padding:3px 7px;flex:none}
.item .fila span.pendiente{color:var(--m);background:var(--f)}
.extracto{font-size:.88rem;color:var(--m)}
mark{background:var(--suave);color:var(--a);font-weight:600}
.nota,.error{margin:8px 0}
#be-pistas{display:flex;gap:7px;flex-wrap:wrap;margin-bottom:12px}
#be-pistas button{padding:4px 10px;font-size:.86rem;color:var(--a)}
#be-mas{width:100%;margin:8px auto}
#be-mas[hidden],#be-pistas:empty,.error:empty{display:none}
@media(max-width:600px){
  dialog{border-radius:0;height:100dvh}
  .arriba{padding:calc(4px + env(safe-area-inset-top)) 12px 10px}
  main{padding:0 12px calc(24px + env(safe-area-inset-bottom))}
  #be-tema{order:3;flex:0 0 100%;width:100%}
  .fila{flex-wrap:wrap}
  #be-curso{flex:1.35}
}
@media(max-height:460px){
  .arriba{padding-top:2px;padding-bottom:4px}
  h1{font-size:1rem}
  header{float:right}header h1{display:none}form{margin:0 48px 6px 0}
  .filtros{clear:both;gap:4px}
  #be-tema{flex:1;order:0}
  .barra{min-height:38px}
}
`;

export function buscarEjercicios({cursos,pedir,vigente,intentos,abrir,alCerrar,cursoInicial='',temaInicial='',textoInicial=''}) {
  if(document.querySelector('buscador-ejercicios') || !vigente()) return;
  const host=document.createElement('buscador-ejercicios'), raiz=host.attachShadow({mode:'open'});
  document.body.append(host);
  raiz.innerHTML=`<style>${estilo}</style><dialog aria-labelledby="be-titulo">
    <div class="arriba"><header><h1 id="be-titulo">Buscar ejercicios</h1>
      <button id="be-cerrar" type="button" aria-label="Cerrar búsqueda">×</button></header>
    <form role="search"><input id="be-query" type="search" autocapitalize="off" autocomplete="off" spellcheck="false"
      enterkeyhint="search" placeholder="Tema, número o enunciado" aria-label="Tema, número o palabras del enunciado" maxlength="160" autofocus></form>
    <div class="filtros">
      <select id="be-curso" aria-label="Materia"><option value="">Todas las materias</option>
       ${cursos.map(c=>`<option value="${esc(c.id)}">${esc(c.nombre)}</option>`).join('')}</select>
      <select id="be-tema" aria-label="Tema"></select>
      <select id="be-estado" aria-label="Estado"><option value="">Todos</option><option value="pendientes">Pendientes</option>
        <option value="hechos">Hechos</option><option value="repetidos">Repetidos</option></select>
    </div></div>
    <main>
      <div class="barra"><span role="status" id="be-cuenta"></span><button type="button" id="be-limpiar">Limpiar</button></div>
      <div class="error" role="alert"></div><div id="be-pistas"></div>
      <div id="be-lista"></div><button id="be-mas" type="button" hidden>Ver más</button>
    </main>
  </dialog>`;
  const $=q=>raiz.querySelector(q), dlg=$('dialog'), main=$('main'), campo=$('#be-query'),
    materia=$('#be-curso'), tema=$('#be-tema'), estado=$('#be-estado'), lista=$('#be-lista');
  const datos=new Map(cursos.map(c=>[c.id,{curso:c,filas:[]}]));
  let limite=25, hits=[], espera=0, viendo=false, temaPendiente=temaInicial;
  const anterior=document.body.style.overflow;
  document.body.style.overflow='hidden';
  dlg.showModal();
  const actual=()=>dlg.open && vigente();
  const cerrar=()=>dlg.close();
  const comprobar=setInterval(()=>{
    if(!vigente()){
      if(viendo) document.querySelector('revision-privada')?.shadowRoot?.querySelector('dialog')?.close();
      cerrar();
    }
  },1000);
  dlg.onclose=()=>{
    clearInterval(comprobar);clearTimeout(espera);
    datos.clear();hits=[];host.remove();document.body.style.overflow=anterior;alCerrar?.();
  };
  $('#be-cerrar').onclick=cerrar;
  dlg.oncancel=e=>{e.preventDefault();cerrar()};
  campo.value=textoInicial;
  materia.value=cursoInicial;
  function temas() {
    const previo=temaPendiente || tema.value;
    const grupos=[];
    for(const {curso,filas} of datos.values()) {
      if(!filas.length || materia.value && materia.value!==curso.id) continue;
      const unicos=new Map(filas.map(x=>[x.id,x.tema]));
      grupos.push(`<optgroup label="${esc(curso.nombre)}">${[...unicos].map(([id,t])=>
        `<option value="${esc(curso.id+':'+id)}">${esc(id)} · ${esc(t)}</option>`).join('')}</optgroup>`);
    }
    tema.innerHTML='<option value="">Todos los temas</option>'+grupos.join('');
    if(previo && Array.from(tema.options).some(o=>o.value===previo)){tema.value=previo;temaPendiente=''}
  }
  function pintar(reiniciar=true) {
    if(!actual() || viendo) return;
    if(reiniciar) {limite=25; main.scrollTop=0}
    const valores=[...datos.values()].filter(d=>!materia.value || d.curso.id===materia.value);
    const cargando=valores.some(d=>d.cargando);
    const fallas=valores.filter(d=>d.error);
    const filas=valores.flatMap(d=>d.filas);
    hits=filtrar(filas,campo.value,materia.value,tema.value,estado.value,intentos);
    const n=hits.length;
    $('#be-cuenta').textContent=cargando && !n?'Buscando…':miles(n)+(n===1?' ejercicio':' ejercicios')+(cargando?' · Cargando…':'');
    $('.error').innerHTML=fallas.map(d=>`<div>${esc(d.curso.nombre)} · ${d.filas.length?'Búsqueda por enunciado no disponible.':'No se pudo cargar el material.'}
        <button data-be-reintentar="${esc(d.curso.id)}" type="button">Reintentar</button></div>`).join('');
    const ejemplos=[];
    if(!campo.value && !materia.value && !tema.value && !estado.value) {
      for(const d of valores) {
        const x=d.filas.find(x=>x.etiqueta==='3' && !x.extra);
        if(!x) continue;
        const palabra=x.tema.split(/\s+/).find(t=>t.length>=5 && /^[a-záéíóúñ]+$/i.test(t));
        ejemplos.push(d.filas.some(y=>y.id.startsWith('D')) && palabra?palabra+' '+x.etiqueta:x.id+' '+x.etiqueta);
        if(ejemplos.length===2) break;
      }
    }
    $('#be-pistas').innerHTML=ejemplos.map(t=>`<button type="button" data-be-ejemplo="${esc(t)}">${esc(t)}</button>`).join('');
    lista.innerHTML=hits.slice(0,limite).map(({x,veces,extracto})=>
      `<button type="button" class="item" data-be-curso="${esc(x.curso)}" data-be-clave="${esc(x.clave)}">
        <span class="fila"><b>Ejercicio ${esc(x.etiqueta)}</b><span class="${veces?'':'pendiente'}">${veces>1?veces+' intentos':veces?'✓ Hecho':'Pendiente'}</span></span>
        <span>${esc(x.id)} · ${esc(x.tema)}</span>
        <small>${esc(x.nombre)} · ${esc(x.fuente)} · pág. ${esc(x.pagina)}${x.extra?' · Opcional':''}</small>
        ${fragmento(x,extracto)}</button>`).join('') || (cargando?'':'<p class="nota">Prueba con el número de ejercicio o con menos palabras. También puedes cambiar el tema o la materia.</p>');
    $('#be-mas').hidden=n<=limite;
  }
  async function cargar(d) {
    if(d.cargando || !actual()) return;
    d.cargando=true;d.error=false;
    const id=d.curso.id;
    try {
      if(!d.libro) {
        const libro=decodificar(await pedir(id,'indice'));
        if(!actual()) return;
        d.filas=catalogo(d.curso,libro);d.libro=libro;
        temas();pintar(false);
      }
      const textos=decodificar(await pedir(id,'buscador1'));
      if(actual()) adjuntarTextos(d.filas,textos);
    } catch { d.error=true }
    finally {d.cargando=false;pintar(false)}
  }
  dlg.onclick=async e=>{
    const b=e.target.closest('button');
    if(!b || !actual() || viendo) return;
    const {beCurso:id,beClave:k,beEjemplo,beReintentar}=b.dataset;
    if(beEjemplo) {campo.value=beEjemplo;pintar();campo.focus();return}
    if(beReintentar) {cargar(datos.get(beReintentar));pintar(false);return}
    if(!id || !k) return;
    viendo=true;
    const posicion=main.scrollTop;
    const volver=()=>{
      viendo=false;
      if(!actual()) return;
      pintar(false);
      main.scrollTop=posicion;
      const item=Array.from(lista.children).find(el=>el.dataset.beCurso===id && el.dataset.beClave===k);
      (item || campo).focus({preventScroll:true});
    };
    try {
      const ok=await abrir(id,k,datos.get(id).libro,volver);
      if(!ok) volver();
    } catch {volver();$('.error').textContent='No se pudo abrir el ejercicio. Inténtalo otra vez.'}
  };
  campo.oninput=()=>{clearTimeout(espera);espera=setTimeout(pintar,70)};
  $('form').onsubmit=e=>{e.preventDefault();clearTimeout(espera);pintar();if(hits.length===1)lista.firstElementChild.click();else campo.blur()};
  materia.onchange=()=>{temaPendiente='';tema.value='';temas();pintar()};
  tema.onchange=estado.onchange=()=>{temaPendiente='';pintar()};
  $('#be-limpiar').onclick=()=>{
    campo.value=materia.value=estado.value=tema.value=temaPendiente='';
    temas();pintar();campo.focus();
  };
  $('#be-mas').onclick=()=>{
    const i=limite;limite+=25;pintar(false);
    lista.children[i]?.focus({preventScroll:true});
  };
  temas();for(const d of datos.values()) cargar(d);pintar();
}
