"""Editar una rutina completa desde Horas y Hábitos sin perder excepciones por día."""
from pathlib import Path
from shutil import which
from playwright.sync_api import expect, sync_playwright

URL = 'https://app.test/?v=agenda'
HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()


def probar(browser, ancho):
    movil = ancho < 600
    p = browser.new_page(viewport={'width': ancho, 'height': 844}, timezone_id='America/Caracas',
                         is_mobile=movil, has_touch=movil, service_workers='block')
    errores = []
    p.set_default_timeout(7000)
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url == URL else r.fulfill(json={}))
    p.clock.set_fixed_time('2026-12-10T10:00:00Z')  # jueves
    p.goto(URL)
    p.evaluate("""() => {
      const paso = (id,nombre,padre,orden,min,dias,horas) => ({
        id,nombre,padre,orden,min,dias,horas,modo:'check',meta:1,creado:today(),beneficios:[],contras:[]
      });
      state.habits = [
        {id:'r',rutina:true,nombre:'Rutina matutina'},
        paso('a','Preparar desayuno','r',0,10,[1,3],['07:00']),
        paso('b','Leer','r',1,5,[3],[]),
        {id:'f',rutina:true,nombre:'Fin de semana'},
        paso('c','Caminar','f',0,30,[5,6],['10:00']),
        paso('d','Cuidar las plantas','',0,10,[3],['15:00'])
      ];
      const a = state.enfoque.agendaHoy;
      a.items = []; a.organizado = Date.now(); a.ocultos = ['sueno:bajar'];
      save();
    }""")
    p.reload()
    p.locator('#ag-detalles').click()

    def pulsar(el):
        el.tap() if movil else el.click()

    def cabe(el):
        assert el.evaluate('e=>e.scrollWidth<=e.clientWidth+1'), (ancho, el.inner_text())

    panel = p.locator('#ag-panel-horas')
    editor = p.locator('#rut-dia-form')
    tarjeta = panel.locator('.rut-dia-lista [data-rutina-editar="r"]')
    pulsar(p.get_by_role('button',name='Editar horas',exact=True))
    expect(panel).to_contain_text('Jueves')
    expect(tarjeta).to_contain_text('Martes y jueves')
    expect(panel.locator('.ag-dias-habito').last).to_contain_text('Jueves')
    cabe(panel)
    otra = panel.get_by_label('Hora de Cuidar las plantas',exact=True)
    otra.fill('16:00')
    pulsar(tarjeta)
    pulsar(editor.locator('#rut-dia-cancelar'))
    expect(otra).to_have_value('16:00')
    pulsar(tarjeta)
    expect(editor).to_contain_text('Martes y jueves')
    expect(editor.locator('[data-rut-fila="1"]')).to_contain_text('Jueves')
    expect(editor.locator('#rut-dia-fin')).to_have_value('07:15')
    cabe(editor)
    editor.locator('#rut-dia-inicio').fill('08:00')
    editor.locator('#rut-dia-fin').fill('08:25')
    pulsar(editor.locator('#rut-dia-guardar'))
    expect(otra).to_have_value('16:00')
    pulsar(panel.get_by_role('button',name='Guardar horas'))
    p.reload()
    assert p.evaluate("state.enfoque.agendaHoy.items.find(it=>it.ref==='d').h") == '16:00'
    bloque = p.locator('.ag-tablero [data-rut="r"] .ag-fila-controles [data-horario]').first
    expect(bloque.locator('[name=inicio]')).to_have_value('08:00')
    expect(bloque.locator('[name=fin]')).to_have_value('08:25')
    # El editor de hábitos incluye a los padres. La plantilla conserva la excepción de hoy.
    pulsar(p.locator('[aria-controls="ag-util-opciones"]'))
    pulsar(p.get_by_role('button',name='Editar hora de hábitos'))
    expect(p.locator('[data-hab-rutina]')).to_be_visible()
    p.locator('#ag-hab-elegir').select_option('r')
    pulsar(editor.get_by_role('button',name='Habitual'))
    expect(editor.locator('#rut-dia-inicio')).to_have_value('07:00')
    editor.locator('#rut-dia-inicio').fill('09:00')
    editor.locator('#rut-dia-fin').fill('09:20')
    pulsar(editor.locator('#rut-dia-guardar'))
    expect(editor).not_to_be_visible()
    p.reload()
    expect(bloque.locator('[name=inicio]')).to_have_value('08:00')
    expect(bloque.locator('[name=fin]')).to_have_value('08:25')
    assert p.evaluate("state.habits.filter(h=>h.padre==='r').map(h=>h.horas[0])") == ['09:00','09:10']
    pulsar(p.get_by_role('button',name='Editar horas',exact=True))
    pulsar(tarjeta)
    editor.get_by_label('Día de la rutina').fill('2026-12-17')
    expect(editor.locator('#rut-dia-inicio')).to_have_value('09:00')
    expect(editor.locator('#rut-dia-fin')).to_have_value('09:20')
    editor.get_by_label('Día de la rutina').fill('2026-12-15')
    expect(editor.locator('.rut-dia-paso')).to_have_count(1)
    p.reload()
    pulsar(p.get_by_role('button',name='Editar horas',exact=True))
    pulsar(panel.locator('.rut-dia-lista [data-rutina-editar="f"]'))
    expect(editor).to_contain_text('Sábado y domingo')
    expect(editor).to_contain_text('No hay pasos')
    editor.get_by_label('Día de la rutina').fill('2026-12-12')
    expect(editor.locator('#rut-dia-inicio')).to_have_value('10:00')
    editor.locator('#rut-dia-inicio').fill('11:15')
    pulsar(editor.locator('#rut-dia-guardar'))
    p.reload()
    assert p.evaluate("state.calMas.dias['2026-12-12']['rutina:f'].h") == '11:15'
    # Al volver a la confirmación de otra fecha se mantienen las tareas a medio crear.
    pulsar(p.locator('[data-agd="1"]').first)
    pulsar(p.locator('[data-agd="1"]').first)
    pulsar(p.get_by_role('button',name='Editar horas',exact=True))
    pulsar(panel.locator('#ac-agregar'))
    panel.get_by_label('Nombre de la tarea').fill('Llevar agua')
    panel.locator('[data-ac-nueva] [data-ac-inicio]').fill('14:30')
    pulsar(panel.locator('.rut-dia-lista [data-rutina-editar="f"]'))
    editor.locator('#rut-dia-fin').fill('12:00')
    pulsar(editor.locator('#rut-dia-guardar'))
    expect(panel.get_by_label('Nombre de la tarea')).to_have_value('Llevar agua')
    expect(panel.locator('[data-ac-nueva] [data-ac-inicio]')).to_have_value('14:30')
    pulsar(panel.locator('#ac-confirmar'))
    expect(panel).not_to_be_visible()
    p.reload()
    assert p.evaluate("state.calMas.dias['2026-12-12']['rutina:f'].min") == 45
    assert not errores, errores
    print(ancho, 'horas, días de la semana y edición de rutina por fecha y habitual', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which('chromium'))
        try:
            for ancho in [320, 390, 1280]:
                probar(browser,ancho)
        finally:
            browser.close()
