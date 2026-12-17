"""Recorrido de Soluciones y Emociones con la app local y sin servicios reales."""
import re
from pathlib import Path
from shutil import which
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


RAIZ = Path(__file__).resolve().parents[1]
APP = 'https://app.test/?v='
RELATO = 'Cuando recibí la nota, sentí miedo. Pensé que no podría. Cerré el libro.'
ACCION = 'Volver a abrir el libro y repasar un ejercicio.'
SOLUCION = 'Resolví un ejercicio y aclaré mi duda.'
CAMBIO = 'Pedir una explicación y practicar con otro ejemplo.'
BORRADOR = 'Mi reflexión privada todavía sin guardar.'


def probar(browser, ancho):
    movil = ancho < 850
    p = browser.new_page(viewport={'width': ancho, 'height': 800}, has_touch=movil,
                         is_mobile=movil, service_workers='block', reduced_motion='reduce',
                         color_scheme='dark' if movil else 'light')
    p.set_default_timeout(10000)
    errores, envios = [], []
    p.on('pageerror', lambda e: errores.append(str(e)))

    def local(ruta):
        req = ruta.request
        url = urlsplit(req.url)
        if url.hostname == 'app.test':
            archivo = (RAIZ / (url.path.lstrip('/') or 'index.html')).resolve()
            if RAIZ in archivo.parents and archivo.is_file():
                if archivo.suffix in ('.mjs', '.js'):
                    return ruta.fulfill(path=archivo, content_type='text/javascript')
                return ruta.fulfill(path=archivo)
            return ruta.fulfill(status=404)
        if any(t in (req.post_data or '') for t in (RELATO, ACCION, CAMBIO, SOLUCION, BORRADOR)):
            envios.append(url.hostname)
        return ruta.fulfill(json=[] if '/rest/v1/' in url.path else {})

    def pulsar(selector):
        boton = p.locator(selector)
        boton.tap() if movil else boton.click()

    p.route('**/*', local)
    p.add_init_script("localStorage.setItem('habit-solo-local','1')")
    p.clock.set_fixed_time('2026-12-16T15:00:00Z')
    p.goto(APP + 'apartados')
    buscar = p.locator('#ap-buscar')
    buscar.fill('dispenza')
    buscar.press('Enter')
    panel = p.locator('#view-libro')
    expect(panel).to_be_visible()
    relato = p.locator('#lib-relato')
    relato.fill(RELATO)
    pulsar('#lib-identificar')
    expect(p.locator('#lib-motivo')).to_have_value(re.compile('recibí la nota', re.I))
    expect(p.locator('#lib-sentimiento')).to_have_value(re.compile('miedo', re.I))
    expect(p.locator('#lib-pensamiento')).to_have_value(re.compile('no podría', re.I))
    expect(p.locator('#lib-conducta')).to_have_value(re.compile('cerré el libro', re.I))
    p.locator('#lib-accion').fill(ACCION)
    pulsar('#lib-aplicar')
    expect(p.locator('#lib-pausa')).to_have_value(re.compile(r'\S'))
    expect(p.locator('#lib-alternativa')).to_have_value(re.compile(r'\S'))
    expect(p.locator('#lib-accion')).to_have_value(ACCION)
    expect(p.locator('#lib-solucion')).to_have_value('')
    p.locator('#lib-solucion').fill(SOLUCION)
    p.evaluate('renderAll()')
    expect(relato).to_have_value(RELATO)
    expect(p.locator('#lib-accion')).to_have_value(ACCION)
    assert panel.evaluate('e => e.scrollWidth <= e.clientWidth + 1')
    pulsar('#lib-guardar')
    p.wait_for_function('state.emociones.length === 1')
    registro = p.evaluate('state.emociones[0]')
    assert registro['accion'] == ACCION and registro['solucion'] == SOLUCION
    assert 'no podría' in registro['libro']['pensamiento'].lower()
    assert 'cerré el libro' in registro['libro']['conducta'].lower()

    # La misma ficha se abre desde el historial, incluso después de recargar.
    p.goto(APP + 'emociones')
    if movil:
        pulsar('#emo-tab-historial')
    expect(p.locator('.emo-item')).to_have_count(1)
    pulsar('[data-emo-ver]')
    expect(p.locator('.emo-item')).to_contain_text(SOLUCION)
    pulsar('[data-emo-libro]')
    expect(panel).to_be_visible()
    expect(relato).to_have_value(RELATO)
    expect(p.locator('#lib-pensamiento')).to_have_value(registro['libro']['pensamiento'])
    expect(p.locator('#lib-conducta')).to_have_value(registro['libro']['conducta'])
    p.locator('#lib-accion').fill(CAMBIO)
    pulsar('#lib-guardar')
    p.goto(APP + 'libro')
    expect(panel).to_be_visible()
    editado, = p.evaluate('state.emociones')
    assert editado['id'] == registro['id'] and editado['mod'] > registro['mod']
    assert editado['accion'] == CAMBIO and editado['solucion'] == SOLUCION
    assert not p.evaluate('state.enfoque.diario.length || ntaOpc.lista().length')

    # La guía y el borrador sobreviven a la recarga solo en el mismo perfil.
    relato.fill(BORRADOR)
    pulsar('[data-lib-vista="guia"]')
    expect(p.locator('[data-lib-paso]')).to_have_count(7)
    paso = p.locator('[data-lib-paso]').first
    paso.check()
    p.reload()
    pulsar('[data-lib-vista="guia"]')
    expect(paso).to_be_checked()
    pulsar('[data-lib-vista="soluciones"]')
    expect(relato).to_have_value(BORRADOR)
    assert p.evaluate("""saveAuth({uid:'otra-cuenta',access_token:'simulado',expires_at:4102444800000})""")
    expect(relato).to_have_value('')
    expect(p.locator('#lib-accion')).to_have_value('')
    expect(panel).not_to_contain_text(SOLUCION)
    assert p.evaluate('state.emociones.length') == 0
    pulsar('[data-lib-vista="guia"]')
    expect(paso).not_to_be_checked()
    assert not errores and not envios, (errores, envios)
    print(ancho, 'identificación, guardado, edición sin duplicados y cambio de perfil', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        with pw.chromium.launch(executable_path=which('chromium')) as browser:
            for ancho in (360, 1366):
                probar(browser, ancho)
