"""Sumar tiempo al reloj actualiza el intervalo de hoy y los pasos encadenados."""
from pathlib import Path
from shutil import which
from playwright.sync_api import expect, sync_playwright

URL = 'https://app.test/?v=agenda'
HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()


def probar(browser, ancho, *, explicita=False, en_cadena=False):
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
      state.habits = [{ id:'r', rutina:true, nombre:'Preparar la clase' },
        ...[2,3].map((min,i) => ({
          id:'h'+i, nombre:'Paso '+(i+1), padre:'r', orden:i, modo:'check', meta:1, min,
          dias:[0,1,2,3,4,5,6], horas:i ? [] : ['07:10'], creado:today(), beneficios:[], contras:[]
        }))];
      Object.assign(state.enfoque.agendaHoy, {
        items:[{id:'a',t:'Lectura',tipo:'libre',min:4,h:'06:00'}],
        organizado:Date.now(), ocultos:['sueno:bajar']
      });
      save();
    }""")
    p.reload()
    lista = p.locator('.ag-tablero')
    fila = lista.locator('[data-id="a"]')
    play = fila.locator('[data-ag-play]')
    rutina = lista.locator('[data-rut="r"]')
    bloque = rutina.locator('.ag-fila-controles [data-horario]')
    pasos = rutina.locator('.ag-sub')

    def pulsar(el):
        el.tap() if movil else el.click()

    def reloj():
        return p.evaluate('window.temp.estado()')

    def tramo(el, inicio, fin):
        expect(el.locator('[name=inicio]')).to_have_value(inicio)
        expect(el.locator('[name=fin]')).to_have_value(fin)

    def ampliar(boton, total):
        antes = reloj()
        pulsar(boton)
        t = reloj()
        assert t['id'] == antes['id'] and t['min'] + t['ext'] == total, t
        assert t.get('pausa') == antes.get('pausa'), t
        if antes['quedan']:
            assert t['fin'] - antes['fin'] == 5 * 60000, (antes, t)
        assert lista.evaluate('el => el.scrollWidth <= el.clientWidth + 1')
        return t

    # La hora inicial es fija. El tiempo ya transcurrido cuenta para el total.
    pulsar(play)
    p.clock.fast_forward(60000)
    if explicita:
        # Editar otra fila no debe impedir que se vea el nuevo intervalo.
        pulsar(rutina.locator('.ag-fila-controles > .ag-intervalo-corto'))
        bloque.locator('[name=fin]').fill('07:18')
    t = ampliar(fila.locator('[data-ag-mas]'), 9)
    assert 0 < t['quedan'] <= 8 * 60, t
    tramo(fila, '06:00', '06:09')
    expect(fila.locator('.ag-tema')).to_contain_text('9 min')
    if explicita:
        tramo(bloque, '07:10', '07:18')
        expect(bloque.locator('[type=submit]')).to_be_visible()
        pulsar(bloque.locator('[type=reset]'))
        tramo(bloque, '07:10', '07:15')
    pulsar(play)
    pausa = reloj()
    assert pausa['pausa']
    pulsar(p.locator('#temp-chip'))
    t = ampliar(p.locator('#tm-mas'), 14)
    assert t['quedan'] == pausa['quedan'] + 300, t
    p.reload()
    p.clock.fast_forward(60000)
    assert reloj()['quedan'] == t['quedan'] and reloj()['pausa']
    tramo(fila, '06:00', '06:14')
    pulsar(play)
    p.clock.fast_forward(1000 * (reloj()['quedan'] + 2))
    expect(p.locator('#sheet-body')).to_contain_text('Se cumplió el tiempo')
    t = ampliar(p.locator('#tm-mas'), 19)
    assert 0 < t['quedan'] <= 300 and not t.get('avisado'), t
    p.evaluate('window.temp.dejar()')
    p.reload()
    tramo(fila, '06:00', '06:19')
    expect(fila.locator('.ag-tema')).to_contain_text('19 min')
    if ancho == 320:
        # Los minutos restantes se suman a los ya trabajados. Un valor fuera
        # del límite no debe dejar el reloj y la agenda con finales distintos.
        pulsar(play)
        p.clock.fast_forward(120000)
        pulsar(play)
        pulsar(p.locator('#temp-chip'))
        pulsar(p.locator('[data-tm-q-otra]'))
        p.locator('#tm-aj-n').fill('8')
        pulsar(p.locator('#tm-aj-usar'))
        assert reloj()['quedan'] == 480
        tramo(fila, '06:00', '06:10')
        expect(p.locator('#tm-intervalo')).to_contain_text('6:00 AM–6:10 AM')
        pulsar(p.locator('[data-tm-q-otra]'))
        p.locator('#tm-aj-n').fill('720')
        pulsar(p.locator('#tm-aj-usar'))
        expect(p.locator('#tm-error')).to_contain_text('12 horas')
        assert reloj()['quedan'] == 480
        tramo(fila, '06:00', '06:10')
        p.evaluate('window.temp.dejar()')

    # Un paso puede depender del anterior o pertenecer a un intervalo de hoy.
    tramo(bloque, '07:10', '07:15')
    hora = '08' if explicita else '07'
    if explicita:
        pulsar(rutina.locator('.ag-fila-controles > .ag-intervalo-corto'))
        bloque.locator('[name=inicio]').fill('08:10')
        bloque.locator('[name=fin]').fill('08:15')
        pulsar(bloque.locator('[type=submit]'))
        tramo(bloque, '08:10', '08:15')
    pulsar(rutina.locator('.t[data-exp]').first)
    tramo(pasos.first, hora + ':10', hora + ':12')
    tramo(pasos.last, hora + ':12', hora + ':15')
    if en_cadena:
        pulsar(rutina.locator('[data-ag-play-rut]'))
        t = ampliar(rutina.locator('.ag-fila-controles [data-ag-mas]'), 7)
        assert t['cad']['key'] == 'rutina:r', t
    else:
        pulsar(pasos.first.locator('[data-ag-play]'))
        t = ampliar(pasos.first.locator('[data-ag-mas]'), 7)
        assert not t.get('cad'), t
    assert t['ref'] == 'h0', t
    tramo(pasos.first, hora + ':10', hora + ':17')
    tramo(pasos.last, hora + ':17', hora + ':20')
    tramo(bloque, hora + ':10', hora + ':20')
    p.reload()
    tramo(bloque, hora + ':10', hora + ':20')
    assert p.evaluate("""state.enfoque.agendaHoy.items.filter(x => x.tipo==='habito')
      .sort((a,b)=>a.ref.localeCompare(b.ref)).map(x=>[x.h,x.min])""") == [
        [hora + ':10', 7], [hora + ':17', 3]]
    assert p.evaluate("state.habits.filter(h=>h.padre==='r').map(h=>h.min)") == [2,3]
    if en_cadena:
        # La cadena espera a que se cumpla la ampliación para pasar al segundo.
        p.clock.fast_forward(3 * 60000)
        assert reloj()['ref'] == 'h0'
        p.clock.fast_forward(1000 * (reloj()['quedan'] + 2))
        assert reloj()['ref'] == 'h1' and reloj()['min'] == 3
    p.evaluate('window.temp.dejar()')
    pulsar(p.locator('[data-agd="1"]').first)
    manana = p.locator('.ag-rut-dia').filter(has_text='Preparar la clase')
    expect(manana.locator('.ag-rut-horas')).to_have_text('7:10 AM–7:15 AM')
    assert not errores, errores
    print(ancho, 'ampliación, pausa, recarga, fin, pasos y horario habitual', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which('chromium'))
        try:
            probar(browser, 320)
            probar(browser, 390, explicita=True)
            probar(browser, 1280, en_cadena=True)
        finally:
            browser.close()
