"""Prueba local del lector. Ejecutar con python tests/libro-pdf-ui.py /ruta/al/libro.pdf"""
import argparse
from pathlib import Path
from shutil import which
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


RAIZ = Path(__file__).resolve().parents[1]
APP = 'https://app.test/?v=libro'
PDF = '[data-lib-vista="pdf"]'


def probar(browser, ejemplar, ancho):
    movil = ancho < 850
    p = browser.new_page(viewport={'width': ancho, 'height': 800}, has_touch=movil,
                         is_mobile=movil, service_workers='block', reduced_motion='reduce',
                         color_scheme='dark' if movil else 'light')
    p.set_default_timeout(10000)
    errores, modulos, envios = [], set(), []
    p.on('pageerror', lambda e: errores.append(str(e)))

    def local(ruta):
        # También interceptamos las peticiones del worker. Ninguna sale a Internet.
        req = ruta.request
        url = urlsplit(req.url)
        cuerpo = req.post_data_buffer or b''
        if b'%PDF-' in cuerpo or b'JVBERi0' in cuerpo or 'application/pdf' in req.headers.get('content-type', ''):
            envios.append(url.hostname)
        if url.hostname != 'app.test':
            return ruta.fulfill(json=[] if '/rest/v1/' in url.path else {})
        archivo = (RAIZ / (url.path.lstrip('/') or 'index.html')).resolve()
        if RAIZ not in archivo.parents or not archivo.is_file() or archivo.suffix == '.pdf':
            return ruta.fulfill(status=404)
        if archivo.suffix in ('.mjs', '.js'):
            modulos.add(archivo.name)
            return ruta.fulfill(path=archivo, content_type='text/javascript')
        return ruta.fulfill(path=archivo)

    def pulsar(selector):
        boton = p.locator(selector)
        boton.tap() if movil else boton.click()

    def sin_pdf():
        # El botón se activa al terminar la consulta del archivo local.
        importar = p.locator('#lib-importar')
        expect(importar).to_be_enabled()
        expect(importar).to_be_visible()
        expect(p.locator('#ll-hoja')).to_have_count(0)
        expect(p.locator('#lib-quitar')).to_be_hidden()
        assert p.evaluate("localStorage.getItem(claveCuenta('deja-de-ser-tu') + ':pagina')") is None

    def pagina(numero, formato='canvas'):
        expect(p.locator('#ll-pagina')).to_have_value(str(numero))
        expect(p.locator('#ll-total')).to_have_text('352')
        hoja = p.locator('#ll-hoja:not([aria-busy]) ' + formato)
        expect(hoja).to_be_visible()
        if formato == 'canvas':
            # Sin guardar capturas ni extraer texto del libro.
            assert hoja.evaluate("""c => {
                const pixeles = c.getContext('2d').getImageData(0,0,c.width,c.height).data;
                return pixeles.some((v,i) => i % 4 === 0 && v < 120);
            }""")
        else:
            assert hoja.evaluate('e => e.textContent.trim().length > 100')
        assert p.locator('#lib-lectura').evaluate('e => e.scrollWidth <= e.clientWidth + 1')

    def quitar(aceptar):
        dialogos = []

        def responder(d):
            dialogos.append(d.type)
            d.accept() if aceptar else d.dismiss()

        p.once('dialog', responder)
        pulsar('#lib-quitar')
        assert dialogos == ['confirm']

    p.context.route('**/*', local)
    p.add_init_script("localStorage.setItem('habit-solo-local','1')")
    p.clock.set_fixed_time('2026-12-16T15:00:00Z')
    p.goto(APP)
    pulsar(PDF)
    sin_pdf()
    # Igual tamaño y extensión para comprobar que se verifica el contenido.
    p.locator('#lib-file').set_input_files({
        'name': 'otro.pdf', 'mimeType': 'application/pdf',
        'buffer': b'%PDF-1.7'.ljust(ejemplar.stat().st_size, b' '),
    })
    expect(p.locator('#lib-aviso')).to_contain_text('PDF original')
    sin_pdf()
    assert 'pdf.min.mjs' not in modulos

    pulsar('[data-lib-vista="guia"]')
    pulsar('#lib-guia [data-lib-pag="266"]')
    with p.expect_file_chooser() as selector:
        pulsar('#lib-importar')
    selector.value.set_files(ejemplar)
    pagina(266)
    assert {'pdf.min.mjs', 'pdf.worker.min.mjs'} <= modulos
    pulsar('#ll-texto')
    pagina(266, 'article')
    p.locator('#ll-indice').select_option('302')
    pagina(302, 'article')
    p.reload()
    pulsar(PDF)
    pagina(302)

    # El segundo perfil no ve el documento. Volver al original mantiene su página.
    assert p.evaluate("saveAuth({uid:'otra-cuenta',access_token:'simulado',expires_at:4102444800000})")
    pulsar(PDF)
    sin_pdf()
    assert p.evaluate('saveAuth(null)')
    pulsar(PDF)
    pagina(302)
    quitar(False)
    pagina(302)
    quitar(True)
    sin_pdf()
    p.reload()
    pulsar(PDF)
    sin_pdf()
    assert not errores and not envios, (errores, envios)
    print(ancho, 'verificación, lectura, progreso, aislamiento y eliminación local', flush=True)
    p.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pdf', type=Path, help='Ejemplar original de 352 páginas, fuera del repositorio')
    archivo = parser.parse_args().pdf.resolve()
    if not archivo.is_file():
        parser.error('Se necesita la ruta a un archivo PDF local.')
    with sync_playwright() as pw:
        with pw.chromium.launch(executable_path=which('chromium')) as browser:
            for ancho in (320, 1366):
                probar(browser, archivo, ancho)
