"""Listas de tareas en Agenda, con datos locales y sin llamadas externas."""
from pathlib import Path
from shutil import which

from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
URL = 'https://app.test/?v=agenda'


def probar(browser, ancho):
    movil = ancho < 600
    p = browser.new_page(viewport={'width': ancho, 'height': 844}, is_mobile=movil,
                         has_touch=movil, timezone_id='America/Caracas', service_workers='block')
    p.set_default_timeout(8000)
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url == URL else r.fulfill(json={}))
    p.clock.install(time='2026-12-10T14:00:00Z')
    p.goto(URL)
    p.evaluate("""() => {
      state.tareas = {
        activa:'inbox',
        listas:[
          {id:'inbox',nombre:'Personal'},
          {id:'clase',nombre:'Estudio y preparación de los exámenes de fin de semestre'},
          {id:'ideas',nombre:'Ideas'},
          {id:'equipo',nombre:'Proyectos del equipo'},
          {id:'casa',nombre:'Casa'},
          {id:'viajes',nombre:'Viajes'}
        ],
        items:[
          ['libro','inbox','Devolver el libro'],
          ['correo','inbox','Enviar el correo'],
          ['tema','clase','Revisar el documento de ejercicios y preparar las preguntas para clase'],
          ['plan','equipo','Preparar el informe semanal'],
          ['cena','casa','Preparar la cena']
        ].map(([id,lista,titulo]) => ({id,lista,titulo,hecha:false,detalle:'',fecha:'',creado:Date.now()}))
      };
      save();
    }""")
    p.reload()
    tablero = p.locator('#aa-tareas')
    columnas = tablero.locator('details.aa-lista[data-lista]')
    personal = tablero.locator('[data-lista=inbox]')
    clase = tablero.locator('[data-lista=clase]')
    ideas = tablero.locator('[data-lista=ideas]')
    viajes = tablero.locator('[data-lista=viajes]')

    def pulsar(el):
        el.tap() if movil else el.click()

    def abrir():
        pulsar(p.locator('#ag-add'))
        expect(p.locator('#aa-tipos')).to_have_value('libre')
        p.locator('#aa-tipos').select_option('tarea')
        expect(tablero).to_be_visible()
        expect(columnas).to_have_count(6)
        assert p.locator('#sheet-body').evaluate('el => el.scrollWidth <= el.clientWidth + 1')

    abrir()
    expect(ideas.locator('summary small')).to_have_text('0')
    expect(viajes.locator('summary small')).to_have_text('0')
    expect(clase.locator('summary')).to_contain_text('fin de semestre')
    expect(clase.locator('[data-x=tema]')).to_contain_text('preguntas para clase')
    assert columnas.evaluate_all("""listas => {
      const cajas = listas.map(el => el.getBoundingClientRect());
      return cajas.at(-1).right > innerWidth && listas.every((el,i) => {
        const c = cajas[i];
        return el.open && c.width > 0 && Math.abs(c.top-cajas[0].top) < 1 &&
          (!i || c.left >= cajas[i-1].right-1) && el.scrollWidth <= el.clientWidth+1 &&
          [...el.querySelectorAll('summary, [data-x], [data-aa-crear]')].every(b => {
            const r = b.getBoundingClientRect();
            return r.width > 0 && r.left >= c.left-1 && r.right <= c.right+1;
          });
      });
    }""")
    # Las flechas desplazan las columnas dentro de la hoja.
    inicio = {'el': personal.element_handle(), 'x': personal.bounding_box()['x']}
    pulsar(p.locator('[data-aa-avance="1"]'))
    p.wait_for_function('({el,x}) => el.getBoundingClientRect().left < x-30', arg=inicio)
    pulsar(p.locator('[data-aa-avance="-1"]'))
    p.wait_for_function('({el,x}) => Math.abs(el.getBoundingClientRect().left-x) < 2', arg=inicio)

    # Completar no debe abrir el selector de hora ni añadir la tarea al día.
    marcar = personal.locator('[data-aa-marcar=libro]')
    pulsar(marcar)
    expect(personal.locator('summary small')).to_have_text('1')
    expect(p.locator('#ag-confirmar-hora')).to_be_hidden()
    assert p.evaluate("state.tareas.items.find(t => t.id==='libro').hecha")
    pulsar(personal.locator('button.aa-completadas'))
    pulsar(marcar)
    expect(personal.locator('summary small')).to_have_text('2')
    assert p.evaluate("""!state.tareas.items.find(t => t.id==='libro').hecha &&
        !state.enfoque.agendaHoy.items.some(it => it.ref==='libro')""")

    # Plegar una columna con tareas y otra vacía no debe cerrar el resto.
    for col in (clase, ideas):
        pulsar(col.locator('summary'))
        expect(col).to_have_js_property('open', False)
    expect(personal).to_have_js_property('open', True)
    expect(viajes).to_have_js_property('open', True)

    # La última columna está vacía y no es la lista activa.
    assert p.evaluate("state.tareas.activa === 'inbox'")
    pulsar(viajes.locator('[data-aa-crear]'))
    alta = p.locator('#aa-nueva')
    expect(alta.locator('select#at-lista')).to_have_value('viajes')
    titulo = 'Reservar billetes de tren'
    alta.locator('#at-n').fill(titulo)
    p.locator('#aa-tipos').select_option('libre')
    pulsar(p.locator('#aa-volver'))
    expect(alta.locator('#at-n')).to_have_value(titulo)
    expect(alta.locator('#at-lista')).to_have_value('viajes')
    pulsar(alta.locator('#aa-sin-hora'))
    expect(p.locator('#sheet')).to_be_hidden()
    expect(p.locator('#ag-tablero-hoy .ag-it').filter(has_text=titulo)).to_have_count(1)
    p.reload()
    assert p.evaluate("""titulo => {
      const nuevas = state.tareas.items.filter(t => t.titulo===titulo);
      const t = nuevas[0];
      return nuevas.length===1 && t.lista==='viajes' && t.fecha===today() && !t.hora &&
        state.enfoque.agendaHoy.items.filter(it => it.tipo==='tarea' && it.ref===t.id && !it.h).length===1;
    }""", titulo)
    abrir()
    for col in (clase, ideas):
        expect(col).to_have_js_property('open', False)
    expect(clase.locator('[data-x=tema]')).to_be_hidden()
    expect(personal).to_have_js_property('open', True)
    expect(viajes).to_have_js_property('open', True)
    expect(personal.locator('[data-aa-marcar=libro]')).to_be_visible()
    assert not errores, errores
    print(ancho, 'columnas, desplazamiento, completar y reabrir, crear en otra lista y recarga', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        with pw.chromium.launch(executable_path=which('chromium')) as browser:
            for ancho in (320, 1280):
                probar(browser, ancho)
