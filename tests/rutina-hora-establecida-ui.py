"""Marcar pasos por la tarde no cambia el intervalo que se reservó por la mañana."""
from pathlib import Path
from shutil import which

from playwright.sync_api import expect, sync_playwright


URL = 'https://app.test/?v=agenda'
HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()


def probar(browser, ancho, semanal):
    movil = ancho < 600
    p = browser.new_page(viewport={'width': ancho, 'height': 850}, timezone_id='America/Caracas',
                         is_mobile=movil, has_touch=movil, service_workers='block', reduced_motion='reduce')
    p.set_default_timeout(6000)
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url == URL else r.fulfill(json={}))
    p.clock.set_fixed_time('2026-12-14T10:00:00Z')
    p.goto(URL)
    p.evaluate("""() => {
      state.habits = [{ id:'r', rutina:true, nombre:'Rutina matutina' },
        ...[10,15,10,10].map((min,i) => ({
          id:'h'+i, nombre:'Paso '+(i+1), padre:'r', orden:i, modo:'check', meta:1, min,
          dias:[0,1,2,3,4,5,6], horas:i ? [] : ['06:20'], creado:today(), beneficios:[], contras:[]
        }))];
      const a = state.enfoque.agendaHoy;
      a.items = []; a.organizado = Date.now(); a.ocultos = ['sueno:bajar'];
      save();
    }""")
    p.reload()
    p.locator('#ag-detalles').click()
    rutina = p.locator('.ag-tablero [data-rut="r"]')
    titulo = rutina.locator('.t[data-exp]')
    controles = rutina.locator('.ag-fila-controles')

    def pulsar(el):
        el.tap() if movil else el.click()

    def comprobar(n):
        expect(titulo).to_contain_text('Rutina matutina · 45 min')
        expect(titulo).to_contain_text(f'{n} de 4')
        horas = controles.locator('.ag-hora-fija time')
        if horas.count():
            expect(horas).to_have_text([inicio, fin])
            expect(horas.first).to_be_visible()
            expect(horas.last).to_be_visible()
        else:
            rango = controles.locator('.ag-intervalo-corto')
            expect(rango).to_be_visible()
            expect(rango).to_have_text(inicio + '–' + fin)
        expect(rutina.locator('xpath=ancestor::section[@aria-label][1]')).to_have_attribute('aria-label', 'Mañana')

    inicio, fin = '6:20 AM', '7:05 AM'
    comprobar(0)
    if semanal:
        pulsar(p.get_by_role('button', name='Editar horas', exact=True))
        pulsar(p.locator('#ag-panel-horas [data-semana-abrir="r"]'))
        lunes = p.locator('#rut-semana [data-semana-dia="0"]')
        lunes.locator('[name=inicio]').fill('08:15')
        expect(lunes.locator('[name=fin]')).to_have_value('09:00')
        pulsar(p.locator('#rut-semana-guardar'))
        inicio, fin = '8:15 AM', '9:00 AM'
        comprobar(0)

    # A las 13:27 quedan 20 minutos de trabajo al completar el segundo paso.
    # El reloj real y la duración restante no sustituyen al horario reservado.
    for n in [2, 4]:
        pulsar(titulo)
        for i in [n-2, n-1]:
            minuto = [12, 27, 37, 47][i]
            p.clock.set_fixed_time(f'2026-12-14T17:{minuto}:00Z')
            pulsar(rutina.locator(f'[data-ref=h{i}] [data-chk]'))
            expect(titulo).to_contain_text(f'{i+1} de 4')
        comprobar(n)
        p.reload()
        comprobar(n)
        if n == 2:
            pulsar(titulo)
            tercer_paso = rutina.locator('[data-ref=h2] [data-horario]')
            expect(tercer_paso.locator('[name=inicio]')).to_have_value('08:40' if semanal else '06:45')
            pulsar(titulo)
            if semanal:
                # Una excepción explícita con 5 min de margen sustituye la plantilla.
                marcas = p.evaluate('state.habits.slice(1,3).map(h=>h.hechoEn)')
                pulsar(controles.locator('.ag-intervalo-corto'))
                controles.locator('[name=inicio]').fill('09:10')
                controles.locator('[name=fin]').fill('10:00')
                pulsar(controles.locator('[type=submit]'))
                inicio, fin = '9:10 AM', '10:00 AM'
                comprobar(n)
                p.reload()
                comprobar(n)
                assert p.evaluate('state.habits.slice(1,3).map(h=>h.hechoEn)') == marcas
    assert not errores, errores
    print(ancho, 'horario', 'semanal' if semanal else 'habitual', 'con 0, 2 y 4 pasos hechos y recarga', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw, pw.chromium.launch(executable_path=which('chromium')) as browser:
        probar(browser, 390, False)
        probar(browser, 1280, True)
