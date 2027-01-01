"""Registrar, buscar, completar y eliminar emociones en móvil y escritorio."""
from pathlib import Path
from shutil import which

from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
APP = 'https://app.test/?v='


def probar(browser, ancho):
    movil = ancho < 850
    p = browser.new_page(viewport={'width': ancho, 'height': 768}, has_touch=movil,
                         is_mobile=movil, service_workers='block', reduced_motion='reduce',
                         color_scheme='dark' if ancho == 390 else 'light')
    p.set_default_timeout(8000)
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url.startswith(APP) else r.fulfill(json={}))
    p.add_init_script("localStorage.setItem('habit-solo-local','1')")
    p.clock.set_fixed_time('2026-12-16T15:00:00Z')
    p.goto(APP + 'apartados')

    def pulsar(selector):
        el = p.locator(selector)
        el.tap() if movil else el.click()

    buscar = p.locator('#ap-buscar')
    buscar.fill('tristeza')
    buscar.press('Enter')
    panel = p.locator('#view-emociones')
    expect(panel).to_be_visible()
    expect(p.locator('#emo-guardar')).to_be_in_viewport()
    pulsar('#emo-guardar')
    expect(panel.get_by_role('alert')).to_contain_text('Elige')
    assert not p.evaluate('state.emociones.length')

    pulsar('[data-emo-tipo="Queja"]')
    pulsar('[data-emo-tipo="Tristeza"]')
    texto = 'Me sentí mal <b>hoy</b>.\n' + 'texto' * 70
    campo = p.locator('#emo-sentimiento')
    campo.fill(texto)
    p.locator('#emo-motivo').fill('Me cancelaron una reunión')
    p.locator('#emo-accion').fill('Acordar otra fecha')
    p.evaluate('renderAll()')
    expect(campo).to_have_value(texto)
    # Un fallo de almacenamiento no debe borrar el borrador ni dejar una copia fantasma.
    p.evaluate("""() => {
        window.escribir = Storage.prototype.setItem;
        Storage.prototype.setItem = function(k, v) {
            if (k === KEY) throw new DOMException('Lleno','QuotaExceededError');
            return window.escribir.call(this, k, v);
        };
    }""")
    pulsar('#emo-guardar')
    expect(panel.get_by_role('alert')).to_contain_text('No se pudo guardar')
    assert not p.evaluate('state.emociones.length')
    expect(campo).to_have_value(texto)
    p.evaluate("() => { Storage.prototype.setItem = window.escribir; }")
    pulsar('#emo-guardar')
    expect(p.locator('.emo-item')).to_have_count(1)
    expect(p.locator('.emo-item dd').first).to_have_text(texto)
    assert not p.locator('.emo-item dd b').count()
    assert panel.evaluate('e => e.scrollWidth <= e.clientWidth+1')
    registro = p.evaluate('state.emociones[0]')
    assert registro['tipos'] == ['Queja', 'Tristeza']
    pulsar('[data-emo-solucion]')
    p.locator('#emo-solucion').fill('La pasamos al jueves')
    pulsar('#emo-guardar')
    assert p.evaluate('state.emociones[0].id') == registro['id']
    expect(p.locator('.emo-item')).to_contain_text('La pasamos al jueves')
    if movil:
        pulsar('#emo-tab-registro')
    pulsar('[data-emo-tipo="Algo bueno"]')
    pulsar('[data-emo-tipo="Alegría"]')
    pulsar('#emo-guardar')
    expect(p.locator('.emo-item')).to_have_count(2)
    p.goto(APP + 'emociones')
    if movil:
        pulsar('#emo-tab-historial')
    filtro = p.locator('#emo-filtro')
    filtro.select_option('sin')
    expect(p.locator('.emo-item')).to_have_count(1)
    expect(p.locator('.emo-item')).to_contain_text('Alegría')
    filtro.select_option('con')
    p.locator('#emo-buscar').fill('reunion')
    expect(p.locator('.emo-item')).to_have_count(1)
    pulsar('[data-emo-ver]')
    expect(p.locator('.emo-item')).to_contain_text('La pasamos al jueves')
    pulsar('[data-emo-borrar]')
    pulsar('#emo-confirmar-borrar')
    p.reload()
    assert p.evaluate('state.emociones.map(x=>x.tipos)') == [['Algo bueno', 'Alegría']]
    assert p.evaluate('id => state.borrados.includes(id)',registro['id'])
    p.goto(APP + 'bienestar')
    pulsar('#bw-emociones')
    expect(panel).to_be_visible()
    assert not errores, errores
    print(ancho, 'navegación, emoción múltiple, borrador, solución, filtros y borrado',flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        with pw.chromium.launch(executable_path=which('chromium')) as browser:
            for ancho in [1366, 320, 390]:
                probar(browser, ancho)
