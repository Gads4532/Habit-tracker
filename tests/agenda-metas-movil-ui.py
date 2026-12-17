"""Verifica los accesos de planificación y la edición táctil desde Agenda."""
from pathlib import Path
from shutil import which
from playwright.sync_api import expect, sync_playwright

url = 'https://app.test/?v=agenda'
html = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()

def probar(browser, ancho):
    p = browser.new_page(viewport={'width': ancho, 'height': 720}, is_mobile=True,
                         has_touch=True, timezone_id='America/Caracas', service_workers='block')
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.route('**/*', lambda r: r.fulfill(body=html, content_type='text/html') if r.request.url == url else r.fulfill(json={}))
    p.clock.set_fixed_time('2026-12-10T14:00:00Z')
    p.goto(url)
    p.locator('#ag-detalles').tap()
    def panel(nombre):
        return p.get_by_role('button', name=nombre, exact=True)
    def abrir(nombre):
        boton = p.locator(f'[aria-controls="ag-util-{nombre}"]')
        boton.tap()
        expect(boton).to_have_attribute('aria-expanded', 'true')
        expect(p.locator(f'#ag-util-{nombre}')).to_be_visible()
        assert p.locator('.ag-cabecera').evaluate('el => el.scrollWidth <= el.clientWidth + 1')
    for nombre in ['semana', 'sueno', 'metas', 'opciones']:
        expect(p.locator(f'[aria-controls="ag-util-{nombre}"]')).to_be_in_viewport(ratio=1)

    hoy = p.locator('#ag-cs-hoy')
    nueva = hoy.locator('[data-cs-hoy-add]')
    anotar = hoy.locator('[data-cs-hoy-anotar]')
    def comprobar_hoy():
        expect(p.locator('[data-ag-hoy]')).to_have_attribute('aria-pressed', 'true')
        expect(p.locator('[aria-controls="ag-util-metas"]')).to_have_attribute('aria-expanded', 'false')
        acceso = p.locator('.ag-ver-metas')
        if acceso.get_attribute('aria-expanded') == 'false':
            acceso.tap()
        expect(acceso).to_have_attribute('aria-expanded', 'true')
        expect(nueva).to_be_visible()
        assert hoy.evaluate("""el => {
            const caja = el.getBoundingClientRect();
            return caja.left >= -1 && caja.right <= innerWidth+1 && el.scrollWidth <= el.clientWidth+1;
        }"""), ancho

    # Crear, editar y anotar desde el día sin abrir el panel de todas las metas.
    comprobar_hoy()
    expect(anotar).to_have_count(0)
    nueva.tap()
    p.locator('#cs-t').fill('Revisar los apuntes')
    p.locator('[data-cs-tipo=si]').tap()
    p.locator('#cs-ok').tap()
    expect(hoy).to_contain_text('Revisar los apuntes')
    hoy.locator('[data-cs-hoy-editar]').tap()
    titulo = 'Revisar los apuntes de clase y preparar las preguntas para el día siguiente'
    p.locator('#cs-t').fill(titulo)
    p.locator('#cs-ok').tap()
    expect(hoy).to_contain_text(titulo)
    comprobar_hoy()
    anotar.tap()
    expect(p.locator('.cd-sh')).to_be_visible()
    p.locator('#cd-si').tap()
    p.reload()
    comprobar_hoy()
    expect(hoy).to_contain_text(titulo)
    expect(hoy.locator('.ag-cs-estado')).to_contain_text('Cumplida')
    expect(hoy.locator('header strong')).to_have_text('1/1')

    # El jueves 10 de diciembre no debe mostrarse una meta sin jueves.
    nueva.tap()
    p.locator('#cs-t').fill('Ordenar el escritorio')
    p.locator('[data-cs-tipo=si]').tap()
    p.locator('[data-cs-dia="3"]').tap()
    p.locator('#cs-ok').tap()
    p.reload()
    comprobar_hoy()
    expect(hoy).not_to_contain_text('Ordenar el escritorio')
    expect(anotar).to_have_count(1)
    expect(p.locator('#ag-cs')).to_be_hidden()
    abrir('sueno')
    expect(hoy).to_be_hidden()
    ciclos = p.locator('#ag-su-ciclos')
    hora = ciclos.locator('option').nth(1).get_attribute('value')
    ciclos.select_option(hora)
    p.reload()
    assert p.evaluate('state.enfoque.horaDormir') == hora
    expect(ciclos).to_be_hidden()
    abrir('metas')
    expect(panel('Objetivos SMART')).to_be_in_viewport(ratio=1)
    expect(p.locator('#ag-cs')).to_be_visible()
    expect(p.locator('#ag-cs')).to_contain_text('Ordenar el escritorio')
    expect(hoy).to_be_hidden()
    p.locator('#ag-cs-add').tap()
    p.locator('#cs-t').fill('Preparar el cuaderno')
    p.locator('[data-cs-tipo=si]').tap()
    p.locator('#cs-ok').tap()
    p.get_by_role('button', name='Editar Preparar el cuaderno').tap()
    p.locator('#cs-t').fill('Preparar los apuntes')
    p.locator('#cs-ok').tap()
    apuntes = p.locator('#ag-cs .ag-cs-meta').filter(has_text='Preparar los apuntes')
    apuntes.get_by_role('button', name='Anotar', exact=True).tap()
    expect(p.locator('.cd-sh')).to_be_visible()
    p.locator('#cd-si').tap()
    p.locator('[data-ag-hoy]').tap()
    comprobar_hoy()
    expect(hoy.locator('header strong')).to_have_text('2/2')
    p.reload()
    comprobar_hoy()
    expect(hoy).to_contain_text('Preparar los apuntes')
    expect(anotar).to_have_count(2)
    abrir('metas')
    expect(apuntes).to_contain_text('lo cumpliste')
    panel('Objetivos SMART').tap()
    p.locator('#ag-obj-add').tap()
    p.locator('#ob-pl button').first.tap()
    p.locator('#ob-ok').tap()
    p.locator('#ob-edit').tap()
    p.locator('#ob-t').fill('Completar tres guías')
    p.locator('#ob-ok').tap()
    p.reload()
    abrir('opciones')
    expect(panel('Mañanas protegidas')).to_be_in_viewport(ratio=1)
    panel('Mañanas protegidas').tap()
    dia = p.locator('#ag-mp button[aria-pressed=true]').first
    if not dia.count():
        dia = p.locator('#ag-mp button').first
    selector = '[data-mp="' + dia.get_attribute('data-mp') + '"]'
    nuevo = 'false' if dia.get_attribute('aria-pressed') == 'true' else 'true'
    dia.tap()
    p.reload()
    abrir('opciones')
    panel('Mañanas protegidas').tap()
    expect(p.locator(selector)).to_have_attribute('aria-pressed', nuevo)
    abrir('metas')
    expect(p.locator('#ag-util-opciones')).to_be_hidden()
    expect(p.locator('#ag-cs')).to_be_visible()
    expect(p.get_by_role('button', name='Editar Preparar los apuntes')).to_be_visible()
    panel('Objetivos SMART').tap()
    expect(p.locator('#ag-objs .ag-obj')).to_contain_text('Completar tres guías')
    assert not errores, errores
    print(ancho, 'accesos visibles, creación, edición y recarga', flush=True)
    p.close()

with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=which('chromium'))
    for ancho in [320, 390]:
        probar(browser, ancho)
    browser.close()
