"""Revisa las cuatro horas de la noche, la edición y el regreso al día actual."""
from pathlib import Path
from shutil import which
from playwright.sync_api import sync_playwright, expect


HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
URL = 'https://app.test/?v=agenda'


def probar(browser, ancho):
    p = browser.new_page(viewport={'width': ancho, 'height': 800}, service_workers='block',
                         is_mobile=ancho < 600, has_touch=ancho < 600, timezone_id='America/Caracas')
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url == URL else r.fulfill(json={}))
    p.set_default_timeout(6000)
    p.clock.set_fixed_time('2026-12-10T14:00:00Z')
    p.goto(URL)
    p.evaluate('() => {state.enfoque.agendaHoy.organizado = Date.now(); save()}')
    p.reload()
    acceso = p.locator('[aria-controls=ag-util-sueno]')
    hoy = p.locator('.ag-accesos').get_by_role('button', name='Hoy', exact=True)
    expect(hoy).to_have_attribute('aria-pressed', 'true')
    assert p.locator('.ag-accesos').evaluate('el => el.scrollWidth <= el.clientWidth + 1')
    for panel in ['semana', 'metas', 'opciones']:
        p.locator(f'[aria-controls=ag-util-{panel}]').click()
        expect(hoy).to_have_attribute('aria-pressed', 'false')
        (hoy.tap if ancho < 600 else hoy.click)()
        expect(hoy).to_have_attribute('aria-pressed', 'true')
        expect(p.locator(f'#ag-util-{panel}')).to_be_hidden()
        expect(p.locator('#ag-tablero-hoy')).to_be_in_viewport()
    p.locator('[data-agd="1"]').first.click()
    p.locator('[data-agd="0"]').first.click()
    expect(hoy).to_have_attribute('aria-pressed', 'true')
    tarjeta = p.locator('#ag-util-sueno')
    horas = tarjeta.locator('.ag-su-horas strong')
    expect(tarjeta).to_be_hidden()
    acceso.click()
    expect(horas.first).to_have_text('Elegir hora')
    tarjeta.locator('[data-su-hora=fin]').click()
    expect(p.locator('#su-h-fin')).to_be_focused()
    p.locator('#su-h-fin').fill('22:00')
    p.locator('#su-h-hd').fill('22:25')
    p.locator('#su-h-w').fill('06:20')
    p.locator('#su-h-ok').click()
    expect(horas).to_have_text(['10:00 PM', '10:25 PM', '10:40 PM', '6:20 AM'])
    expect(tarjeta).to_contain_text('7 h 40 de sueño previsto')
    assert not p.evaluate('state.enfoque.sueno.cierreOn')
    p.reload()
    acceso.click()
    expect(horas).to_have_text(['10:00 PM', '10:25 PM', '10:40 PM', '6:20 AM'])
    assert tarjeta.evaluate('el => el.scrollWidth <= el.clientWidth + 1')
    tarjeta.locator('[data-su-hora=hd]').click()
    expect(p.locator('#su-h-hd')).to_be_focused()
    p.locator('#su-h-hd').fill('23:55')
    p.locator('#su-h-ok').click()
    expect(horas).to_have_text(['10:00 PM', '11:55 PM', '12:10 AM', '6:20 AM'])
    p.locator('#ag-abrir-hoy').click()
    expect(hoy).to_have_attribute('aria-pressed', 'true')
    expect(tarjeta).to_be_hidden()
    expect(p.locator('#ag-tablero-hoy')).to_be_in_viewport()
    assert not errores, errores
    print(ancho, 'fin de actividades, cama, sueño estimado, despertar y acceso a hoy', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which('chromium'))
        try:
            for ancho in [320, 390, 1280]:
                probar(browser, ancho)
        finally:
            browser.close()
