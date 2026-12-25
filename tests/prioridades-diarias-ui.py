"""Prioridades diarias con ratón, teclado y pantalla táctil."""
from pathlib import Path
from shutil import which
from playwright.sync_api import expect, sync_playwright

HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
URL = 'https://app.test/?v='


def probar(browser, ancho):
    movil = ancho < 600
    p = browser.new_page(viewport={'width': ancho, 'height': 768}, timezone_id='America/Caracas',
                         is_mobile=movil, has_touch=movil, service_workers='block', reduced_motion='reduce')
    p.set_default_timeout(7000)
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url.startswith(URL) else r.fulfill(json={}))
    p.clock.install(time='2026-12-15T16:00:00Z')
    p.add_init_script("""if (!localStorage.getItem('habit-tracker-v1')) {
      localStorage.setItem('habit-solo-local','1');
      localStorage.setItem('accesos-prioritarios', JSON.stringify(['agenda','tareas']));
      localStorage.setItem('habit-tracker-v1', JSON.stringify({
        tareas:{activa:'inbox', listas:[{id:'inbox', nombre:'Personal'}],
          items:[{id:'a', titulo:'Estudiar matemáticas y preparar el material para clase', lista:'inbox', fecha:'2026-12-15', hecha:false},
                 {id:'b', titulo:'Revisar el correo', lista:'inbox', fecha:'', hecha:false}]},
        enfoque:{agendaHoy:{fecha:'2026-12-15', organizado:Date.now(), items:[]}}
      }));
    }""")
    p.goto(URL+'prioridades')
    def pulsar(b):
        b.tap() if movil else b.click()

    panel = p.locator('#pr-diarias')
    campo = panel.locator('#pr-nueva')
    filas = panel.locator('li')
    expect(campo).to_be_visible()
    if not movil:
        expect(campo).to_be_in_viewport()
    campo.fill('Entrega')
    campo.press('Enter')
    expect(filas).to_have_count(1)
    campo.fill('Entrega')
    pulsar(panel.locator('#pr-add'))
    expect(filas).to_have_count(1)
    campo.fill('')
    pulsar(panel.locator('#pr-elegir'))
    panel.get_by_role('searchbox').fill('matematicas')
    expect(panel.locator('[data-pr-tarea]')).to_have_count(1)
    pulsar(panel.locator('[data-pr-tarea]'))
    expect(filas).to_have_count(2)
    assert panel.evaluate('e => e.scrollWidth <= e.clientWidth+1')
    p.reload()
    expect(filas).to_have_count(2)
    pulsar(p.locator('[data-abrir=tareas]'))
    primera = p.locator('[data-task=a]')
    segunda = p.locator('[data-task=b]')
    expect(primera.locator('.t-prioridad')).to_have_attribute('aria-pressed','true')
    assert primera.evaluate('e => e.scrollWidth <= e.clientWidth+1')
    pulsar(segunda.locator('.t-prioridad'))
    expect(segunda.locator('.t-prioridad')).to_have_attribute('aria-pressed','true')
    pulsar(primera.locator('.tbody'))
    p.locator('#t-title').fill('Estudiar para el examen')
    pulsar(p.locator('#t-go'))
    p.goto(URL+'prioridades')
    expect(filas).to_have_count(3)
    editar = filas.filter(has_text='Estudiar para el examen')
    pulsar(editar.get_by_role('checkbox'))
    expect(editar.get_by_role('checkbox')).to_have_attribute('aria-checked','true')
    p.reload()
    assert p.evaluate("state.tareas.items.find(x=>x.id==='a').hecha")
    pulsar(editar.get_by_role('checkbox'))
    assert p.evaluate("!state.tareas.items.find(x=>x.id==='a').hecha")
    pulsar(filas.filter(has_text='Revisar el correo').locator('[data-pr-quitar]'))
    expect(filas).to_have_count(2)
    assert p.evaluate('state.tareas.items.length === 2')
    p.goto(URL+'agenda')
    expect(p.locator('#ag-tablero-hoy .ag-it').filter(has_text='Estudiar para el examen')).to_have_count(1)
    p.clock.fast_forward(24*3600000)
    p.goto(URL+'prioridades')
    expect(filas).to_have_count(0)
    assert not errores, errores
    print(ancho, 'prioridades, tareas vinculadas, guardado y cambio de día', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        with pw.chromium.launch(executable_path=which('chromium')) as browser:
            for ancho in [1366, 320, 390]:
                probar(browser, ancho)
