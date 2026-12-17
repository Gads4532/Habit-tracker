"""Al guardar un intervalo cambia el reloj activo, conservando el tiempo trabajado."""
from pathlib import Path
from shutil import which
from playwright.sync_api import expect, sync_playwright

URL = 'https://app.test/?v=agenda'
HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()


def probar(browser, ancho):
    movil = ancho < 600
    p = browser.new_page(viewport={'width': ancho, 'height': 850}, timezone_id='America/Caracas',
                         is_mobile=movil, has_touch=movil, service_workers='block')
    p.set_default_timeout(8000)
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url == URL else r.fulfill(json={}))
    p.clock.install(time='2026-12-10T15:34:00Z')
    p.goto(URL)
    p.clock.pause_at('2026-12-10T15:35:00Z')
    p.evaluate("""() => {
      state.habits = [{ id:'r', rutina:true, nombre:'Preparar la clase' },
        ...[0,1].map(i => ({
          id:'h'+i, nombre:'Paso '+(i+1), padre:'r', orden:i, modo:'check', meta:1, min:10,
          dias:[0,1,2,3,4,5,6], horas:i ? [] : ['16:00'], creado:today(), beneficios:[], contras:[]
        }))];
      Object.assign(state.enfoque.agendaHoy, {
        items:[{id:'a',t:'Estudio Persona y Organización',tipo:'libre',min:60,h:'11:35'}],
        organizado:Date.now(), ocultos:['sueno:bajar']
      });
      save();
    }""")
    p.reload()
    lista = p.locator('.ag-tablero')
    fila = lista.locator('[data-id="a"]')
    play = fila.locator('[data-ag-play]')
    rutina = lista.locator('[data-rut="r"]')
    pasos = rutina.locator('.ag-sub')

    def pulsar(el):
        el.tap() if movil else el.click()

    def reloj():
        return p.evaluate('window.temp.estado()')

    def guardar(el, inicio=None, fin=None):
        form = el.locator('[data-horario]')
        if form.is_hidden():
            pulsar(el.locator('.ag-mas-fila'))
        if inicio:
            form.locator('[name=inicio]').fill(inicio)
        if fin:
            form.locator('[name=fin]').fill(fin)
        pulsar(form.locator('[type=submit]'))

    def comprobar(boton, minutos, trabajados, pausa=False):
        t = reloj()
        esperado = minutos * 60 - trabajados
        assert t and t['quedan'] == esperado and bool(t.get('pausa')) == pausa, t
        assert t['min'] + t['ext'] == minutos, t
        mm, ss = divmod(esperado, 60)
        hh, resto = divmod(mm, 60)
        formato = f'{hh}:{resto:02}:{ss:02}' if hh else f'{mm}:{ss:02}'
        for el in [boton.locator('[data-temp-play]'), p.locator('#temp-chip .tc-l')]:
            texto = el.inner_text()
            assert texto.endswith(formato), texto
        assert lista.evaluate('el => el.scrollWidth <= el.clientWidth + 1')

    # Tras 17 s, la fila de la captura pasaba a 3 h pero el reloj seguía en 59:43.
    pulsar(play)
    p.clock.fast_forward(17000)
    comprobar(play, 60, 17)
    anterior = p.evaluate("localStorage.getItem(claveCuenta('habit-enfoque-local'))")
    guardar(fila, fin='14:35')
    expect(fila.locator('.ag-tema')).to_contain_text('3 h')
    comprobar(play, 180, 17)
    if ancho == 390:
        # La versión 2.36.6 guardaba el intervalo de 3 h pero dejaba el reloj de 1 h.
        p.evaluate("x => localStorage.setItem(claveCuenta('habit-enfoque-local'), x)", anterior)
    p.reload()
    comprobar(play, 180, 17)

    # Mover ambas horas conserva la duración y el tiempo que ya se trabajó.
    guardar(fila, inicio='12:05')
    expect(fila.locator('[name=fin]')).to_have_value('15:05')
    comprobar(play, 180, 17)
    pulsar(play)
    p.clock.fast_forward(90000)
    guardar(fila, fin='12:25')
    comprobar(play, 20, 17, pausa=True)
    pulsar(fila.locator('[data-ag-mas]'))
    expect(fila.locator('[name=fin]')).to_have_value('12:30')
    comprobar(play, 25, 17, pausa=True)
    p.reload()
    comprobar(play, 25, 17, pausa=True)
    pulsar(play)
    p.clock.fast_forward(43000)
    comprobar(play, 25, 60)
    guardar(fila, fin='12:07')
    comprobar(play, 2, 60)
    p.clock.fast_forward(61000)
    expect(p.locator('#sheet-body')).to_contain_text('Se cumplió el tiempo')
    pulsar(p.locator('#tm-x'))

    # El reloj sigue a su paso incluso al tocar la hora de otra actividad.
    pulsar(rutina.locator('.t[data-exp]').first)
    paso = pasos.first.locator('[data-ag-play]')
    pulsar(paso)
    p.clock.fast_forward(120000)
    guardar(fila, fin='12:45')
    comprobar(paso, 10, 120)
    guardar(pasos.first, fin='16:25')
    comprobar(paso, 25, 120)
    assert reloj()['ref'] == 'h0'
    expect(pasos.last.locator('[name=inicio]')).to_have_value('16:25')
    expect(pasos.last.locator('[name=fin]')).to_have_value('16:35')
    pulsar(p.locator('[data-agd="1"]').first)
    manana = p.locator('.ag-rut-dia').filter(has_text='Preparar la clase')
    expect(manana.locator('.ag-rut-horas')).to_have_text('4:00 PM–4:20 PM')
    assert reloj()['quedan'] == 23 * 60
    assert not errores, errores
    print(ancho, 'sincronización al guardar, pausa, recarga, +5, fin, subhábito y mañana', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which('chromium'))
        try:
            for ancho in [320, 390, 1280]:
                probar(browser, ancho)
        finally:
            browser.close()
