"""Comprobar el acceso a funciones con las vistas compactas y secciones plegadas."""
from pathlib import Path
from shutil import which
from playwright.sync_api import expect, sync_playwright

HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
APP = 'https://app.test/?v=prioridades'


def probar(browser, ancho):
    movil = ancho < 600
    p = browser.new_page(viewport={'width': ancho, 'height': 780}, is_mobile=movil,
                         has_touch=movil, color_scheme='dark' if ancho == 320 else 'light',
                         service_workers='block', timezone_id='America/Caracas')
    p.set_default_timeout(6000)
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url == APP else r.fulfill(json={}))
    p.add_init_script("localStorage.setItem('habit-solo-local','1')")
    p.clock.set_fixed_time('2026-12-11T13:00:00Z')
    p.goto(APP)

    def tocar(control):
        control.tap() if movil else control.click()

    plan = p.locator('#ag-plan')
    expect(plan.locator('#ag-org')).to_be_visible()
    assert plan.bounding_box()['height'] < 136
    p.evaluate("""() => {
        Object.assign(state.enfoque.agendaHoy, {
          organizado: Date.now(), ocultos:['sueno:bajar'],
          items:[
            {id:'a',tipo:'libre',t:'Leer informes',min:20,h:'09:00'},
            {id:'b',tipo:'libre',t:'Preparar la clase',min:20,h:'14:30'}
          ]
        });
        save();
    }""")
    p.reload()
    actividades = p.locator('#pr-agenda .pd-panel > [data-pd-fila]')
    expect(actividades.locator('.pd-titulo')).to_have_text(['Leer informes', 'Preparar la clase'])
    expect(actividades.last).to_be_in_viewport(ratio=1)
    expect(p.locator('#pr-nueva')).to_be_visible()
    assert p.locator('#pr-nueva').bounding_box()['y'] > actividades.last.bounding_box()['y']
    assert p.locator('#pr-nueva').bounding_box()['y'] < p.locator('[data-edit]').bounding_box()['y']
    controles = [plan.locator(i) for i in ['#ag-abrir-hoy', '#as-manana', '#as-calendario']]
    expect(plan.locator('.ag-pendiente')).to_be_hidden()
    cajas = [b.bounding_box() for b in controles]
    assert all(c and c['height'] >= 44 for c in cajas)
    assert max(c['y'] for c in cajas) - min(c['y'] for c in cajas) < 2
    assert all(a['x'] + a['width'] <= b['x'] + 1 for a,b in zip(cajas,cajas[1:]))
    assert plan.evaluate("el => el.scrollWidth <= el.clientWidth + 1")

    tocar(p.locator('[data-tdn=apartados]'))
    lista = p.locator('#ap-lista')
    total = lista.locator('.ap-t').count()
    expect(lista.locator('.ap-t:visible')).to_have_count(4)
    expect(lista.locator('[data-ir=agenda]')).to_be_visible()
    expect(lista.locator('[data-ir=proposito]')).to_be_hidden()
    tocar(lista.locator('[data-pr-fijar=agenda]'))
    expect(lista.locator('.ap-g').first.locator('summary')).to_have_text('Mis apartados')
    expect(lista.locator('.ap-t[data-ir=agenda]')).to_have_count(1)
    grupo = lista.locator('.ap-g[aria-label="Organizar y hacer"]')
    tarea = lista.locator('.ap-t[data-ir=tareas]')
    tocar(grupo.locator('summary'))
    expect(tarea).to_be_hidden()
    campo = p.locator('#ap-buscar')
    campo.fill('tareas')
    expect(tarea).to_be_visible()
    campo.fill('')
    expect(tarea).to_be_hidden()
    p.reload()
    tocar(p.locator('[data-tdn=apartados]'))
    expect(tarea).to_be_hidden()
    grupo.locator('summary').press('Enter')
    expect(tarea).to_be_visible()
    tocar(p.locator('#ap-todos'))
    expect(lista.locator('.ap-t:visible')).to_have_count(total)
    expect(p.locator('#ap-todos')).to_have_text('Plegar')
    tocar(lista.locator('[data-pr-fijar=agenda]'))
    expect(lista.locator('.ap-t:visible')).to_have_count(total)

    expect(plan).to_be_hidden()
    tocar(lista.locator('.ap-t[data-ir=agenda]'))
    manana = p.locator('.ag-franja[aria-label="Mañana"]')
    tarde = p.locator('.ag-franja[aria-label="Tarde"]')
    plegar = manana.locator('h3 button')
    primera = manana.locator('[data-id=a]')
    expect(primera).to_be_visible()
    tocar(plegar)
    expect(primera).to_be_hidden()
    expect(tarde.locator('[data-id=b]')).to_be_visible()
    expect(plegar).to_have_attribute('aria-expanded','false')
    plegar.press('Enter')
    expect(primera).to_be_visible()
    tocar(plegar)
    p.evaluate('renderAll()')
    expect(primera).to_be_hidden()
    p.evaluate("""() => {
        state.enfoque.agendaHoy.items.push(
            {id:'c',tipo:'libre',t:'Revisar el correo',min:15,h:'10:00'});
        save(); renderAll();
    }""")
    expect(manana.locator('[data-id=c]')).to_be_visible()
    expect(plegar).to_have_attribute('aria-expanded','true')
    assert not errores, errores
    print(ancho, 'plan, accesos, grupos, búsqueda y actividad añadida en franja plegada', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw, pw.chromium.launch(executable_path=which('chromium')) as browser:
        for ancho in [320,390,1280]:
            probar(browser, ancho)
