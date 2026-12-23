// Los archivos solo viven en la sesión del visor. Las partes están codificadas
// por separado (cada una puede tener su propio relleno de Base64).
export function lectorDeMaterial(pedir, vigente) {
  let actual, pintando;
  function comprobar(sesion) {
    if (!vigente() || sesion && sesion !== actual) throw new Error('Lectura cancelada');
  }
  async function bytes(partes, sesion) {
    if (!Array.isArray(partes) || !partes.length || partes.length > 128) throw new Error('Archivo incompleto');
    const bloques = [];
    let turno = 0;
    async function leer() {
      while (turno < partes.length) {
        const pos = turno++;
        comprobar(sesion);
        const parte = await pedir(partes[pos]);
        comprobar(sesion);
        bloques[pos] = Uint8Array.fromBase64 ? Uint8Array.fromBase64(parte) : Uint8Array.from(atob(parte), c => c.charCodeAt(0));
      }
    }
    await Promise.all([leer(), leer(), leer()]);
    const total = new Uint8Array(bloques.reduce((n, b) => n + b.length, 0));
    let offset = 0;
    for (const b of bloques) { total.set(b, offset); offset += b.length; }
    return total;
  }
  function cerrar() {
    pintando?.cancel();
    pintando = undefined;
    const tarea = actual?.tarea;
    actual = undefined;
    tarea?.destroy().catch(() => {});
  }
  async function abrir(archivo, sesion) {
    const [pdf, data] = await Promise.all([
      import('./vendor/pdfjs/pdf.min.mjs'), bytes(archivo.vista || archivo.partes, sesion)
    ]);
    comprobar(sesion);
    pdf.GlobalWorkerOptions.workerSrc = new URL('./vendor/pdfjs/pdf.worker.min.mjs', import.meta.url).href;
    sesion.tarea = pdf.getDocument({data, useWasm:false, isEvalSupported:false});
    return sesion.tarea.promise;
  }
  async function imagen(archivo, n, visible) {
    if (archivo.formato === 'jpg' || archivo.formato === 'png') {
      cerrar();
      comprobar();
      const contenido = await pedir(archivo.partes[0]);
      comprobar();
      return 'data:image/' + (archivo.formato === 'jpg' ? 'jpeg' : 'png') + ';base64,' + contenido;
    }
    if (actual?.archivo !== archivo) {
      cerrar();
      const sesion = actual = {archivo};
      sesion.documento = abrir(archivo, sesion).catch(err => {
        if (actual === sesion) cerrar();
        throw err;
      });
    }
    const sesion = actual;
    const pdf = await sesion.documento;
    comprobar(sesion);
    if (!visible()) return;
    const pagina = await pdf.getPage(n);
    comprobar(sesion);
    if (!visible()) return;
    pintando?.cancel();
    const base = pagina.getViewport({scale:1});
    const escala = Math.min(3, 1600 / base.width, 2300 / base.height);
    const viewport = pagina.getViewport({scale:escala});
    const lienzo = document.createElement('canvas');
    lienzo.width = Math.ceil(viewport.width);
    lienzo.height = Math.ceil(viewport.height);
    const tarea = pintando = pagina.render({canvasContext:lienzo.getContext('2d',{alpha:false}), viewport});
    try {
      await tarea.promise;
      comprobar(sesion);
      if (visible()) return lienzo.toDataURL('image/png');
    } finally {
      if (pintando === tarea) pintando = null;
      lienzo.width = lienzo.height = 0;
      pagina.cleanup();
    }
  }
  async function descargar(archivo) {
    const tipos = {pdf:'application/pdf',pptx:'application/vnd.openxmlformats-officedocument.presentationml.presentation',jpg:'image/jpeg',png:'image/png'};
    const contenido = archivo === actual?.archivo && !archivo.vista
      ? await (await actual.documento).getData() : await bytes(archivo.partes);
    comprobar();
    const link = document.createElement('a');
    link.href = URL.createObjectURL(new Blob([contenido], {type:tipos[archivo.formato] || 'application/octet-stream'}));
    link.download = archivo.original || archivo.nombre + '.' + archivo.formato;
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 30000);
  }
  return {imagen, descargar, cerrar};
}
