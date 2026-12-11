"""Verifica los accesos de planificación y la edición táctil desde Agenda."""
from pathlib import Path
from shutil import which
from playwright.sync_api import expect, sync_playwright

url = 'https://app.test/?v=agenda'
html = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()

def probar(browser, ancho):
    p = browser.new_page(viewport={'width': ancho, 'height': 720}, is_mobile=True,
                         has_touch=True, service_workers='block')
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.route('**/*', lambda r: r.fulfill(body=html, content_type='text/html') if r.request.url == url else r.fulfill(json={}))
    p.clock.set_fixed_time('2026-12-10T14:00:00Z')
    p.goto(url)
    def panel(nombre):
        return p.get_by_role('button', name=nombre, exact=True)
    for nombre in ['Objetivos SMART', 'Mañanas protegidas']:
        expect(panel(nombre)).to_be_in_viewport(ratio=1)
    expect(p.locator('#ag-cs')).to_be_visible()
    ciclos = p.locator('#ag-su-ciclos')
    hora = ciclos.locator('option').nth(1).get_attribute('value')
    ciclos.select_option(hora)
    p.reload()
    assert p.evaluate('state.enfoque.horaDormir') == hora
    p.locator('#ag-cs-add').tap()
    p.locator('#cs-t').fill('Preparar el cuaderno')
    p.locator('[data-cs-tipo=si]').tap()
    p.locator('#cs-ok').tap()
    p.get_by_role('button', name='Editar Preparar el cuaderno').tap()
    p.locator('#cs-t').fill('Preparar los apuntes')
    p.locator('#cs-ok').tap()
    panel('Anotar').tap()
    expect(p.locator('.cd-sh')).to_be_visible()
    p.locator('#cd-si').tap()
    p.reload()
    expect(p.locator('#ag-cs')).to_contain_text('lo cumpliste')
    panel('Objetivos SMART').tap()
    p.locator('#ag-obj-add').tap()
    p.locator('#ob-pl button').first.tap()
    p.locator('#ob-ok').tap()
    p.locator('#ob-edit').tap()
    p.locator('#ob-t').fill('Completar tres guías')
    p.locator('#ob-ok').tap()
    p.reload()
    panel('Mañanas protegidas').tap()
    dia = p.locator('#ag-mp button[aria-pressed=true]').first
    if not dia.count():
        dia = p.locator('#ag-mp button').first
    selector = '[data-mp="' + dia.get_attribute('data-mp') + '"]'
    nuevo = 'false' if dia.get_attribute('aria-pressed') == 'true' else 'true'
    dia.tap()
    p.reload()
    panel('Mañanas protegidas').tap()
    expect(p.locator(selector)).to_have_attribute('aria-pressed', nuevo)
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
