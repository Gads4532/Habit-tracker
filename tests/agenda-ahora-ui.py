"""Agenda con horas, Pomodoro y cambios de vista. Datos y reloj simulados."""
from pathlib import Path
from shutil import which
from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
APP = 'https://app.test/?v=agenda'


def probar(browser, ancho):
    movil = ancho < 600
    p = browser.new_page(viewport={'width': ancho, 'height': 844}, is_mobile=movil,
                         has_touch=movil, color_scheme='dark' if ancho == 320 else 'light',
                         service_workers='block', timezone_id='America/Caracas')
    p.set_default_timeout(7000)
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url == APP else r.fulfill(json={}))
    p.add_init_script("localStorage.setItem('habit-solo-local','1')")
    p.clock.install(time='2026-12-11T14:15:00Z')
    p.goto(APP)
    p.evaluate("""() => {
      Object.assign(state.enfoque.agendaHoy, {
        organizado:Date.now(), ocultos:['sueno:bajar'],
        items:[
          ...Array.from({length:8},(_,n) => ({
            id:'p'+n, t:'Lectura '+n, tipo:'libre', h:'0'+(n<4?6:7)+':'+['00','15','30','45'][n%4],
            min:15, hecho:n!==0
          })),
          {id:'a',tipo:'libre',t:'Preparar la clase',min:76,h:'09:00'},
          {id:'b',tipo:'libre',t:'Llamar a la biblioteca',min:15,h:'10:20'},
          {id:'c',tipo:'libre',t:'Dibujar',min:30,h:'14:30'}
        ]
      });
      state.enfoque.temporizador = {ses:[],accion:15,corto:4,cada:3,largo:12};
      state.habits = [{ id:'r', rutina:true, nombre:'Preparar la mochila' },
        ...[5,5].map((min,i) => ({
          id:'h'+i, nombre:'Paso '+(i+1), padre:'r', orden:i, modo:'check', meta:1, min,
          dias:[0,1,2,3,4,5,6], horas:i ? [] : ['11:00'], creado:today(), beneficios:[], contras:[]
        }))];
      save();
    }""")
    p.reload()
    p.locator('#ag-detalles').click()

    def tocar(control):
        control.tap() if movil else control.click()

    salto = p.locator('#ag-salto')
    tablero = p.locator('#ag-tablero-hoy')
    marcada = tablero.locator('[data-ag-destacada]')
    actual = tablero.locator('[data-id=a]')
    expect(actual).not_to_be_in_viewport()
    expect(salto).to_be_in_viewport(ratio=1)
    expect(salto.locator('small')).to_have_text('Ahora · hasta 10:16 AM')
    expect(salto.locator('strong')).to_have_text('Preparar la clase')
    expect(marcada).to_have_count(1)
    expect(marcada).to_have_attribute('data-id','a')
    expect(p.locator('#ag-foco')).to_have_attribute('data-foco-id','a')
    tocar(tablero.locator('[data-ag-tramo=amanecer]'))
    expect(actual).to_be_hidden()
    tocar(salto)
    expect(actual).to_be_in_viewport(ratio=1)
    expect(actual.locator(':scope > .t')).to_be_focused()

    tocar(actual.locator('.ag-mas-fila'))
    expect(actual.locator('.ag-pausa-prevista')).to_have_text('4 min de pausa tras 15 min')
    assert actual.evaluate('e => e.scrollWidth <= e.clientWidth+1')
    # Un minuto nuevo no debe cerrar la edición ni borrar el horario escrito.
    fin = actual.locator('[name=fin]')
    fin.fill('11:40')
    p.clock.fast_forward(65000)
    expect(fin).to_have_value('11:40')
    expect(marcada).to_have_attribute('data-id','b')
    expect(salto.locator('small')).to_have_text('Siguiente · 10:20 AM')
    p.reload()
    llamada = tablero.locator('[data-id=b]')
    tocar(llamada.locator('.ag-mas-fila'))
    expect(llamada.locator('[data-ag-pomodoro]')).to_be_visible()
    expect(llamada.locator('.ag-pausa-prevista')).to_have_count(0)
    # Un reloj iniciado manualmente tiene prioridad aunque el horario sea posterior.
    tocar(tablero.locator('[data-id=c] [data-ag-play]'))
    expect(marcada).to_have_attribute('data-id','c')
    expect(salto.locator('small')).to_have_text('En curso')
    tocar(tablero.locator('[data-id=c] [data-ag-play]'))
    expect(marcada).to_have_attribute('data-id','b')
    tocar(p.locator('.ag-ver-filtros'))
    pendientes = p.locator('[data-ag-pendientes]')
    expect(tablero.locator('.ag-it')).to_have_count(12)
    tocar(pendientes)
    expect(tablero.locator('.ag-it')).to_have_count(5)
    expect(tablero.locator('.ag-it.ok')).to_have_count(0)
    expect(marcada).to_have_attribute('data-id','b')
    tocar(p.locator('[data-ag-pest=todo]'))
    expect(tablero.locator('.ag-it')).to_have_count(12)
    expect(pendientes).to_have_attribute('aria-pressed','false')
    tocar(pendientes)
    tocar(p.locator('[data-ag-pest=habito]'))
    expect(marcada).to_have_count(1)
    expect(marcada).to_have_attribute('data-rut','r')
    expect(salto.locator('strong')).to_have_text('Preparar la mochila')
    p.evaluate("localStorage.setItem('ag-horas-ocultas','1')")
    p.reload()
    expect(p.locator('.ag-ver-filtros')).to_have_text('Pendientes')
    expect(salto.locator('small')).to_have_text('Siguiente')
    expect(salto).to_have_accessible_name('Ir a Preparar la mochila · Siguiente')
    tocar(p.locator('.ag-elegir-vista summary'))
    tocar(p.locator('[data-agc-vista=cal]'))
    expect(salto).to_be_hidden()
    tocar(p.locator('[data-agc-vista=lista]'))
    expect(salto).to_be_visible()
    # Si ya se hizo lo último de una categoría, siempre queda la salida al día completo.
    p.evaluate('''() => {
      for (const id of ['h0','h1']) state.log[id] = {[today()]:'full'};
      save(); renderAll();
    }''')
    expect(salto).to_be_hidden()
    tocar(tablero.locator('[data-ag-ver-todo]'))
    expect(tablero.locator('.ag-it')).to_have_count(12)
    expect(salto.locator('strong')).to_have_text('Llamar a la biblioteca')
    tocar(p.locator('[data-agd="1"]').first)
    expect(salto).to_be_hidden()
    assert not errores, errores
    print(ancho, 'horario, salto, franja, pausas, edición, reloj, filtros, rutina y fecha', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw, pw.chromium.launch(executable_path=which('chromium')) as browser:
        for ancho in (320,390,1280):
            probar(browser,ancho)
