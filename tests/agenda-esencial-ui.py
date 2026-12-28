"""La agenda de hoy prioriza los pendientes sin perder controles ni datos."""
from pathlib import Path
from shutil import which
from playwright.sync_api import expect, sync_playwright

HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
APP = 'https://app.test/?v=agenda'


def probar(browser, ancho):
    movil = ancho < 600
    p = browser.new_page(viewport={'width':ancho, 'height':844}, locale='es-VE',
                         color_scheme='dark' if ancho == 320 else 'light',
                         timezone_id='America/Caracas', service_workers='block',
                         is_mobile=movil, has_touch=movil)
    p.set_default_timeout(8000)
    errores = []
    p.on('pageerror',lambda error: errores.append(str(error)))
    p.route('**/*', lambda r: r.fulfill(body=HTML,content_type='text/html')
            if r.request.url == APP else r.fulfill(json={}))
    p.add_init_script("localStorage.setItem('habit-solo-local','1')")
    p.clock.set_fixed_time('2026-12-14T19:20:00Z')
    p.goto(APP)
    p.evaluate("""() => {
      Object.assign(state.enfoque.agendaHoy, {
        organizado:Date.now(), ocultos:['sueno:bajar'],
        items:[
          ...Array.from({length:8},(_,i) => ({
            id:'t'+i, t:'Lectura '+i, tipo:'libre', h:String(6+i).padStart(2,'0')+':00',
            min:25, hecho:true
          })),
          {id:'cita',t:'Confirmar la cita del jueves',tipo:'libre',h:'10:10',min:15},
          {id:'clase',t:'Repasar estadística',tipo:'libre',h:'15:00',min:50},
          {id:'fruta',t:'Comprar fruta',tipo:'libre',h:'16:00',min:20},
          {id:'ensayo',t:'Practicar guitarra',tipo:'libre',h:'18:00',min:30}
        ]
      });
      save();
    }""")
    p.reload()

    def tocar(control):
        control.tap() if movil else control.click()

    def sin_desborde():
        assert p.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
        assert tablero.evaluate('n=>n.scrollWidth <= n.clientWidth+1')

    detalles = p.locator('#ag-detalles')
    tablero = p.locator('#ag-tablero-hoy')
    clase = tablero.locator('[data-id=clase]')
    hechas = tablero.locator('.ag-terminadas summary')
    filas = tablero.locator('.ag-it:visible')
    expect(detalles).to_have_attribute('aria-expanded','false')
    expect(p.locator('.ag-fecha-breve')).to_have_text('Hoy · 14 dic')
    expect(p.locator('#ag-add')).to_be_in_viewport()
    expect(filas).to_have_count(4)
    expect(hechas).to_have_text('Completadas (8)')
    expect(p.locator('#seg-actividad')).to_have_text('Repasar estadística')
    expect(clase).to_be_in_viewport(ratio=1)
    # El encabezado fijo conserva la actividad a la vista al recorrer las completadas.
    hechas.scroll_into_view_if_needed()
    expect(hechas).to_be_in_viewport(ratio=1)
    expect(p.locator('#seg-actividad')).to_be_in_viewport(ratio=1)
    expect(clase.locator('.ag-intervalo-corto')).to_have_text('3:00 PM–3:50 PM')
    expect(tablero.locator('[data-asa-visual]:visible')).to_have_count(4)
    for selector in ['.ag-accesos','.ag-av','.ag-destino','#ag-foco','#ag-salto','.ag-cuenta-hoy',
                     '.ag-desliza','.ag-pie-hoy','.ag-origen','.duracion-nombre']:
        expect(p.locator('.ag-simple '+selector+':visible' if selector!='#ag-salto'
                         else '#ag-salto:visible')).to_have_count(0)
    sin_desborde()
    tocar(hechas)
    expect(filas).to_have_count(12)
    tocar(hechas)
    tocar(clase.locator('.ag-intervalo-corto'))
    expect(clase.locator('.ag-cerrar-hora')).to_be_visible()
    expect(clase.locator('.ag-quitar-hoy')).to_be_hidden()
    expect(clase.locator('.ag-pomodoro')).to_be_hidden()
    fin = clase.locator('[name=fin]')
    fin.fill('15:52')
    expect(clase.locator('.ag-cerrar-hora')).to_be_hidden()
    tocar(clase.locator('[type=reset]'))
    expect(fin).to_be_hidden()
    tocar(clase.locator('.ag-intervalo-corto'))
    expect(fin).to_have_value('15:50')
    fin.fill('15:55')
    tocar(detalles)
    expect(p.locator('.ag-accesos')).to_be_visible()
    expect(p.locator('#ag-salto')).to_be_visible()
    expect(filas).to_have_count(12)
    expect(tablero.locator('.ag-it').first).to_have_attribute('data-id','t0')
    expect(fin).to_have_value('15:55')
    tocar(detalles)
    expect(fin).to_have_value('15:55')
    tocar(clase.locator('[data-horario] [type=submit]'))
    p.reload()
    expect(clase.locator('.ag-intervalo-corto')).to_have_text('3:00 PM–3:55 PM')
    tocar(clase.locator('.ag-play'))
    expect(clase.locator('.ag-play')).to_have_attribute('data-estado','corre')
    sin_desborde()
    tocar(clase.locator('.ag-play'))
    expect(clase.locator('.ag-play')).to_have_attribute('data-estado','pausa')
    p.evaluate('window.temp.dejar()')
    tocar(clase.locator('.ag-mas-fila'))
    expect(clase.locator('.ag-quitar-hoy')).to_be_visible()
    expect(clase.locator('.duracion-nombre')).to_contain_text('55 min')
    tocar(clase.locator('.ag-mas-fila'))
    tocar(clase.locator('.ag-box'))
    expect(hechas).to_have_text('Completadas (9)')
    expect(clase).to_be_hidden()
    tocar(hechas)
    tocar(clase.locator('.ag-box'))
    expect(hechas).to_have_text('Completadas (8)')
    expect(clase).to_be_visible()
    tocar(detalles)
    p.reload()
    expect(detalles).to_have_attribute('aria-expanded','true')
    expect(p.locator('.ag-editar-horas')).to_be_visible()
    tocar(detalles)
    p.reload()
    expect(filas).to_have_count(4)
    tocar(p.locator('[data-agd="1"]').first)
    expect(detalles).to_be_hidden()
    p.goto(APP)
    p.evaluate("""() => {
      const a = state.enfoque.agendaHoy;
      a.items.forEach(i=>i.hecho=true);
      save(); renderAll();
    }""")
    expect(hechas).to_have_text('Completadas (12)')
    expect(filas).to_have_count(0)
    tocar(hechas)
    expect(filas).to_have_count(12)
    p.evaluate("""() => {
      state.enfoque.agendaHoy.items = [];
      save(); renderAll();
    }""")
    expect(p.locator('#ag-add')).to_be_visible()
    expect(hechas).to_have_count(0)
    expect(tablero.locator('.ag-libre')).to_be_visible()
    sin_desborde()
    assert not errores, errores
    print(ancho, 'lista, completadas, horario, temporizador, detalles, recarga y día vacío',flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw, pw.chromium.launch(executable_path=which('chromium')) as browser:
        for ancho in [320,390,1280]:
            probar(browser,ancho)
