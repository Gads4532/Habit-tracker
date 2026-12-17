"""Añadir y ordenar apartados en Prioridades, con ratón, teclado y pantalla táctil."""
from pathlib import Path
from shutil import which
from playwright.sync_api import expect, sync_playwright

HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
URL = 'https://app.test/?v=prioridades'


def comprobar(browser, ancho):
    movil = ancho < 600
    p = browser.new_page(viewport={'width': ancho, 'height': 768}, timezone_id='America/Caracas',
                         is_mobile=movil, has_touch=movil, service_workers='block', reduced_motion='reduce')
    p.set_default_timeout(7000)
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url == URL else r.fulfill(json={}))
    p.clock.set_fixed_time('2026-12-15T16:00:00Z')
    p.add_init_script("localStorage.setItem('habit-solo-local', '1')")
    if movil:
        p.add_init_script("""localStorage.setItem('espacios-prioritarios',
            JSON.stringify([{vista:'tareas'}, {vista:'tareas'}, {vista:'ya-no-existe'}]))""")
    p.goto(URL)
    panel = p.locator('#view-prioridades')
    editar = panel.locator('[data-edit]')
    campo = panel.locator('#pr-buscar')
    enlaces = panel.locator('[data-abrir]')

    def pulsar(b):
        b.tap() if movil else b.click()

    def sin_desbordar(el):
        assert el.evaluate("""el => {
            const r = el.getBoundingClientRect();
            return r.x >= -1 && r.right <= innerWidth + 1 && el.scrollWidth <= el.clientWidth + 1;
        }""")

    def ids():
        return enlaces.evaluate_all('xs => xs.map(x => x.dataset.abrir)')

    expect(editar).to_have_text('+ Añadir apartado')
    expect(editar).to_be_in_viewport(ratio=1)
    assert ids() == (['tareas'] if movil else [])
    sin_desbordar(panel)
    pulsar(editar)
    expect(campo).to_be_focused()
    campo.fill('SINCOINCIDENCIA')
    expect(panel.locator('#pr-vacio')).to_be_visible()
    campo.fill('habitos')
    p.evaluate('renderAll()')
    expect(campo).to_have_value('habitos')
    expect(campo).to_be_focused()
    expect(panel.locator('[data-agregar=hoy]')).to_be_visible()
    expect(panel.locator('[data-agregar=agenda]')).to_be_hidden()
    if movil:
        pulsar(panel.locator('[data-agregar=hoy]'))
    else:
        campo.press('Enter')
    expect(panel.locator('[data-agregar=hoy]')).to_have_count(0)
    pulsar(panel.locator('[data-agregar=agenda]'))
    pulsar(panel.locator('[data-subir=agenda]'))
    if movil:
        pulsar(panel.locator('[data-quitar=tareas]'))
    sin_desbordar(panel)
    pulsar(editar)
    assert ids() == ['agenda', 'hoy']
    p.reload()
    expect(editar).to_have_text('+ Añadir apartado')
    assert ids() == ['agenda', 'hoy']
    pulsar(panel.locator('[data-ordenar]'))
    pulsar(panel.locator('[data-quitar=hoy]'))
    pulsar(p.locator('[data-tdn=apartados]'))
    busqueda = p.locator('#ap-buscar')
    busqueda.fill('Estudio')
    bandera = p.locator('[data-pr-fijar=estudio]')
    expect(bandera).to_have_attribute('aria-pressed', 'false')
    pulsar(bandera)
    expect(bandera).to_have_attribute('aria-pressed', 'true')
    expect(busqueda).to_have_value('Estudio')
    busqueda.fill('')
    expect(bandera).to_have_attribute('aria-pressed', 'true')
    sin_desbordar(p.locator('#ap-lista'))
    pulsar(p.locator('[data-pr-fijar=agenda]'))
    pulsar(p.locator('[data-tdn=prioridades]'))
    assert ids() == ['estudio']
    pulsar(panel.locator('[data-abrir=estudio]'))
    expect(p.locator('#view-estudio')).to_be_visible()
    assert not errores, errores
    p.close()
    print(f'{ancho} px · altas, búsqueda, orden, eliminación, fijación y navegación', flush=True)


if __name__ == '__main__':
    with sync_playwright() as pw:
        with pw.chromium.launch(executable_path=which('chromium')) as browser:
            for ancho in (1366, 320, 390):
                comprobar(browser, ancho)
