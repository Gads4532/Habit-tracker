"""Comprueba el horario completo de la rutina y la persistencia de los pasos de cada día."""
from pathlib import Path
from shutil import which
from playwright.sync_api import expect, sync_playwright

URL = 'https://app.test/?v=agenda'
HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()


def probar(browser, ancho):
    movil = ancho < 600
    p = browser.new_page(viewport={'width': ancho, 'height': 850}, timezone_id='America/Caracas',
                         is_mobile=movil, has_touch=movil, service_workers='block')
    errores = []
    p.set_default_timeout(10000)
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url == URL else r.fulfill(json={}))
    p.clock.set_fixed_time('2026-12-10T10:00:00Z')
    p.goto(URL)
    p.evaluate("""() => {
      state.habits = [{ id:'r', rutina:true, nombre:'Rutina matutina' },
        ...[2,3,4,3].map((min,i) => ({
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
    bloque = rutina.locator('.ag-fila-controles [data-horario]').first

    def pulsar(el):
        el.tap() if movil else el.click()

    def tramo(form, inicio, fin):
        expect(form.locator('[name=inicio]')).to_have_value(inicio)
        expect(form.locator('[name=fin]')).to_have_value(fin)

    def mostrar(form):
        if not form.is_visible():
            pulsar(form.locator('xpath=..').locator('.ag-intervalo-corto'))

    def cambiar(form, inicio, fin):
        mostrar(form)
        form.locator('[name=inicio]').fill(inicio)
        form.locator('[name=fin]').fill(fin)
        pulsar(form.locator('[type=submit]'))

    def pasos(inicios):
        assert p.evaluate("""state.enfoque.agendaHoy.items.filter(x=>x.tipo==='habito')
          .sort((a,b)=>a.ref.localeCompare(b.ref)).map(x=>x.h)""") == inicios

    tramo(bloque, '06:20', '06:32')
    cambiar(bloque, '07:10', '07:30')
    tramo(bloque, '07:10', '07:30')
    p.reload()
    tramo(bloque, '07:10', '07:30')
    pasos(['07:10','07:12','07:15','07:19'])
    # El intervalo reservado aparece también en el editor, incluidos los minutos libres.
    mostrar(bloque)
    pulsar(rutina.locator('[data-rutina-editar]'))
    expect(p.locator('#rut-dia-inicio')).to_have_value('07:10')
    expect(p.locator('#rut-dia-fin')).to_have_value('07:30')
    p.locator('#rut-dia-inicio').fill('08:00')
    pulsar(p.locator('#rut-dia-guardar'))
    tramo(bloque, '08:00', '08:20')
    cambiar(bloque,'08:30','08:45')
    p.reload()
    tramo(bloque, '08:30', '08:45')
    pulsar(rutina.locator('.t[data-exp]').first)
    hijo = rutina.locator('[data-ref=h1] [data-horario]')
    tramo(hijo,'08:32','08:35')
    cambiar(hijo, '08:34', '08:40')
    pasos(['08:30','08:34','08:40','08:44'])
    p.reload()
    tramo(bloque, '08:30', '08:47')
    pasos(['08:30','08:34','08:40','08:44'])
    mostrar(bloque)
    pulsar(bloque.locator('[data-mover-franja]'))
    mover = p.locator('#ag-mover-franja')
    pulsar(mover.locator('[data-franja=Tarde]'))
    mover.locator('[name=hora]').fill('14:20')
    pulsar(mover.locator('[type=submit]'))
    tramo(bloque,'14:20','14:37')
    pasos(['14:20','14:24','14:30','14:34'])
    asa = rutina.locator('.ag-fila-controles [data-asa-visual]').first
    asa.evaluate("el => el.scrollIntoView({block:'center'})")
    origen = asa.bounding_box()
    hueco = p.locator('.ag-tablero [aria-label="Noche"] .ag-destino').bounding_box()
    x, y = origen['x'] + origen['width']/2, origen['y'] + origen['height']/2
    fin = hueco['y'] + hueco['height']/2
    assert 0 < y < fin < 850, (origen, hueco)
    if movil:
        sesion = p.context.new_cdp_session(p)
        def dedo(tipo, cy=None):
            puntos = [] if cy is None else [{'x':x, 'y':cy}]
            sesion.send('Input.dispatchTouchEvent', {'type':tipo, 'touchPoints':puntos})
        dedo('touchStart', y)
        dedo('touchMove', fin)
    else:
        p.mouse.move(x, y)
        p.mouse.down()
        p.mouse.move(x, fin)
    expect(p.locator('.ag-tarjeta-arrastre')).to_contain_text('Noche · 8:00 PM')
    if movil:
        dedo('touchEnd')
    else:
        p.mouse.up()
    p.reload()
    tramo(bloque,'20:00','20:17')
    pasos(['20:00','20:04','20:10','20:14'])
    # Un minuto por paso es el mínimo. No se guarda un intervalo inválido.
    cambiar(bloque, '21:00', '21:01')
    expect(bloque.locator('[type=submit]')).to_be_visible()
    expect(bloque.locator('[data-reparto]')).to_contain_text('al menos 4 min')
    cambiar(bloque, '23:50', '00:12')
    expect(bloque.locator('[data-reparto]')).to_contain_text('antes de medianoche')
    p.reload()
    tramo(bloque,'20:00','20:17')
    pulsar(p.locator('[data-agd="1"]').first)
    manana = p.locator('.ag-rut-dia').filter(has_text='Rutina matutina')
    expect(manana.locator('.ag-rut-horas')).to_contain_text('6:20 AM')
    pulsar(manana.locator('summary'))
    pulsar(manana.locator('[data-rutina-editar]').first)
    p.locator('#rut-dia-inicio').fill('07:00')
    p.locator('#rut-dia-fin').fill('07:45')
    pulsar(p.locator('#rut-dia-guardar'))
    expect(manana.locator('.ag-rut-horas')).to_have_text('7:00 AM–7:45 AM')
    p.reload()
    tramo(bloque,'20:00','20:17')
    pulsar(p.locator('[data-agd="1"]').first)
    expect(manana.locator('.ag-rut-horas')).to_have_text('7:00 AM–7:45 AM')
    pulsar(p.locator('[data-agd="0"]').first)
    asa.press('ArrowRight')
    p.reload()
    tramo(bloque,'','')
    pasos(['','','',''])
    asa.press('ArrowLeft')
    p.reload()
    tramo(bloque,'20:00','20:15')
    mostrar(bloque)
    bloque.locator('[name=fin]').fill('20:08')
    expect(bloque.locator('[data-reparto]')).to_contain_text('Solo para este día')
    pulsar(bloque.locator('[type=submit]'))
    p.reload()
    tramo(bloque,'20:00','20:08')
    pasos(['20:00','20:01','20:04','20:06'])
    mostrar(bloque)
    pulsar(rutina.locator('[data-rutina-editar]'))
    p.locator('#rut-dia-fin').fill('20:04')
    expect(p.locator('#rut-dia-resumen')).to_contain_text('1 · 1 · 1 · 1 min')
    pulsar(p.locator('#rut-dia-guardar'))
    p.reload()
    tramo(bloque,'20:00','20:04')
    pasos(['20:00','20:01','20:02','20:03'])
    assert p.evaluate("state.habits.filter(h=>h.padre==='r').map(h=>h.min)") == [2,3,4,3]
    pulsar(p.locator('[data-agd="1"]').first)
    expect(manana.locator('.ag-rut-horas')).to_have_text('7:00 AM–7:45 AM')
    assert not errores, errores
    print(ancho, 'horario de rutina, pasos, movimiento y recarga por fecha', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which('chromium'))
        try:
            for ancho in [390,1280]:
                probar(browser,ancho)
        finally:
            browser.close()
