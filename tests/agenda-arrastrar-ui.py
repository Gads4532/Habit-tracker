"""Arrastre directo en la agenda compacta, con dedo y ratón, sin abrir opciones."""
from pathlib import Path
from shutil import which

from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
APP = 'https://app.test/?v=agenda'


def probar(browser, ancho):
    movil = ancho < 600
    p = browser.new_page(viewport={'width': ancho, 'height': 844},
                         is_mobile=movil, has_touch=movil,
                         timezone_id='America/Caracas', service_workers='block')
    p.set_default_timeout(8000)
    errores = []
    p.on('pageerror', lambda e: errores.append(e.stack))
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url == APP else r.fulfill(json={}))
    p.add_init_script("localStorage.setItem('habit-solo-local','1')")
    p.clock.set_fixed_time('2026-12-14T19:20:00Z')
    p.goto(APP)
    p.evaluate("""() => {
      Object.assign(state.enfoque.agendaHoy, {
        organizado:Date.now(), ocultos:['sueno:bajar'], items:[
          {id:'leer',t:'Lectura',tipo:'libre',h:'08:15',min:20},
          {id:'clase',t:'Clase de francés',tipo:'libre',h:'09:00',min:25},
          {id:'cita',t:'Confirmar cita',tipo:'libre',h:'10:00',min:10,hecho:true}
        ]
      });
      save();
    }""")
    p.reload()
    tablero = p.locator('#ag-tablero-hoy')
    clase = tablero.locator('[data-id=clase]')
    tarde = tablero.locator('[aria-label=Tarde]')
    sin_hora = tablero.locator('[aria-label="Sin hora"]')
    tarjeta = p.locator('.ag-tarjeta-arrastre')
    sesion = p.context.new_cdp_session(p) if movil else None

    def arrastrar(asa, hasta, etiqueta):
        expect(p.locator('#ag-detalles')).to_have_attribute('aria-expanded', 'false')
        asa.evaluate("e=>e.scrollIntoView({block:'center'})")
        origen = asa.bounding_box()
        assert origen and min(origen['height'], origen['width']) >= 44, origen
        x, y = origen['x'] + origen['width']/2, origen['y'] + origen['height']/2

        def dedo(tipo, cy=None):
            puntos = [] if cy is None else [{'x': x, 'y': cy}]
            sesion.send('Input.dispatchTouchEvent', {'type': tipo, 'touchPoints': puntos})

        if movil:
            dedo('touchStart', y)
        else:
            p.mouse.move(x, y)
            p.mouse.down()
        expect(tarjeta).to_be_visible()
        expect(hasta).to_be_in_viewport()
        caja = hasta.bounding_box()
        fin = caja['y'] + min(20, caja['height']/2)
        if movil:
            for i in range(1, 9):
                dedo('touchMove', y + (fin - y)*i/8)
        else:
            p.mouse.move(x, fin, steps=8)
        expect(tarjeta).to_contain_text(etiqueta)
        dedo('touchEnd') if movil else p.mouse.up()
        expect(tarjeta).to_have_count(0)
        assert tablero.evaluate('el => el.scrollWidth <= el.clientWidth + 1')

    asa = clase.locator('[data-asa-visual]')
    expect(asa).to_have_accessible_name('Mover Clase de francés')
    assert asa.bounding_box()['y'] >= clase.locator('.ag-box').bounding_box()['y'] + 43
    expect(sin_hora).to_be_hidden()
    arrastrar(asa, tablero.locator('[data-id=leer]'), 'Mañana · 7:50 AM')
    expect(tablero.locator('.ag-it').first).to_have_attribute('data-id', 'clase')
    expect(clase.locator('.ag-intervalo-corto')).to_have_text('7:50 AM–8:15 AM')
    arrastrar(asa, tarde.locator('.ag-destino'), 'Tarde · 3:00 PM')
    p.reload()
    expect(tarde.locator('[data-id=clase] .ag-intervalo-corto')).to_have_text('3:00 PM–3:25 PM')
    arrastrar(asa, sin_hora.locator('.ag-destino'), 'Sin hora')
    p.reload()
    expect(sin_hora.locator('[data-id=clase]')).to_be_visible()
    expect(tablero.locator('[data-id=cita] [data-asa-visual]')).to_have_count(0)
    assert p.evaluate("state.enfoque.agendaHoy.items.find(i=>i.id==='clase').min") == 25
    p.evaluate("""() => {
      state.habits=[{id:'r',rutina:true,nombre:'Rutina de lectura'},
        ...['Leer','Tomar notas'].map((nombre,i)=>({
          id:'h'+i,nombre,padre:'r',orden:i,modo:'check',meta:1,dias:[0,1,2,3,4,5,6],
          horas:i===0?['08:00']:[],duracionesHora:{'08:00':20},creado:'2026-11-01'
        }))];
      state.enfoque.agendaHoy.items=[];
      save();
    }""")
    p.reload()
    rutina = tablero.locator('[data-rut=r]')
    arrastrar(rutina.locator('[data-asa-visual]'), tarde.locator('.ag-destino'), 'Tarde · 3:00 PM')
    p.reload()
    expect(tarde.locator('[data-rut=r]')).to_be_visible()
    rutina.locator('.t[data-exp]').click()
    pasos = rutina.locator('.ag-sub')
    arrastrar(pasos.last.locator('.hb-paso-num'), pasos.first, 'Paso 1')
    expect(pasos.first).to_have_attribute('data-ref', 'h1')
    p.reload()
    rutina.locator('.t[data-exp]').click()
    expect(pasos.first).to_have_attribute('data-ref', 'h1')
    expect(pasos.first.locator('.hb-paso-num')).to_have_attribute('aria-label', 'Mover paso 1 · Tomar notas')
    expect(pasos.last.locator('.hb-paso-num')).to_have_attribute('aria-label', 'Mover paso 2 · Leer')
    assert not errores, errores
    print(ancho, 'Orden, franja, hora, rutina y pasos en la vista compacta tras recargar')
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw, pw.chromium.launch(executable_path=which('chromium')) as browser:
        for ancho in [320, 390, 1280]:
            probar(browser, ancho)
