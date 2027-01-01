// Páginas físicas de la edición en español de 2012. El PDF no tiene marcadores.
const indice = [
  ['Inicio', [
    [1, 'Portada'], [5, 'Título'], [6, 'Créditos'], [7, 'Dedicatoria'],
    [9, 'Índice del libro'], [11, 'Prólogo'], [15, 'Introducción']
  ]],
  ['Primera parte', [
    [27, 'La ciencia de tu ser'], [29, '1. Tu yo cuántico'], [66, '2. Ve más allá del entorno'],
    [81, '3. Ve más allá del cuerpo'], [115, '4. Ve más allá del tiempo'],
    [127, '5. Supervivencia frente a creación']
  ]],
  ['Segunda parte', [
    [151, 'Tu cerebro y la meditación'], [153, '6. Los tres cerebros'],
    [177, '7. El vacío'], [205, '8. La meditación y las ondas de tu futuro']
  ]],
  ['Tercera parte', [
    [247, 'Avanza hacia tu nuevo destino'], [249, '9. El proceso meditativo'],
    [252, 'Programa de cuatro semanas'],
    [260, '10. Semana 1 · Abre la puerta a tu estado creativo'], [261, 'Paso 1 · Inducción'],
    [266, '11. Semana 2 · Paso 2 · Reconoce'], [269, 'Identifica una emoción'],
    [270, 'Observa las sensaciones del cuerpo'], [271, 'Define el estado mental'],
    [273, 'Paso 3 · Admite y declara'], [279, 'Paso 4 · Entrégate'],
    [286, '12. Semana 3 · Paso 5 · Observa y recuerda'], [288, 'Identifica pensamientos automáticos'],
    [290, 'Identifica conductas'], [292, 'Paso 6 · Redirige'],
    [298, '13. Semana 4 · Paso 7 · Crea y repasa'], [302, 'Elige cómo pensar, actuar y sentirte'],
    [316, '14. Demuéstralo y sé transparente'], [320, 'Revisión del día']
  ]],
  ['Cierre y ejercicios guiados', [
    [327, 'Epílogo'], [333, 'Apéndice A · Partes del cuerpo'], [335, 'Apéndice B · Agua ascendiendo'],
    [337, 'Apéndice C · Meditación guiada'], [343, 'Notas'], [349, 'Agradecimientos']
  ]]
];

const interfaz = `
<style>
  #lib-lectura { min-width:0; container-type:inline-size; }
  #lib-lectura .ll-fila, #lib-lectura .ll-grupo { display:flex; align-items:center; gap:4px; }
  #lib-lectura .ll-fila { justify-content:space-between; margin:0 0 8px; gap:8px; flex-wrap:wrap; }
  #lib-lectura .ll-grupo { gap:1px; background:var(--lib-soft,var(--line)); border-radius:12px; }
  #lib-lectura :is(input,select,button) {
    color:var(--text); font:inherit; line-height:1.2; padding:0; border:0; margin:0;
    min-width:0; min-height:42px; background:none; border-radius:11px; box-sizing:border-box;
  }
  #lib-lectura button { min-width:40px; font-size:1.14rem; font-weight:600; cursor:pointer; }
  #lib-lectura button:disabled { opacity:.35; cursor:default; }
  #lib-lectura button:is([aria-pressed=true],:active):enabled { background:var(--text); color:var(--bg); }
  #lib-lectura .ll-modo { padding:0 10px; font-size:.88rem; }
  #lib-lectura .ll-menu {
    position:relative; display:flex; align-items:center; gap:7px; flex:1;
    margin:0; min-height:42px; min-width:0; font-size:.9rem; color:var(--text); cursor:pointer;
  }
  #lib-lectura .ll-menu span { flex:1; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
  #lib-lectura .ll-menu b::after { content:'⌄'; margin-left:4px; }
  #lib-lectura .ll-menu select { position:absolute; inset:0; width:100%; height:100%; opacity:0; cursor:pointer; font-size:16px; }
  #lib-lectura .ll-menu:focus-within, #lib-lectura :focus-visible { outline:2px solid var(--text); outline-offset:2px; }
  #lib-lectura #ll-pagina {
    width:44px; min-height:36px; text-align:center; font-size:16px; font-weight:650;
    background:var(--bg); border:1px solid var(--line); border-radius:9px;
  }
  #lib-lectura .ll-total { padding-inline:3px; font-size:.86rem; white-space:nowrap; }
  #lib-lectura #ll-escala { min-width:48px; font-size:.83rem; }
  #lib-lectura #ll-hoja {
    overflow:auto; overscroll-behavior-x:contain; max-height:68vh; max-height:68dvh;
    border:1px solid var(--line); border-radius:12px; scrollbar-width:thin;
  }
  #lib-lectura #ll-hoja:empty { border-color:transparent; }
  #lib-lectura #ll-hoja canvas { display:block; max-width:none; height:auto; }
  #lib-lectura #ll-hoja article { padding:1em; max-width:40em; margin:auto; line-height:1.65; overflow-wrap:anywhere; }
  #lib-lectura article p { margin:0; }
  #lib-lectura article p+p { margin-top:.8em; }
  #lib-lectura #ll-estado { margin:4px 0; font-size:.86rem; }
  #lib-lectura #ll-estado:empty { margin:0; }
  @container (max-width:340px) {
    #lib-lectura #ll-escala { display:none; }
    #lib-lectura .ll-menu span { display:none; }
  }
</style>
<div class="ll-fila">
  <label class="ll-menu">
    <b>Índice</b><span id="ll-titulo"></span>
    <select id="ll-indice" aria-label="Índice del libro"><option value="" disabled>Ir a una sección</option></select>
  </label>
  <div class="ll-grupo" role="group" aria-label="Formato de lectura">
    <button type="button" class="ll-modo" id="ll-pdf">PDF</button>
    <button type="button" class="ll-modo" id="ll-texto">Texto</button>
  </div>
</div>
<div class="ll-fila">
  <div class="ll-grupo" role="group" aria-label="Páginas">
    <button type="button" id="ll-prev" aria-label="Página anterior">‹</button>
    <input id="ll-pagina" type="text" inputmode="numeric" enterkeyhint="go" maxlength="3" aria-label="Ir a la página">
    <span class="ll-total">/ <span id="ll-total">…</span></span>
    <button type="button" id="ll-next" aria-label="Página siguiente">›</button>
  </div>
  <div class="ll-grupo" role="group" aria-label="Tamaño de lectura">
    <button type="button" id="ll-menos" aria-label="Reducir tamaño">−</button>
    <button type="button" id="ll-escala" title="Restablecer tamaño" aria-label="Restablecer tamaño">100 %</button>
    <button type="button" id="ll-mas" aria-label="Aumentar tamaño">+</button>
  </div>
</div>
<div id="ll-estado" role="status"></div>
<div id="ll-hoja" tabindex="0" role="region" aria-label="Página del libro"></div>`;

// El texto del PDF puede incluir palabras partidas entre líneas. PDF.js omite
// los guiones opcionales al extraer el texto, pero los conserva en los glifos.
async function textoFluido(pagina, OPS) {
  const { items } = await pagina.getTextContent();
  const lineas = [];
  let linea = '', y;
  for (const item of items) {
    if (!('str' in item)) continue;
    // Un marcador de fin vacío puede tener las coordenadas de la línea siguiente.
    if (!linea.trim() && item.str.trim()) y = item.transform[5];
    linea += item.str;
    if (item.hasEOL && linea.trim()) {
      lineas.push({ texto:linea.trim(), y });
      linea = '';
    }
  }
  if (linea.trim()) lineas.push({ texto:linea.trim(), y });
  if (!lineas.length) return null;
  const { fnArray, argsArray } = await pagina.getOperatorList();
  const cortes = new Set();
  const largo = s => s.normalize('NFKC').replace(/\s|\u00ad/g, '').length;
  let posicion = 0;
  for (let i = 0; i < fnArray.length; i++) {
    if (fnArray[i] !== OPS.showText) continue;
    for (const glifo of argsArray[i][0]) {
      if (!glifo?.unicode) continue;
      if (glifo.unicode === '\u00ad') cortes.add(posicion);
      posicion += largo(glifo.unicode);
    }
  }
  const articulo = document.createElement('article');
  let parrafo, anterior, fin = 0;
  for (const actual of lineas) {
    const texto = actual.texto;
    if (!parrafo || anterior.y - actual.y > 21 || /^[•●]/.test(texto)) {
      parrafo = document.createElement('p');
      articulo.append(parrafo);
    } else if (/[-\u00ad]$/.test(anterior.texto)) {
      parrafo.textContent = parrafo.textContent.slice(0,-1);
    } else if (!cortes.has(fin)) parrafo.append(' ');
    parrafo.append(texto);
    anterior = actual;
    fin += largo(texto);
  }
  return articulo;
}

export function crearLector(host, { clave, aviso }) {
  const q = id => host.querySelector('#ll-' + id);
  const niveles = [1, 1.25, 1.5, 1.75, 2];
  let sesion, render, observador, activo = false, revision = 0;
  let numero = 1, zoom = 0, texto = false, ancho = 0;
  const vigente = id => activo && id === revision;
  const recordar = () => {
    try {
      const n = Number(localStorage.getItem(clave));
      if (Number.isInteger(n) && n >= 1 && n <= sesion.doc.numPages) return n;
    } catch {}
    return numero;
  };

  function controles() {
    const total = sesion?.doc?.numPages;
    q('pagina').value = numero;
    q('pagina').disabled = !total;
    q('prev').disabled = !total || numero <= 1;
    q('next').disabled = !total || numero >= total;
    q('menos').disabled = !total || zoom === 0;
    q('mas').disabled = !total || zoom === niveles.length - 1;
    q('escala').textContent = Math.round(niveles[zoom] * 100) + ' %';
    q('pdf').setAttribute('aria-pressed', String(!texto));
    q('texto').setAttribute('aria-pressed', String(texto));
    q('total').textContent = total || '…';
    q('indice').disabled = !total;
    q('indice').value = '';
    for (const [,grupo] of indice) {
      for (const [pagina,titulo] of grupo) if (pagina <= numero) q('titulo').textContent = titulo;
    }
  }

  function montar() {
    host.innerHTML = interfaz;
    const menu = q('indice');
    for (const [titulo, secciones] of indice) {
      const grupo = document.createElement('optgroup');
      grupo.label = titulo;
      for (const [pagina, nombre] of secciones) grupo.append(new Option(`${pagina} · ${nombre}`, pagina));
      menu.append(grupo);
    }
    menu.onchange = () => mostrar(menu.value);
    const campo = q('pagina');
    campo.onfocus = () => campo.select();
    campo.onchange = () => mostrar(campo.value || numero);
    campo.onkeydown = e => {
      if (e.key === 'Enter') { e.preventDefault(); campo.blur(); }
      if (e.key === 'Escape') { campo.value = numero; campo.blur(); }
    };
    q('prev').onclick = () => mostrar(numero - 1);
    q('next').onclick = () => mostrar(numero + 1);
    q('hoja').onkeydown = e => {
      if (zoom && !texto || e.altKey || e.metaKey || e.ctrlKey) return;
      if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') {
        e.preventDefault();
        mostrar(numero + (e.key === 'ArrowLeft' ? -1 : 1));
      }
    };
    q('mas').onclick = () => { zoom++; mostrar(numero, true); };
    q('menos').onclick = () => { zoom--; mostrar(numero, true); };
    q('escala').onclick = () => { zoom = 0; mostrar(numero, true); };
    q('pdf').onclick = () => { texto = false; mostrar(numero); };
    q('texto').onclick = () => { texto = true; mostrar(numero); };
    observador = new ResizeObserver(() => {
      const nuevo = q('hoja')?.offsetWidth;
      if (activo && sesion?.doc && nuevo && nuevo !== ancho && !texto) mostrar(numero, true);
    });
  }

  function cancelar() {
    revision++;
    render?.cancel();
    render = null;
  }

  async function mostrar(n, conservar = false) {
    if (!activo || !sesion?.doc) return false;
    const {doc, OPS} = sesion;
    n = Number(n);
    if (!Number.isInteger(n) || n < 1 || n > doc.numPages) {
      q('pagina').value = numero;
      aviso(`Elige una página entre 1 y ${doc.numPages}.`);
      return false;
    }
    cancelar();
    const id = revision, hoja = q('hoja'), estado = q('estado');
    const y = hoja.scrollTop / (hoja.scrollHeight || 1);
    const x = hoja.scrollLeft / (hoja.scrollWidth || 1);
    numero = n;
    controles();
    hoja.setAttribute('aria-busy', 'true');
    estado.textContent = '';
    if (!conservar) hoja.replaceChildren();
    ancho = hoja.offsetWidth;
    try {
      const pagina = await doc.getPage(numero);
      if (!vigente(id)) return false;
      let cuerpo = texto ? await textoFluido(pagina, OPS) : null;
      if (!vigente(id)) return false;
      const factor = niveles[zoom];
      if (cuerpo) {
        cuerpo.style.fontSize = (1.1 * factor) + 'rem';
      } else {
        if (texto) estado.textContent = 'Esta página se muestra en el formato original.';
        const base = pagina.getViewport({scale:1});
        const anchoCss = (ancho || 360) * factor;
        const escala = Math.min(anchoCss / base.width * Math.max(1.5, window.devicePixelRatio || 1),
          Math.sqrt(6000000 / (base.width * base.height)));
        const viewport = pagina.getViewport({scale:escala});
        cuerpo = document.createElement('canvas');
        cuerpo.width = Math.ceil(viewport.width);
        cuerpo.height = Math.ceil(viewport.height);
        cuerpo.style.width = factor * 100 + '%';
        cuerpo.setAttribute('aria-label', `Página ${numero}. Usa Texto para leer el contenido.`);
        render = pagina.render({canvasContext:cuerpo.getContext('2d'), viewport});
        await render.promise;
        if (!vigente(id)) return false;
        render = null;
      }
      hoja.replaceChildren(cuerpo);
      hoja.setAttribute('aria-label', `Página ${numero} de ${doc.numPages}`);
      hoja.scrollTop = conservar ? y * hoja.scrollHeight : 0;
      hoja.scrollLeft = conservar ? x * hoja.scrollWidth : 0;
      pagina.cleanup();
      try { localStorage.setItem(clave,String(numero)); } catch {}
      return true;
    } catch {
      if (vigente(id)) {
        render = null;
        estado.textContent = 'No se pudo mostrar esta página. Prueba con el otro formato.';
        aviso(estado.textContent);
      }
      return false;
    } finally {
      if (vigente(id)) hoja.removeAttribute('aria-busy');
    }
  }

  async function cargar(actual) {
    const [pdf, datos] = await Promise.all([import('./vendor/pdfjs/pdf.min.mjs'), actual.blob.arrayBuffer()]);
    if (sesion !== actual) return;
    pdf.GlobalWorkerOptions.workerSrc = new URL('./vendor/pdfjs/pdf.worker.min.mjs', import.meta.url).href;
    actual.OPS = pdf.OPS;
    actual.tarea = pdf.getDocument({data:datos, useWasm:false, isEvalSupported:false});
    actual.doc = await actual.tarea.promise;
  }

  async function abrir(blob, pagina) {
    if (sesion && sesion.blob !== blob) cerrar();
    if (!sesion) {
      montar();
      sesion = {blob};
      sesion.carga = cargar(sesion);
    }
    cancelar();
    const id = revision;
    activo = true;
    controles();
    q('estado').textContent = 'Abriendo el libro…';
    try {
      await sesion.carga;
      if (!vigente(id)) return false;
      observador.observe(host);
      return mostrar(pagina ?? recordar());
    } catch {
      if (vigente(id)) {
        cerrar();
        aviso('No se pudo abrir el libro. Comprueba el archivo e inténtalo de nuevo.');
      }
      return false;
    }
  }

  function pausar() {
    activo = false;
    cancelar();
    observador?.disconnect();
  }

  function cerrar() {
    pausar();
    sesion?.tarea?.destroy().catch(() => {});
    sesion = null;
    observador = null;
    numero = 1;
    zoom = ancho = 0;
    texto = false;
    host.replaceChildren();
  }

  return { abrir, pausar, cerrar };
}
