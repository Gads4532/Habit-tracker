"""Revisa las cuatro horas de la noche, la edición y el regreso al día actual."""
from pathlib import Path
from shutil import which
from playwright.sync_api import sync_playwright, expect


HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
URL = 'https://app.test/?v=agenda'


def cambiar(p, id, hora, minuto, periodo):
    p.locator('#' + id + '-h').select_option(hora)
    p.locator('#' + id + '-m').select_option(minuto)
    p.locator('#' + id + '-ap').select_option(periodo)


def probar(browser, ancho):
    p = browser.new_page(viewport={'width': ancho, 'height': 800}, service_workers='block',
                         locale='es-ES' if ancho < 600 else 'en-US',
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
    p.locator('#ag-detalles').click()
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
    expect(p.locator('#su-h-fin-h')).to_be_focused()
    expect(p.locator('#su-h-fin')).to_have_value('')
    expect(p.locator('#su-h-rutina')).to_have_value('')
    expect(p.locator('#su-h-rutina-m')).to_be_disabled()
    assert p.locator('.su-sh .hora12').evaluate_all("""grupos => grupos.length === 4 && grupos.every(g =>
      g.scrollWidth <= g.clientWidth+1 && [...g.querySelectorAll('select')].every(s => {
        const r=s.getBoundingClientRect();
        return s.offsetWidth >= 44 && s.offsetHeight >= 44 && r.left >= 0 && r.right <= innerWidth;
      }))""")
    cambiar(p, 'su-h-fin', '10', '00', 'PM')
    cambiar(p, 'su-h-rutina', '10', '05', 'PM')
    cambiar(p, 'su-h-hd', '10', '25', 'PM')
    cambiar(p, 'su-h-w', '6', '20', 'AM')
    p.locator('#su-h-ok').click()
    expect(horas).to_have_text(['10:00 PM', '10:25 PM', '10:40 PM', '6:20 AM'])
    expect(tarjeta).to_contain_text('7 h 40 de sueño previsto')
    assert not p.evaluate('state.enfoque.sueno.cierreOn')
    p.reload()
    acceso.click()
    expect(horas).to_have_text(['10:00 PM', '10:25 PM', '10:40 PM', '6:20 AM'])
    assert tarjeta.evaluate('el => el.scrollWidth <= el.clientWidth + 1')
    tarjeta.locator('[data-su-hora=hd]').click()
    expect(p.locator('#su-h-hd-h')).to_be_focused()
    expect(p.locator('#su-h-rutina')).to_have_value('22:05')
    expect(p.locator('#su-h-hd-ap')).to_have_value('PM')
    p.locator('#su-h-rutina-h').select_option('')
    expect(p.locator('#su-h-rutina')).to_have_value('')
    cambiar(p, 'su-h-hd', '12', '05', 'AM')
    expect(p.locator('#su-h-hd')).to_have_value('00:05')
    p.locator('#su-h-hd-ap').select_option('PM')
    expect(p.locator('#su-h-hd')).to_have_value('12:05')
    p.locator('#su-h-5').click()
    expect(p.locator('#su-h-hd-ap')).to_have_value('PM')
    assert p.locator('#su-h-hd-h').input_value() != '12'
    cambiar(p, 'su-h-hd', '11', '55', 'PM')
    p.locator('#su-h-ok').click()
    expect(horas).to_have_text(['10:00 PM', '11:55 PM', '12:10 AM', '6:20 AM'])
    assert not p.evaluate('state.enfoque.sueno.rutinaNocturna')
    hoy.click()
    expect(hoy).to_have_attribute('aria-pressed', 'true')
    expect(tarjeta).to_be_hidden()
    expect(p.locator('#ag-tablero-hoy')).to_be_in_viewport()
    assert not errores, errores
    print(ancho, 'fin de actividades, cama, sueño estimado, despertar y acceso a hoy', flush=True)
    p.close()


def comprobar_diario(browser):
    p = browser.new_page(viewport={'width': 320, 'height': 820}, locale='es-ES',
                         service_workers='block', timezone_id='America/Caracas')
    url = 'https://app.test/?v=sueno'
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url == url else r.fulfill(json={}))
    p.set_default_timeout(6000)
    p.clock.set_fixed_time('2026-12-10T14:00:00Z')
    p.goto(url)
    p.locator('#su-calc-in-h').focus()
    cambiar(p, 'su-calc-in', '8', '07', 'AM')
    expect(p.locator('#su-calc-in')).to_have_value('08:07')
    p.locator('#su-aj summary').click()
    cambiar(p, 'su-desp-in', '6', '35', 'AM')
    p.reload()
    expect(p.locator('#su-desp-in')).to_have_value('06:35')
    p.locator('#view-sueno [data-su-acc="anotar"]').first.click()
    cambiar(p, 'su-d-cama', '10', '35', 'PM')
    cambiar(p, 'su-d-lev', '6', '45', 'AM')
    expect(p.locator('#su-d-luz')).to_have_value('22:35')
    expect(p.locator('#su-d-fin')).to_have_value('06:45')
    p.locator('.su-sh-d details summary').click()
    cambiar(p, 'su-d-luz', '10', '50', 'PM')
    cambiar(p, 'su-d-cama', '10', '30', 'PM')
    expect(p.locator('#su-d-luz')).to_have_value('22:50')
    p.locator('#su-d-ok').click()
    p.reload()
    p.locator('#view-sueno [data-su-acc="anotar"]').first.click()
    expect(p.locator('#su-d-cama-ap')).to_have_value('PM')
    expect(p.locator('#su-d-luz-m')).to_have_value('50')
    expect(p.locator('#su-d-fin-ap')).to_have_value('AM')
    print('Calculadora, ajustes y diario en AM/PM', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which('chromium'))
        try:
            comprobar_diario(browser)
            for ancho in [320, 390, 1280]:
                probar(browser, ancho)
        finally:
            browser.close()
