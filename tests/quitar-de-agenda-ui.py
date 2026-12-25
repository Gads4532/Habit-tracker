"""Quitar de Hoy desde opciones sin borrar la fuente ni alterar otros días."""
from pathlib import Path
from shutil import which

from playwright.sync_api import expect, sync_playwright


URL = 'https://app.test/?v=agenda'
HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()


def probar(browser, ancho):
    movil = ancho < 600
    p = browser.new_page(viewport={'width': ancho, 'height': 780}, is_mobile=movil,
                         has_touch=movil, timezone_id='America/Caracas', service_workers='block')
    p.set_default_timeout(5000)
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url == URL else r.fulfill(json={}))
    p.clock.install(time='2026-12-10T12:00:00Z')
    p.goto(URL)
    p.evaluate("""() => {
      state.habits = [{id:'r', rutina:true, nombre:'Antes de salir'},
        ...['Preparar mochila','Llenar botella','Revisar llaves','Caminar'].map((nombre,i) => ({
          id:'h'+i, nombre, padre:i<3 ? 'r' : '', orden:i, modo:'check', meta:1, min:5,
          dias:[0,1,2,3,4,5,6], horas:[['08:00','08:05','08:10','09:00'][i]],
          creado:today(), beneficios:[], contras:[]
        }))];
      state.tareas.items.push({id:'carta', titulo:'Enviar carta', hora:'10:00',
        fecha:today(), hecha:false, lista:'inbox'});
      const a = state.enfoque.agendaHoy;
      a.organizado = Date.now();
      a.items = [{id:'it', tipo:'tarea', ref:'carta', t:'Enviar carta', h:'10:00', min:20},
                 {id:'libre', tipo:'libre', t:'Ir al museo', h:'12:00', min:40, hecho:true}];
      save();
    }""")
    p.reload()
    p.locator('#ag-detalles').click()
    lista = p.locator('#ag-tablero-hoy')
    rutina = lista.locator('[data-rut="r"]')
    paso = rutina.locator('.ag-sub[data-ref=h1]')
    habito = lista.locator('.ag-it').filter(has_text='Caminar')
    tarea = lista.locator('.ag-it').filter(has_text='Enviar carta')
    sueno = lista.locator('.ag-it').filter(has_text='Bajar el ritmo')
    terminada = lista.locator('[data-id=libre]')
    deshacer = p.locator('#toast button').filter(has_text='Deshacer')

    def pulsar(el):
        el.tap() if movil else el.click()

    def quitar(fila, nombre='Quitar de la agenda'):
        controles = fila.locator(':scope > .ag-fila-controles, :scope > .ag-paso-acciones')
        opciones = controles.locator('.ag-mas-fila')
        boton = controles.locator('.ag-quitar-hoy')
        expect(boton).to_be_hidden()
        pulsar(opciones)
        expect(opciones).to_have_attribute('aria-expanded', 'true')
        expect(boton).to_have_text(nombre)
        expect(boton).to_be_visible()
        assert boton.bounding_box()['height'] >= 44
        assert lista.evaluate('el => el.scrollWidth <= el.clientWidth + 1')
        pulsar(boton)
        periodo = p.locator('#ag-quitar-periodo')
        expect(periodo).to_be_visible()
        expect(periodo.locator('[name=alcance][value=dia]')).to_be_checked()
        expect(fila).to_have_count(1)
        pulsar(periodo.locator('[type=submit]'))
        expect(periodo).to_be_hidden()
        expect(fila).to_have_count(0)
        expect(deshacer).to_be_visible()

    quitar(terminada)
    pulsar(deshacer)
    expect(terminada.locator('[data-chk]')).to_have_attribute('aria-pressed', 'true')
    quitar(tarea)
    pulsar(deshacer)
    expect(tarea).to_be_visible()
    quitar(tarea)
    quitar(habito)
    quitar(sueno)
    p.reload()
    expect(lista).to_be_visible()
    for fila in (tarea, habito, sueno):
        expect(fila).to_have_count(0)
    assert p.evaluate("""state.tareas.items.some(t => t.id==='carta' && t.fecha===today()
        && !t.hecha && t.hora==='10:00') && state.enfoque.sueno.avisoOn""")

    pulsar(rutina.locator(':scope > .t'))
    quitar(paso, 'Quitar paso de la agenda')
    expect(rutina.locator('.ag-sub')).to_have_count(2)
    p.reload()
    pulsar(rutina.locator(':scope > .t'))
    expect(paso).to_have_count(0)
    expect(rutina.locator('.ag-sub')).to_have_count(2)
    quitar(rutina, 'Quitar rutina de la agenda')
    pulsar(deshacer)
    titulo = rutina.locator(':scope > .t')
    if titulo.get_attribute('aria-expanded') == 'false':
        pulsar(titulo)
    expect(rutina.locator('.ag-sub')).to_have_count(2)
    expect(paso).to_have_count(0)
    quitar(rutina, 'Quitar rutina de la agenda')
    p.reload()
    expect(terminada).to_be_visible()
    expect(rutina).to_have_count(0)
    assert p.evaluate("""['r','h0','h1','h2','h3'].every(id =>
        state.habits.some(h => h.id===id) && !state.log[id]?.[today()])""")
    # Al quitar la última fila se conservan los tres encabezados y el acceso
    # a añadir. Hay una sola indicación de día libre, sin huecos de arrastre.
    quitar(terminada)
    expect(lista.locator('.ag-franja h3')).to_have_text(['Mañana','Tarde','Noche'])
    expect(lista.locator('.ag-destino, .ag-it')).to_have_count(0)
    expect(lista.locator('#ag-libre-org')).to_be_visible()
    expect(p.locator('.ag-top > #ag-add')).to_be_visible()
    pulsar(deshacer)
    expect(terminada).to_be_visible()
    expect(lista.locator('#ag-libre-org')).to_have_count(0)
    pulsar(p.locator('[data-agd="1"]').first)
    manana = p.locator('.ag-rut-dia').filter(has_text='Antes de salir')
    pulsar(manana.locator('summary'))
    expect(manana).to_contain_text('Llenar botella')
    expect(p.locator('.agd-fut')).to_contain_text('Caminar')
    assert not errores, errores
    print(ancho, 'quitar solo de hoy, deshacer, recarga y agenda de mañana', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which('chromium'))
        try:
            for ancho in (320, 1280):
                probar(browser, ancho)
        finally:
            browser.close()
