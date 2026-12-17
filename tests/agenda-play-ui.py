"""Temporizadores de actividades, subhábitos individuales y rutina completa en Hoy."""
from pathlib import Path
import re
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
    p.clock.install(time='2026-12-10T10:00:00Z')
    p.goto(URL)
    p.evaluate("""() => {
      state.habits = [{ id:'r', rutina:true, nombre:'Rutina matutina' },
        ...[2,3].map((min,i) => ({
          id:'h'+i, nombre:'Paso '+(i+1), padre:'r', orden:i, modo:'check', meta:1, min,
          dias:[0,1,2,3,4,5,6], horas:i ? [] : ['06:20'], creado:today(), beneficios:[], contras:[]
        }))];
      const a = state.enfoque.agendaHoy;
      a.items = [{id:'sola',t:'Preparar materiales',tipo:'libre',min:4,h:'06:15'}];
      a.organizado = Date.now();
      a.ocultos = ['sueno:bajar'];
      save();
    }""")
    p.reload()
    tablero = p.locator('.ag-tablero')
    actividad = tablero.locator('[data-id="sola"] [data-ag-play]')
    rutina = tablero.locator('[data-rut="r"]')
    pasos = rutina.locator('.ag-sub')

    def pulsar(el):
        el.tap() if movil else el.click()

    def estado():
        return p.evaluate('window.temp.estado()')

    def iniciar(boton, minutos):
        pulsar(boton)
        t = estado()
        assert t and t['min'] == minutos and t['fin'] - t['ini'] == minutos * 60000, t
        assert 0 < t['quedan'] <= minutos * 60 and not t.get('pausa'), t
        expect(boton).to_have_accessible_name(re.compile(r'^Pausar\b'))
        expect(p.locator('#temp-chip')).to_be_visible()
        expect(p.locator('#sheet-body')).to_be_hidden()
        assert p.evaluate('state.enfoque.agendaHoy.items.every(i => !i.hecho)')
        assert tablero.evaluate('el => el.scrollWidth <= el.clientWidth + 1')
        return t

    def terminar_sin_marcar(t):
        p.clock.fast_forward(1000 * (t['quedan'] + 2))
        expect(p.locator('#sheet-body')).to_contain_text('Se cumplió el tiempo')
        fin = estado()
        assert fin['id'] == t['id'] and fin['quedan'] == 0 and fin['avisado'], fin
        pulsar(p.locator('#tm-x'))
        assert estado() is None
        expect(p.locator('#temp-chip')).to_be_hidden()

    def pausa_y_reanudacion(boton):
        pulsar(boton)
        pausa = estado()
        assert pausa.get('pausa') and pausa['quedan'] > 0, pausa
        expect(boton).to_have_accessible_name(re.compile(r'^Reanudar\b'))
        # Dejar pasar más que la duración original no agota el tiempo en pausa.
        p.reload()
        p.clock.fast_forward(5 * 60000)
        assert estado()['quedan'] == pausa['quedan']
        expect(p.locator('#sheet-body')).to_be_hidden()
        expect(boton).to_have_accessible_name(re.compile(r'^Reanudar\b'))
        pulsar(boton)
        assert not estado().get('pausa')
        expect(boton).to_have_accessible_name(re.compile(r'^Pausar\b'))
        p.clock.fast_forward(10000)
        assert 0 < estado()['quedan'] <= pausa['quedan'] - 9

    t = iniciar(actividad, 4)
    assert t['id'] == 'sola' and not t.get('cad')
    p.clock.fast_forward(30000)
    assert 0 < estado()['quedan'] <= t['quedan'] - 29
    pausa_y_reanudacion(actividad)
    terminar_sin_marcar(estado())

    # Arrancar otra cuenta atrás no borra el intervalo en edición. Una vez
    # guardado, el siguiente inicio sí debe tomar los minutos nuevos.
    form = tablero.locator('[data-horario="sola"]')
    fin = form.locator('[name=fin]')
    pulsar(tablero.locator('[data-id="sola"] .ag-intervalo-corto'))
    fin.fill('06:22')
    t = iniciar(actividad, 4)
    expect(fin).to_have_value('06:22')
    pulsar(actividad)
    expect(fin).to_have_value('06:22')
    pulsar(form.locator('[type=submit]'))
    assert estado()['pausa']
    p.evaluate('window.temp.dejar()')
    p.reload()
    t = iniciar(actividad, 7)
    expect(fin).to_have_value('06:22')
    p.evaluate('window.temp.dejar()')

    for i, minutos in enumerate([2, 3]):
        if not pasos.count():
            pulsar(rutina.locator('.t[data-exp]').first)
        paso = pasos.nth(i).locator('[data-ag-play]')
        t = iniciar(paso, minutos)
        assert t['ref'] == 'h' + str(i) and not t.get('cad'), t
        if i == 0:
            # La cabecera y la fila deben manejar el mismo reloj.
            chip = p.locator('#temp-chip')
            pausa = p.locator('#tm-pausa')
            pulsar(chip)
            expect(pausa).to_contain_text('Pausar')
            pulsar(pausa)
            expect(pausa).to_contain_text('Reanudar')
            detenido = estado()
            p.clock.fast_forward(30000)
            assert estado()['quedan'] == detenido['quedan']
            pulsar(p.locator('#tm-seguir'))
            expect(chip).to_have_accessible_name(re.compile('en pausa'))
            expect(paso).to_have_accessible_name(re.compile(r'^Reanudar\b'))
            pulsar(chip)
            pulsar(pausa)
            expect(pausa).to_contain_text('Pausar')
            pulsar(p.locator('#tm-seguir'))
            expect(paso).to_have_accessible_name(re.compile(r'^Pausar\b'))
            assert not estado().get('pausa')
        terminar_sin_marcar(estado())
        expect(rutina).to_contain_text('0 de 2')

    # Solo iniciar la rutina completa debe encadenar los pasos.
    p.reload()
    toda = rutina.locator('[data-ag-play-rut]')
    t = iniciar(toda, 2)
    assert t['ref'] == 'h0' and t['cad']['key'] == 'rutina:r', t
    pausa_y_reanudacion(toda)
    p.clock.fast_forward(1000 * (estado()['quedan'] + 2))
    segundo = estado()
    assert segundo['ref'] == 'h1' and segundo['min'] == 3 and segundo['cad']['i'] == 1, segundo
    assert not errores, errores
    print(ancho, 'actividad, pausa, recarga, reanudación, fin, subhábitos y rutina', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which('chromium'))
        try:
            for ancho in [320, 390, 1280]:
                probar(browser, ancho)
        finally:
            browser.close()
