"""Rutina guiada, días y hora desde Apartados, Bienestar, Libro y Agenda."""
from pathlib import Path
from shutil import which
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


RAIZ = Path(__file__).resolve().parents[1]
APP = 'https://app.test/?v='


def probar(browser, ancho):
    movil = ancho < 600
    p = browser.new_page(viewport={'width': ancho, 'height': 780}, has_touch=movil,
                         is_mobile=movil, timezone_id='America/Caracas', service_workers='block')
    p.set_default_timeout(10000)
    p.set_default_navigation_timeout(30000)
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))

    def local(r):
        url = urlsplit(r.request.url)
        if url.hostname == 'app.test':
            archivo = (RAIZ / (url.path.lstrip('/') or 'index.html')).resolve()
            if RAIZ in archivo.parents and archivo.is_file():
                if archivo.suffix in ('.mjs', '.js'):
                    return r.fulfill(path=archivo, content_type='text/javascript')
                return r.fulfill(path=archivo)
        return r.fulfill(json={})

    def pulsar(selector):
        boton = p.locator(selector).first
        boton.tap() if movil else boton.click()

    p.route('**/*', local)
    p.add_init_script("localStorage.setItem('habit-solo-local','1')")
    p.clock.install(time='2026-12-14T13:00:00Z')  # Lunes a las 9.
    p.goto(APP + 'apartados')
    buscar = p.locator('#ap-buscar')
    buscar.fill('meditacion')
    buscar.press('Enter')
    panel = p.locator('#meditacion')
    expect(panel).to_be_visible()
    pulsar('#med-plan summary')
    dias = panel.locator('[data-med-dia]')
    expect(dias).to_have_count(7)
    for i in range(7):
        dias.nth(i).click()
    pulsar('#med-guardar')
    expect(panel.get_by_role('alert')).to_contain_text('al menos')
    for i in (0, 3):
        dias.nth(i).click()
    pulsar('[data-med-min="3"]')
    pulsar('[data-med-hora="15:00"]')
    p.locator('#med-hora-m').select_option('25')
    expect(p.locator('#med-hora')).to_have_value('15:25')
    assert panel.evaluate('el => el.scrollWidth <= el.clientWidth + 1')
    pulsar('#med-guardar')
    expect(panel).to_be_hidden()
    p.goto(APP + 'agenda')
    pulsar('[data-ag-meditar]')
    expect(panel).to_be_visible()
    pulsar('#med-cerrar')
    h, = p.evaluate('state.habits')
    assert h['guiaMeditacion'] and h['dias'] == [0, 3] and h['horas'] == ['15:25']
    assert p.evaluate("agm.filas('2026-12-15').filter(x=>x.tipo==='habito').length") == 0
    assert p.evaluate("agm.filas('2026-12-17').filter(x=>x.tipo==='habito').map(x=>[x.h,x.min])") == [['15:25', 3]]
    fila = p.locator('.ag-tablero [data-id]').filter(has_text='Rutina de meditación').first
    expect(fila).to_be_visible()
    fila.locator('[data-ag-play]').first.click()
    expect(p.locator('#practica')).to_contain_text('Paso 1 de 4')
    expect(p.locator('#pr-pausa')).to_be_visible()
    pulsar('#pr-pausa')
    p.clock.fast_forward(185000)
    expect(p.locator('#pr-pausa')).to_have_text('Reanudar')
    pulsar('#pr-pausa')
    p.clock.fast_forward(50000)
    expect(p.locator('#practica')).to_contain_text('Paso 2 de 4')
    p.clock.fast_forward(135000)
    expect(p.locator('#sheet-body')).to_contain_text('Práctica completa')
    pulsar('#pf-ok')
    assert p.evaluate('state.log[state.habits[0].id][today()]') == 'full'
    assert p.evaluate("state.enfoque.practicas.filter(x=>x.k==='meditacion'&&x.completa).length") == 1
    p.goto(APP + 'bienestar')
    pulsar('#bw-meditacion')
    pulsar('#med-plan summary')
    pulsar('[data-med-hora="20:00"]')
    pulsar('#med-guardar')
    h2, = p.evaluate('state.habits')
    assert h2['id'] == h['id'] and h2['horas'] == ['20:00']
    p.goto(APP + 'libro')
    pulsar('[data-lib-vista="guia"]')
    pulsar('#lib-meditar')
    expect(panel).to_be_visible()
    pulsar('#med-iniciar')
    pulsar('#pr-stop')
    assert p.evaluate('state.enfoque.practicas.length') == 1
    p.evaluate("""() => {
      state.habits = [{ id:'mi-rutina', rutina:true, nombre:'Mi meditación' },
          { id:'mi-paso',nombre:'Mi paso',padre:'mi-rutina',dias:[1],horas:['06:35'],min:8,
           modo:'check',meta:1,creado:today(),beneficios:[],contras:[] }];
      save();
    }""")
    p.goto(APP + 'bienestar')
    pulsar('#bw-meditacion')
    expect(panel).to_contain_text('Mi meditación')
    expect(panel.locator('#med-guardar')).to_have_count(0)
    pulsar('#med-personal')
    expect(p.locator('#rut-semana')).to_be_visible()
    assert p.evaluate('state.habits.map(x=>x.id)') == ['mi-rutina','mi-paso']
    assert not errores, errores
    print(ancho, 'meditación, horario, práctica guiada y rutina previa sin duplicados')
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        with pw.chromium.launch(executable_path=which('chromium')) as browser:
            for ancho in (320, 1200):
                probar(browser, ancho)
