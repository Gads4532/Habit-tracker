// Deja de ser tú · material de trabajo de la app. La edición de 352 páginas la aporta el lector.
const PDF_SHA = '082b394b66c8927dc390a36fe4d04eaf012c262124db683df3a2bb06723c07e2';
const PDF_SIZE = 5930144;
const semanas = [
  ['Preparar la atención', [
    [261, 'Inducción', 'Elige un lugar tranquilo. Recorre las sensaciones del cuerpo y vuelve a la respiración cuando te distraigas.']
  ]],
  ['Reconocer el patrón', [
    [266, 'Reconocer', 'Nombra una emoción reciente. Identifica dónde apareció en el cuerpo y qué pensamiento la acompañó.'],
    [273, 'Admitir y declarar', 'Describe sin juzgarte cómo reaccionaste. Pon en palabras qué parte te gustaría cambiar.'],
    [279, 'Soltar', 'Separa lo que depende de ti de lo que no controlas. Decide qué puedes dejar de intentar resolver ahora.']
  ]],
  ['Interrumpir la reacción', [
    [286, 'Observar y recordar', 'Recuerda una situación concreta. Distingue el hecho, lo que pensaste y lo que acabaste haciendo.'],
    [292, 'Redirigir', 'Elige una señal que te ayude a hacer una pausa antes de repetir la respuesta de siempre.']
  ]],
  ['Practicar otra respuesta', [
    [298, 'Crear y repasar', 'Imagina la misma situación con una respuesta diferente. Ensaya una frase y una acción que puedas probar hoy.']
  ]]
];
const campos = [
  ['motivo','Situación o detonante','¿Qué pasó justo antes?',293],
  ['sentimiento','Emoción','¿Qué sentiste?',269],
  ['cuerpo','Señal corporal','Por ejemplo, tensión en la mandíbula',270],
  ['pensamiento','Pensamiento automático','¿Qué te dijiste?',288],
  ['conducta','Reacción habitual','¿Qué hiciste o evitaste?',290],
  ['pausa','Señal para hacer una pausa','Al notar tensión, me detengo',292],
  ['alternativa','Pensamiento alternativo','¿Qué otra interpretación es posible?',302],
  ['accion','Qué voy a hacer','Un paso concreto que pueda probar hoy',302],
  ['revision','Qué funcionó y qué ajustaría','¿Qué sucedió al intentarlo?',320],
  ['solucion','Solución final','Puedes completarla más adelante',320]
];
const basicos = ['motivo','sentimiento','accion','solucion'];
const normal = s => s.normalize('NFD').replace(/\p{M}/gu,'').toLowerCase();
const extractores = [
  ['pensamiento', /^(?:(?:pens[eé]|cre[ií]|me dije|imagin[eé])(?:\s+|:\s*)|pensamiento(?: autom[aá]tico)?\s*:\s*)(?:que\s+)?(.+)/i],
  ['motivo', /^(?:(?:porque|por qu[eé]|a ra[ií]z de)\s+|(?:situaci[oó]n|detonante|motivo)\s*:\s*)(.+)/i],
  ['cuerpo', /^(?:cuerpo|señal corporal|sensaci[oó]n)\s*:\s*(.+)/i],
  ['conducta', /^(?:reacci[oó]n|conducta)\s*:\s*(.+)/i],
  ['sentimiento', /^emoci[oó]n\s*:\s*(.+)/i],
  ['cuerpo', /(?:pecho|garganta|est[oó]mago|mand[ií]bula|hombros|palpitaciones|sudor|nudo|tensi[oó]n|temblor|coraz[oó]n|respiraci[oó]n)/i],
  ['sentimiento', /^(?:me sent[ií]|me siento|sent[ií]|siento)\s+(.+)/i],
  ['motivo', /^(?:cuando\s|al\s|despu[eé]s de\s)/i],
  ['sentimiento', /\b(?:miedo|tristeza|enojo|rabia|ansiedad|culpa|verg[uü]enza|alegr[ií]a|calma|frustraci[oó]n|ilusi[oó]n|decepci[oó]n|triste|nervios[oa]|feliz|enojad[oa]|ansios[oa]|frustrad[oa])\b/i],
  ['conducta', /^(?:cerr[eé]|dej[eé]|evit[eé]|apla[cz][eé]|pospuse|grit[eé]|respond[ií]|contest[eé]|discut[ií]|ignor[eé]|me (?:fui|call[eé]|aisl[eé]|qued[eé]|distraje)|no (?:hice|dije|contest[eé]|habl[eé]|respond[ií])|termin[eé]|empec[eé]|abr[ií]|llor[eé]|revis[eé]|mir[eé])(?=\s|$)/iu]
];
// Solo propone fragmentos de la narración. Nunca inventa una emoción o un resultado.
export function identificar(relato) {
  const encontrados = {};
  const partes = relato.split(/[\n.!?;,]+| +(?:y|pero) +(?=(?:me |pens[eé]|sent[ií]|siento|not[eé]|tengo|cre[ií]|decid[ií]|grit[eé]|cerr[eé]|dej[eé]|evit[eé]|termin[eé]|respond[ií]|no |mir[eé]))| +(?=(?:porque|cuando|me sent[ií]|me siento|(?<!me )sent[ií]|pens[eé]|me dije) )/i);
  for (const parte of partes) {
    const t = parte.trim();
    if (!t) continue;
    for (const [k,regla] of extractores) {
      const m = t.match(regla);
      if (!m) continue;
      encontrados[k] ||= (m[1] || t).replace(/^[^:]{1,25}:\s*/,'').trim();
      break;
    }
  }
  return encontrados;
}
const propuestas = [
  [/pospus|dej[eoa] para|procrastin|apla[cz]|distraj|movil|redes sociales|celular/, 'Cuando vaya a distraerme, cierro la aplicación.', 'Puedo empezar por una parte pequeña.', 'Pongo el móvil fuera de alcance y dedico dos minutos al primer paso.'],
  [/enoj|ira\b|rabia|discu|grit|enfad|molest|conflicto/, 'Antes de responder, hago una pausa.', 'Puedo preguntar qué quiso decir antes de asumirlo.', 'Pido un momento y vuelvo para explicar lo que necesito sin acusar.'],
  [/triste|soledad|desanim|perdida|aisl/, 'Al notar que me aíslo, nombro lo que siento.', 'Puedo pedir compañía sin tener que resolverlo todo hoy.', 'Escribo a alguien de confianza para hablar unos minutos.'],
  [/ansied|ansios|miedo|nervi|preocup|agobi|estres|frustra/, 'Cuando note la primera señal, me detengo un momento.', 'Distingo lo que sé de lo que estoy anticipando.', 'Anoto una cosa que sí puedo controlar y doy el primer paso.'],
  [/alegr|feliz|calma|orgull|gratitud/, 'Cuando me sienta así, me detengo para notarlo.', 'Puedo repetir las condiciones que me ayudaron.', 'Anoto qué funcionó y elijo cuándo volver a hacerlo.'],
  [/.*/, 'Al reconocer el patrón, espero unos segundos antes de actuar.', 'Puedo elegir otra forma de responder.', 'Escribo dos opciones y pruebo la que tenga un primer paso más sencillo.']
];
async function archivo(clave, operacion, blob) {
  const db = await new Promise((resolve,reject) => {
    const r = indexedDB.open('habitos-lecturas',1);
    r.onupgradeneeded = () => r.result.createObjectStore('pdf');
    r.onsuccess = () => resolve(r.result);
    r.onerror = () => reject(r.error);
  });
  try {
    return await new Promise((resolve,reject) => {
      const tx = db.transaction('pdf', operacion === 'get' ? 'readonly' : 'readwrite');
      const store = tx.objectStore('pdf');
      const peticion = operacion === 'put' ? store.put(blob,clave) : store[operacion](clave);
      tx.oncomplete = () => resolve(peticion.result);
      tx.onabort = () => reject(tx.error);
    });
  } finally { db.close(); }
}
const estilos = `
#view-libro {
  --lib-dim:color-mix(in srgb,var(--text) 69%,var(--bg));
  --lib-line:color-mix(in srgb,var(--text) 16%,var(--bg));
  --lib-soft:color-mix(in srgb,var(--text) 5%,var(--bg));
  --lib-tinta:color-mix(in srgb,#42998b 54%,var(--text));
  --lib-suave:color-mix(in srgb,#42998b 10%,var(--bg));
  overflow-wrap:anywhere; line-height:1.45; padding-bottom:75px;
}
#view-libro :is(p,h2,h3,h4) { margin:0; letter-spacing:normal; text-transform:none; }
#view-libro h2 { font-size:1.26rem; color:inherit; letter-spacing:-.025em; font-weight:690; line-height:1.24; }
#view-libro label { font:inherit; color:inherit; margin:0; }
#lib-form h2 { margin-bottom:6px; }
#lib-progreso { scroll-margin-top:24px; }
#view-libro h3 { font-size:1rem; color:inherit; line-height:1.35; }
#view-libro :where(button,select,input) { min-height:44px; }
#view-libro :focus-visible { outline:2px solid var(--lib-tinta); outline-offset:2px; }
#view-libro :is(textarea, select) { width:100%; max-width:100%; min-width:0; color:inherit; background:var(--bg); font:inherit; font-size:max(1rem,16px); padding:10px 12px; border-radius:12px; border:1px solid var(--lib-line); }
#view-libro textarea { display:block; resize:vertical; min-height:48px; max-height:35vh; field-sizing:content; scroll-margin:88px; }
#view-libro textarea::placeholder { color:var(--lib-dim); }
#view-libro :is(.lib-dim,small) { color:var(--lib-dim); font-size:.88rem; }
#view-libro .lib-btn { background:var(--text); color:var(--bg); font-size:1rem; font-weight:640; border-radius:14px; width:100%; min-height:48px; padding:11px; line-height:1.28; }
#view-libro .lib-link { text-decoration:underline; text-underline-offset:3px; padding:4px 0; font-size:.9rem; color:var(--lib-tinta); font-weight:590; }
#view-libro .lib-linea { display:flex; gap:10px; flex-wrap:wrap; align-items:center; justify-content:space-between; }
#lib-tabs { display:grid; grid-template-columns:repeat(3,1fr); gap:3px; border-radius:16px; padding:4px; background:var(--lib-soft); margin:12px 0 20px; }
#lib-tabs button { display:flex; align-items:center; justify-content:center; gap:7px; font-weight:640; font-size:.94rem; line-height:1.2; min-width:0; border-radius:12px; padding:6px; }
#lib-tabs button[aria-pressed=true] { background:var(--text); color:var(--bg); }
#lib-tabs svg { flex:none; width:19px; height:19px; }
#lib-relato { min-height:108px !important; margin:14px 0 10px; }
#lib-abrir-emo, #lib-limpiar { width:100%; color:var(--lib-tinta); font-weight:600; }
#lib-ficha { margin-top:18px; }
.lib-lado { min-width:0; }
.lib-grupo { padding-top:15px; margin-top:16px; border-top:1px solid var(--lib-line); }
#view-libro .lib-grupo h3 { display:flex; align-items:center; gap:9px; margin-bottom:8px; font-size:1.08rem; }
.lib-grupo h3 span { font-size:.84rem; width:26px; height:26px; border-radius:50%; display:grid; place-items:center; color:var(--lib-tinta); background:var(--lib-suave); }
.lib-campo { display:flex; align-items:center; gap:10px; justify-content:space-between; }
.lib-campo label { font-weight:570; font-size:.97rem; }
#view-libro .lib-pag { color:var(--lib-tinta); min-width:54px; flex:none; font-size:.86rem; text-decoration:underline; text-underline-offset:3px; }
#view-libro :is(.lib-idea,.lib-guia) { background:var(--lib-suave); padding:15px 16px; border-radius:15px; margin:10px 0; }
#view-libro .lib-idea p { margin:6px 0; }
#view-libro .lib-idea button { padding:8px 14px; background:var(--bg); font-size:.9rem; font-weight:600; border-radius:12px; }
#view-libro .lib-idea p,#lib-detalle dd { white-space:pre-wrap; }
#view-libro #lib-guardar { margin-top:16px; }
#view-libro .lib-estado { display:inline-flex; border-radius:8px; padding:4px 9px; font-size:.8rem; color:var(--lib-tinta); background:var(--lib-suave); font-weight:600; }
#lib-previos { margin-top:24px; min-width:0; }
#lib-previos h3 { margin-bottom:10px; }
#view-libro .lib-fila { width:100%; display:grid; text-align:left; padding:12px 0; gap:4px; border-bottom:1px solid var(--lib-line); }
#view-libro .lib-fila b { white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
#lib-detalle dl { margin:0; }
#lib-detalle dt { color:var(--lib-dim); font-size:.85rem; margin-top:12px; }
#lib-detalle dd { margin:0; }
#lib-detalle .lib-btn { margin-top:12px; }
#view-libro .lib-error:not(:empty) { color:color-mix(in srgb,var(--red) 74%,var(--text)); margin:10px 0; }
#lib-guia { max-width:680px; margin:auto; }
#lib-guia progress { width:100%; height:10px; accent-color:var(--lib-tinta); }
#lib-guia section { margin:18px 0; border-bottom:1px solid var(--lib-line); padding-bottom:12px; }
#lib-guia label { display:flex; gap:10px; align-items:center; font-weight:600; cursor:pointer; }
#lib-guia input { width:21px; height:21px; accent-color:var(--lib-tinta); margin:0; }
#lib-guia p { color:var(--lib-dim); }
#lib-guia .lib-accion { padding-left:31px; margin-bottom:10px; font-size:.93rem; }
#lib-archivo { max-width:580px; margin:auto; text-align:center; }
#lib-archivo .lib-btn { margin:18px 0 12px; }
#lib-archivo .lib-portada { width:126px; aspect-ratio: .76; margin:30px auto; background:linear-gradient(130deg,#234e51,#153133); border-radius:3px 10px 10px 3px; color:#fff6dc; box-shadow:0 11px 16px #0002,inset 5px 0 0 #0002; padding:20px 16px; text-align:left; line-height:1.05; font:600 1.35rem/1.05 Georgia,serif; }
#view-libro .lib-portada span { display:block; border-bottom:1px solid #a8c6b2; font:500 .72rem/1.4 var(--font); padding-bottom:8px; margin-bottom:10px; }
@media(min-width:760px){
  #lib-soluciones { display:grid; grid-template-columns:minmax(0,1.4fr) minmax(0,1fr); gap:34px; }
  #lib-previos { padding-left:28px; border-left:1px solid var(--lib-line); margin-top:0; }
}
@media(max-width:510px){
  #lib-tabs button { flex-direction:column; gap:4px; font-size:.84rem; }
  #lib-tabs { margin-bottom:16px; }
}
`;

export function montarLibro(host, app) {
  const {clave,esc,arriba} = app;
  const q = selector => host.querySelector(selector);
  const botones = [
    ['soluciones','Soluciones','<path d="M9 18h6m-5 3h4m-5-6c0-2-4-3-4-7a7 7 0 1 1 14 0c0 4-4 5-4 7z"/>'],
    ['guia','4 semanas','<rect x="3" y="5" width="18" height="16" rx="3"/><path d="M7 3v4m10-4v4M3 10h18m-13 5 3 3 5-5"/>'],
    ['pdf','Leer libro','<path d="M12 6Q8 3 2 5v14q6-2 10 1 4-3 10-1V5Q16 3 12 6v14"/>']
  ];
  const enlace = p => `<button class="lib-pag" type="button" data-lib-pag="${p}" aria-label="Leer página ${p}">Pág. ${p}</button>`;
  const entrada = ([k,t,ej,p]) => `<div class="lib-campo"><label for="lib-${k}">${t}</label>${enlace(p)}</div>
    <textarea id="lib-${k}" rows="1" maxlength="8000" placeholder="${ej}"></textarea>`;
  const camposDe = (i,t,desde,hasta) => `<section class="lib-grupo"><h3><span>${i}</span> ${t}</h3>${campos.slice(desde,hasta).map(entrada).join('')}</section>`;
  host.innerHTML = `<style>${estilos}</style>
    <div class="lib-linea"><span class="lib-dim">Joe Dispenza · 352 páginas</span><button id="lib-volver" class="lib-link" hidden>Volver a Emociones</button></div>
    <div id="lib-tabs" role="group" aria-label="Deja de ser tú">${botones.map(([k,t,icono]) => `<button data-lib-vista="${k}" aria-controls="lib-${k}" aria-pressed="${k==='soluciones'}"><svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">${icono}</svg>${t}</button>`).join('')}</div>
    <div id="lib-soluciones">
      <div class="lib-lado">
        <form id="lib-form" autocomplete="off">
          <div class="lib-linea"><h2><label for="lib-relato">¿Qué te pasó?</label></h2><button type="button" id="lib-nueva" class="lib-link" hidden>Otra situación</button></div>
          <p class="lib-dim" id="lib-origen">Cuéntalo con tus palabras o parte de un registro de Emociones.</p>
          <textarea id="lib-relato" rows="3" maxlength="8000" placeholder="Cuando vi mi nota, sentí miedo. Pensé que no podría mejorar y cerré el libro."></textarea>
          <button id="lib-identificar" type="button" class="lib-btn">Identificar elementos</button>
          <button id="lib-abrir-emo" type="button">Usar una emoción guardada</button>
          <div id="lib-elegir" hidden><label for="lib-registro">Elegir un registro de Emociones</label><select id="lib-registro"></select></div>
          <div id="lib-ficha" hidden>
            <p class="lib-dim" role="status" id="lib-progreso" tabindex="-1"></p>
            ${camposDe(1,'Identifica el patrón',0,5)}
            <div class="lib-idea"><h3>Una respuesta para probar</h3><p id="lib-sugerencia"></p>
              <button type="button" id="lib-aplicar">Completar los campos vacíos</button></div>
            ${camposDe(2,'Elige otra respuesta',5,8)}
            <div id="lib-plan" class="lib-idea" hidden><h3>Mi plan</h3><p></p></div>
            ${camposDe(3,'Revisa el resultado',8)}
            <p class="lib-dim">Puedes volver después para completar la solución.</p>
            <p class="lib-error" role="alert" id="lib-error"></p>
            <button type="submit" id="lib-guardar" class="lib-btn">Guardar en Emociones</button>
            <button type="button" id="lib-limpiar">Cancelar</button>
          </div>
        </form>
        <div id="lib-detalle" hidden></div>
      </div>
      <aside id="lib-previos">
        <h3>Mis soluciones</h3>
        <div id="lib-lista"></div>
        <div class="lib-guia"><strong>Del libro a la práctica</strong>
          <p class="lib-dim">Observa qué se repite, ensaya otra respuesta y anota cómo te fue.</p>
          <button id="lib-ir-guia" class="lib-link">Ver las 4 semanas</button>
        </div>
        <p class="lib-dim">La app identifica frases en este dispositivo. Al guardar, la ficha queda en Emociones y se sincroniza si tienes cuenta. Tú decides qué enviar a Notion.</p>
      </aside>
    </div>
    <div id="lib-guia" hidden>
      <div class="lib-linea"><h2>Práctica en cuatro semanas</h2><span id="lib-cuenta" class="lib-estado"></span></div>
      <progress max="7" id="lib-avance" aria-label="Pasos practicados"></progress>
      <p>Marca lo que ya practicaste. Puedes volver a cada paso y abrir su página en el libro.</p>
      ${semanas.map(([nombre,pasos],i) => `<section><h3>Semana ${i+1} · ${nombre}</h3>
        ${pasos.map(([pagina,t,nota]) => `<div class="lib-linea"><label><input type="checkbox" data-lib-paso="${pagina}">${t}</label>${enlace(pagina)}</div>
          <p class="lib-accion">${nota}</p>`).join('')}</section>`).join('')}
      <div class="lib-linea"><h3>Revisar el día</h3>${enlace(320)}</div>
      <div class="lib-linea"><h3>Meditación guiada</h3>${enlace(337)}</div>
      <button id="lib-meditar" class="lib-link">Abrir rutina de meditación</button>
      <button id="lib-practicar" class="lib-btn">Trabajar una situación</button>
      <p class="lib-dim">Guía de reflexión inspirada en el libro. La práctica se guarda en este dispositivo.</p>
    </div>
    <div id="lib-pdf" hidden>
      <div id="lib-archivo">
        <div class="lib-portada" aria-hidden="true"><span>Joe Dispenza</span>Deja de<br>ser tú</div>
        <h2>Tu ejemplar completo</h2>
        <p class="lib-dim">Edición de Urano · 352 páginas</p>
        <input id="lib-file" type="file" accept=".pdf,application/pdf" hidden>
        <button id="lib-importar" class="lib-btn">Añadir mi PDF</button>
        <p class="lib-dim">Elige el archivo original de <i>Deja de ser tú</i>. Quedará guardado para este perfil en este dispositivo, sin subirse a la nube.</p>
      </div>
      <p role="status" class="lib-error" id="lib-aviso"></p>
      <div id="lib-lectura"></div>
      <div class="lib-linea" id="lib-lector-pie" hidden>
        <button id="lib-apunte" class="lib-link">Volver a Soluciones</button>
        <button id="lib-quitar" class="lib-link">Quitar PDF</button>
      </div>
    </div>`;

  let vivo = true, visible = false, inicio = true, vista = 'soluciones', previa = 'soluciones';
  let base = null, origen = '', sucio = false, resumen = '', propuestasActivas = [], max = 6;
  const raizValida = () => vivo && app.vigente();
  const obtener = id => app.registros().find(r => r.id === id);
  const ids = ['relato',...campos.map(([k])=>k)];
  const elemento = k => q('#lib-' + k);
  const leer = k => elemento(k).value.trim();
  const leerTodo = () => Object.fromEntries(ids.map(k => [k,elemento(k).value]));
  const valor = (s,k) => basicos.includes(k) ? s?.[k] : s?.libro?.[k];
  function datos(k,def) {
    try { return JSON.parse(localStorage.getItem(clave + k)) ?? def; } catch { return def; }
  }
  function registrar(k,valor) {
    if (!raizValida()) return;
    try {
      if (valor === null) localStorage.removeItem(clave+k);
      else localStorage.setItem(clave+k,JSON.stringify(valor));
    } catch { app.toast('No hay espacio para guardar el progreso en este dispositivo.'); }
  }
  function borrador() {
    sucio = true;
    registrar(':borrador',{id:base?.id,mod:base?.mod,valores:leerTodo(),abierto:!q('#lib-ficha').hidden});
  }
  function cargar(x,b) {
    base = x ? {id:x.id,mod:b?.mod ?? x.mod,tipos:x.tipos} : null;
    resumen = ''; sucio = !!b;
    q('#lib-detalle').hidden = true;
    q('#lib-form').hidden = false;
    q('#lib-ficha').hidden = !(x || b?.abierto);
    for (const k of ids) elemento(k).value = b?.valores?.[k] ?? valor(x,k) ?? '';
    if (x?.tipos?.length) elemento('sentimiento').placeholder = x.tipos.join(' · ');
    else elemento('sentimiento').placeholder = '¿Qué sentiste?';
    q('#lib-origen').textContent = x ? [app.fecha(x),...x.tipos].join(' · ') : 'Cuéntalo con tus palabras o parte de un registro de Emociones.';
    q('#lib-guardar').textContent = x ? 'Guardar cambios' : 'Guardar en Emociones';
    q('#lib-error').textContent = '';
    q('#lib-progreso').textContent = x ? 'Revisa los elementos y completa lo que te sirva.' : '';
    q('#lib-nueva').hidden = !x;
    q('#lib-elegir').hidden = true;
    q('#lib-abrir-emo').hidden = !!x;
    q('#lib-identificar').textContent = x ? 'Identificar elementos que faltan' : 'Identificar elementos';
    propuesta();
  }
  function cambiar(x) {
    if (sucio && !confirm('¿Descartar el borrador actual para cambiar de situación?')) return false;
    registrar(':borrador',null); cargar(x); arriba(); return true;
  }
  function propuesta() {
    const fuente = normal([leer('sentimiento'),...(base?.tipos || []),leer('motivo'),leer('relato'),leer('conducta')].join(' '));
    propuestasActivas = propuestas.find(([r]) => r.test(fuente)).slice(1);
    q('#lib-sugerencia').textContent = propuestasActivas[2];
    q('#lib-aplicar').hidden = ['pausa','alternativa','accion'].every(leer);
    q('#lib-plan').hidden = !leer('accion');
    q('#lib-plan p').textContent = [leer('motivo') && 'Situación · '+leer('motivo'),leer('pausa'),leer('accion')].filter(Boolean).join('\n');
  }
  function analizar() {
    const hallazgos = identificar(leer('relato'));
    let n = 0;
    for (const [k,v] of Object.entries(hallazgos)) {
      if (leer(k)) continue;
      elemento(k).value = v; n++;
    }
    q('#lib-ficha').hidden = false;
    q('#lib-progreso').textContent = n ? `${n} ${n === 1 ? 'elemento sugerido' : 'elementos sugeridos'}. Revisa las frases y completa lo que falte.` :
      'Completa solo lo que reconozcas. Para guardar basta con nombrar la emoción.';
    propuesta(); borrador();
    q('#lib-progreso').focus({preventScroll:true}); q('#lib-progreso').scrollIntoView({block:'start'});
  }
  function historial() {
    const todos = app.registros(), lista = todos.filter(x=>x.libro);
    q('#lib-abrir-emo').textContent = todos.length ? 'Usar una emoción guardada' : 'Abrir Emociones';
    q('#lib-lista').innerHTML = lista.length ? lista.slice(0,max).map(x=>`<button class="lib-fila" data-lib-id="${esc(x.id)}">
      <b>${esc(x.sentimiento || x.tipos.join(' · '))}</b>
      <small>${esc(app.fecha(x))} · ${x.solucion ? 'Con solución' : 'Por revisar'}</small></button>`).join('') +
        (lista.length>max ? '<button id="lib-mas" class="lib-link">Mostrar más</button>' : '') :
      '<p class="lib-dim">Aquí podrás retomar cada situación y ver qué te ayudó.</p>';
  }
  function detalle(x) {
    resumen = x.id;
    const div = q('#lib-detalle');
    q('#lib-form').hidden = true;
    div.hidden = false;
    div.innerHTML = `<div class="lib-linea"><span class="lib-estado">${x.solucion ? 'Con solución' : 'Por revisar'}</span>
      <button class="lib-link" id="lib-otra">${sucio ? 'Retomar borrador' : 'Nueva situación'}</button></div>
      <h2>${esc([x.tipos.join(' · '),x.sentimiento].filter(Boolean).join(' · '))}</h2>
      ${x.accion ? `<div class="lib-idea"><h3>Mi plan</h3><p>${esc(x.accion)}</p></div>` : ''}
      <dl>${[['relato','Lo que pasó'],...campos].filter(([k])=>!['sentimiento','accion'].includes(k)&&valor(x,k)).map(([k,t]) => `<dt>${t}</dt><dd>${esc(valor(x,k))}</dd>`).join('')}</dl>
      <button id="lib-editar" class="lib-btn">${x.solucion ? 'Editar solución' : 'Revisar y completar'}</button>
      <button id="lib-ver-emo" class="lib-link">Ver registro en Emociones</button>`;
    arriba();
  }
  function guardar(e) {
    e.preventDefault();
    if (!raizValida() || q('#lib-form').hidden) return;
    const error = q('#lib-error');
    if (!leer('sentimiento') && !base?.tipos?.length) {
      error.textContent = 'Escribe qué sentiste para guardar la ficha en Emociones.';
      elemento('sentimiento').focus(); return;
    }
    const ficha = {libro:{}};
    for (const k of ids) (basicos.includes(k) ? ficha : ficha.libro)[k] = leer(k);
    try {
      const x = app.guardar(ficha,base?.id,base?.mod);
      registrar(':borrador',null); sucio=false;
      historial(); detalle(x); app.toast('Guardado en Emociones');
    } catch (e) { error.textContent = e.message; }
  }

  const pasos = [...host.querySelectorAll('[data-lib-paso]')];
  function avance(guardar) {
    const hechos = pasos.filter(el=>el.checked).map(el=>el.dataset.libPaso);
    q('#lib-cuenta').textContent = `${hechos.length} de ${pasos.length}`;
    q('#lib-avance').value = hechos.length;
    if (guardar) registrar(':pasos',hechos);
  }
  function retomar() {
    const b = datos(':borrador',null);
    cargar(b?.id && obtener(b.id), b);
    arriba();
  }
  function elegir() {
    const todos = app.registros();
    if (!todos.length) return app.abrirEmocion('');
    const select = q('#lib-registro');
    select.replaceChildren(new Option('Elige una emoción…',''), ...todos.map(x=>
      new Option(`${app.fecha(x)} · ${x.sentimiento || x.tipos.join(' · ')}`,x.id)));
    q('#lib-elegir').hidden = false;
    select.focus();
  }

  let lector, ejemplar, pagina, retorno, revision = 0;
  const incluido = location.protocol === 'file:' && document.getElementById('libro-local');
  const aviso = mensaje => { if (vivo) q('#lib-aviso').textContent = mensaje; };
  const activo = rev => revision === rev && visible && vista === 'pdf' && raizValida();
  function pausar() { revision++; lector?.pausar(); }
  async function validar(blob) {
    if (blob.size !== PDF_SIZE) return false;
    const hash = await crypto.subtle.digest('SHA-256',await blob.arrayBuffer());
    return Array.from(new Uint8Array(hash),n=>n.toString(16).padStart(2,'0')).join('') === PDF_SHA;
  }
  async function abrirPDF(nuevo) {
    const rev = ++revision;
    q('#lib-importar').disabled = true;
    aviso('');
    try {
      let copia = nuevo || ejemplar, temporal = false;
      if (!copia && incluido) {
        const bytes = Uint8Array.from(atob(incluido.textContent), c => c.charCodeAt(0));
        copia = new Blob([bytes],{type:'application/pdf'});
      }
      if (!copia) copia = await archivo(clave,'get').catch(()=>null);
      if (!activo(rev)) return;
      if (!copia) {
        q('#lib-importar').textContent = pagina ? `Añadir mi PDF y leer la pág. ${pagina}` : 'Añadir mi PDF';
        return;
      }
      if (copia !== ejemplar) {
        const ok = await validar(copia);
        if (!activo(rev)) return;
        if (!ok) {
          aviso('Elige el PDF original de Deja de ser tú, edición de Urano de 352 páginas. Los enlaces de la guía corresponden a esa edición.');
          return;
        }
        if (nuevo) {
          try { await archivo(clave,'put',copia); } catch { temporal = true; }
        }
        if (!activo(rev)) return;
        ejemplar = copia;
      }
      const {crearLector} = await import('./lector-libro.mjs');
      if (!activo(rev)) return;
      lector ||= crearLector(q('#lib-lectura'), {clave:clave+':pagina',aviso});
      q('#lib-archivo').hidden = true;
      q('#lib-lector-pie').hidden = false;
      q('#lib-quitar').hidden = !!incluido;
      const ok = await lector.abrir(ejemplar,pagina);
      if (!activo(rev)) return;
      if (ok) pagina = undefined;
      else if (!q('#lib-lectura').firstChild) q('#lib-archivo').hidden = false;
      if (temporal) aviso('Tu navegador no pudo guardar el PDF. Solo estará disponible en esta sesión.');
    } catch {
      if (activo(rev)) {
        aviso('No se pudo abrir el lector. Revisa tu conexión y vuelve a intentarlo.');
        q('#lib-archivo').hidden = false;
      }
    } finally { if (activo(rev)) q('#lib-importar').disabled = false; }
  }
  async function quitar() {
    if (incluido || !confirm('¿Quitar el PDF de este perfil en este dispositivo? Se conservarán tus soluciones y tu práctica.')) return;
    try {
      await archivo(clave,'delete');
      if (!raizValida()) return;
      revision++; lector?.cerrar(); ejemplar = pagina = undefined;
      registrar(':pagina',null);
      q('#lib-archivo').hidden = false;
      q('#lib-lector-pie').hidden = true;
      q('#lib-importar').disabled = false;
      q('#lib-importar').textContent = 'Añadir mi PDF';
      aviso(''); arriba();
    } catch { aviso('No se pudo quitar el PDF. Inténtalo de nuevo.'); }
  }
  function abrir(k,desde) {
    const volver = vista === 'pdf' && k === previa && retorno;
    if (vista === 'pdf') pausar();
    if (k === 'pdf' && vista !== k) {
      previa = vista;
      retorno = desde;
      pagina = desde ? Number(desde.dataset.libPag) : undefined;
      q('#lib-apunte').textContent = previa === 'guia' ? 'Volver a las 4 semanas' : 'Volver a Soluciones';
    }
    vista = k;
    for (const [id] of botones) {
      elemento(id).hidden = id !== k;
      q(`[data-lib-vista="${id}"]`).setAttribute('aria-pressed',String(id===k));
    }
    if (volver && volver.isConnected) volver.scrollIntoView({block:'center'});
    else arriba();
    if (k === 'pdf') abrirPDF();
  }
  q('#lib-form').onsubmit = guardar;
  q('#lib-form').oninput = e => {
    if (!e.target.matches('textarea')) return;
    q('#lib-error').textContent = '';
    borrador(); propuesta();
  };
  q('#lib-registro').onchange = e => {
    const x = obtener(e.target.value);
    if (x && !cambiar(x)) e.target.value = '';
  };
  q('#lib-guia').onchange = () => avance(true);
  q('#lib-file').onchange = e => {
    const archivo = e.target.files[0];
    e.target.value = '';
    if (archivo) abrirPDF(archivo);
  };
  q('#lib-archivo').ondragover = e => e.preventDefault();
  q('#lib-archivo').ondrop = e => {
    e.preventDefault();
    if (e.dataTransfer.files[0] && !incluido) abrirPDF(e.dataTransfer.files[0]);
  };
  host.onclick = e => {
    const b = e.target.closest('button');
    if (!b || !raizValida()) return;
    if (b.dataset.libVista) return abrir(b.dataset.libVista);
    if (b.dataset.libPag) return abrir('pdf',b);
    if (b.dataset.libId) {
      const x = obtener(b.dataset.libId);
      if (x) detalle(x);
      return;
    }
    switch (b.id) {
      case 'lib-identificar': analizar(); break;
      case 'lib-aplicar':
        ['pausa','alternativa','accion'].forEach((k,i)=>{
          if (!leer(k)) elemento(k).value = propuestasActivas[i];
        });
        borrador(); propuesta(); elemento('pausa').focus(); break;
      case 'lib-abrir-emo': elegir(); break;
      case 'lib-nueva':
      case 'lib-limpiar': cambiar(null); break;
      case 'lib-mas': max += 10; historial(); break;
      case 'lib-editar': cambiar(obtener(resumen)); break;
      case 'lib-otra': retomar(); break;
      case 'lib-ver-emo': app.abrirEmocion(resumen); break;
      case 'lib-volver': app.abrirEmocion(origen); break;
      case 'lib-practicar': abrir('soluciones'); if (resumen) retomar(); break;
      case 'lib-ir-guia': abrir('guia'); break;
      case 'lib-meditar': app.meditar(); break;
      case 'lib-importar': q('#lib-file').click(); break;
      case 'lib-apunte': abrir(previa); break;
      case 'lib-quitar': quitar(); break;
    }
  };
  let anteriores;
  return {
    mostrar(id) {
      const regresando = !visible;
      visible = true;
      if (inicio) {
        inicio = false;
        const hechos = datos(':pasos',[]);
        for (const p of pasos) p.checked = Array.isArray(hechos) && hechos.includes(p.dataset.libPaso);
        avance(false); retomar();
      }
      if (regresando || anteriores !== app.registros()) {
        anteriores = app.registros();
        historial();
        if (resumen) {
          const x = obtener(resumen);
          if (x?.libro) detalle(x); else retomar();
        }
      }
      if (id && obtener(id)) {
        origen = id;
        abrir('soluciones');
        if (base?.id === id && sucio) retomar();
        else cambiar(obtener(id));
      } else if (regresando && vista === 'pdf') abrirPDF();
      q('#lib-volver').hidden = !origen;
    },
    atras() {
      if (vista !== 'soluciones') abrir(vista === 'pdf' ? previa : 'soluciones');
      else if (origen) app.abrirEmocion(origen);
      else if (resumen) retomar();
      else return false;
      return true;
    },
    salir() { visible = false; origen = ''; pausar(); },
    cerrar() {
      vivo = visible = false; revision++;
      lector?.cerrar(); ejemplar = null; host.onclick = null;
    }
  };
}
