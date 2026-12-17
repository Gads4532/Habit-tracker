"""Creación, edición directa y edición desde la ficha de una ruta de estudio."""
from pathlib import Path
from shutil import which

from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
APP = 'https://app.test/?v=estudio'


def probar(browser, ancho):
    p = browser.new_page(viewport={'width': ancho, 'height': 820}, timezone_id='America/Caracas',
                         service_workers='block', color_scheme='dark' if ancho == 390 else 'light')
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url == APP else r.fulfill(json={}))
    p.clock.set_fixed_time('2026-12-08T13:00:00Z')
    p.goto(APP)
    hoja = p.locator('#sheet-body')

    def cabe(selector):
        boton = hoja.locator(selector)
        expect(boton).to_be_in_viewport(ratio=1)
        assert hoja.evaluate('e => e.scrollWidth <= e.clientWidth')

    p.locator('#eu-nueva').click()
    cabe('#eu-next')
    expect(hoja.locator('#eu-temas')).to_be_hidden()
    p.locator('#eu-mat-n').fill('Cálculo II')
    p.locator('#eu-fecha').fill('2026-12-19')
    p.locator('#eu-hora').fill('10:00')
    p.locator('#eu-fin').fill('11:30')
    p.locator('#eu-next').click()
    cabe('#eu-next')
    p.locator('[data-pick="eu-mt"] [data-k="ambas"]').click()
    expect(p.locator('#eu-hv')).to_be_visible()
    p.locator('[data-pick="eu-mt"] [data-k="ej"]').click()
    expect(p.locator('#eu-hv')).to_be_hidden()
    p.locator('#eu-minses').fill('5')
    p.locator('#eu-next').click()
    cabe('#eu-save')
    expect(hoja.locator('h2')).to_have_text('Cálculo II')
    vista = p.locator('#eu-resumen b').text_content()
    p.locator('#eu-save').click()
    total = p.evaluate('est.rutas()[0].plan.length')
    assert vista.startswith(f'{total} bloques'), (vista, total)

    editar = p.get_by_role('button', name='Editar la ruta de Cálculo II')
    editar.click()
    cabe('#eu-a-ok')
    expect(p.locator('#eu-a-fin')).to_have_value('11:30')
    p.locator('#eu-a-nombre').fill('Final')
    p.locator('#eu-a-cancelar').click()
    editar.click()
    expect(p.locator('#eu-a-nombre')).not_to_have_value('Final')
    p.locator('#eu-a-nombre').fill('Parcial 1')
    p.locator('#eu-a-minses').fill('8')
    p.locator('#eu-a-ok').click()
    expect(hoja).to_be_hidden()
    p.reload()
    datos = p.evaluate('() => {const r=est.rutas()[0];return [r.nombre,r.minEjSesion,r.examenMin]}')
    assert datos == ['Parcial 1', 8, 90], datos

    p.locator('.eu-card [data-ver]').first.click()
    p.locator('#eu-aj > summary').click()
    expect(p.locator('#eu-a-minses')).to_have_value('8')
    p.locator('#eu-a-nombre').fill('Parcial 2')
    p.locator('#eu-a-ok').click()
    assert p.evaluate('est.rutas()[0].nombre') == 'Parcial 2'
    assert not errores, errores
    print(ancho, 'vista previa, cancelación, edición directa y desde la ficha', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which('chromium'))
        for ancho in [320, 390, 1280]:
            probar(browser, ancho)
        browser.close()
