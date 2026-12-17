"""Los nombres muestran el tiempo reservado para ese día, sin cambiar el título editable."""
from pathlib import Path
from shutil import which

from playwright.sync_api import expect, sync_playwright


APP = 'https://app.test/?v='
HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()


def probar(browser, ancho):
    p = browser.new_page(viewport={'width': ancho, 'height': 820}, has_touch=ancho < 600,
                         is_mobile=ancho < 600, timezone_id='America/Caracas', service_workers='block')
    errores = []
    p.set_default_timeout(12000)
    p.set_default_navigation_timeout(45000)
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url.startswith(APP) else r.fulfill(json={}))
    p.clock.set_fixed_time('2026-12-10T13:00:00Z')
    p.goto(APP + 'agenda')
    p.evaluate("""() => {
      const base = {accionNombre:'', dias:[0,1,2,3,4,5,6], modo:'check', meta:1, horas:[],
        creado:'2026-12-01', beneficios:[], contras:[]};
      state.habits = [
        {id:'r', rutina:true, nombre:'Lectura'},
        {...base, id:'a', padre:'r', nombre:'Preparar libros', horas:['10:00'], duracionesHora:{'10:00':20}},
        {...base, id:'b', padre:'r', nombre:'Leer 10 minutos', modo:'tiempo', meta:10},
        {...base, id:'c', nombre:'Ordenar el escritorio', min:8}
      ];
      const tarea = {lista:'inbox', fecha:today(), hecha:false};
      state.tareas.items.push({...tarea, id:'inf', titulo:'Entregar informe', hora:'13:10', min:35},
        {...tarea, id:'rep', titulo:'Repasar 1 h 15 min', min:75});
      Object.assign(state.enfoque.agendaHoy,{organizado:Date.now(), vistos:[], ocultos:['sueno:bajar']});
      save();
    }""")
    p.reload()
    p.locator('#ag-detalles').click()
    rutina = p.locator('.ag-lista .ag-rut[data-rut=r] > .t')
    paso = p.locator('.ag-lista .ag-sub[data-ref=a]')
    informe = p.locator('.ag-lista .ag-it').filter(has_text='Entregar informe')
    expect(rutina).to_contain_text('Lectura · 30 min')
    expect(informe.locator('.ag-tema')).to_have_text('Entregar informe · 35 min')
    expect(informe.locator('[data-tm-go]')).to_be_visible()
    assert informe.inner_text().count('35 min') == 1
    assert informe.evaluate('el => el.scrollWidth <= el.clientWidth + 1')
    expect(p.locator('.ag-lista .ag-tema').filter(has_text='Ordenar')).to_have_text('Ordenar el escritorio · 8 min')
    rutina.click()
    expect(paso.locator('.hb-nombre')).to_have_text('Preparar libros · 20 min')
    expect(p.locator('.ag-lista .ag-sub[data-ref=b] .hb-nombre')).to_have_text('Leer 10 minutos')

    # Al cambiar solo el final de hoy, el total de la rutina de mañana queda igual.
    paso.locator('.ag-mas-fila').click()
    paso.locator('[data-ag-editar-habito=a]').click()
    editor = p.locator('#ag-hab-hora')
    expect(editor.locator('[name=nombre]')).to_have_value('Preparar libros')
    editor.locator('[name=fin]').fill('10:30')
    editor.locator('[type=submit]').click()
    p.reload()
    expect(rutina).to_contain_text('Lectura · 40 min')
    p.locator('[data-agd="1"]').first.click()
    expect(p.locator('.ag-rut-dia summary')).to_contain_text('Lectura · 30 min')

    p.goto(APP + 'hoy')
    expect(p.locator('#list .title[data-id=r] .hb-titulo')).to_have_text('Lectura · 40 min')
    p.locator('#list .title[data-id=r]').click()
    expect(p.locator('#list [data-hv=a] .hb-titulo')).to_have_text('Preparar libros · 30 min')
    expect(p.locator('#list [data-hv=b] .hb-titulo')).to_have_text('Leer 10 minutos')
    expect(p.locator('#list [data-hv=c] .hb-titulo')).to_have_text('Ordenar el escritorio · 8 min')
    assert p.evaluate("state.habits.find(h=>h.id==='a').nombre") == 'Preparar libros'

    p.goto(APP + 'tareas')
    tarea = p.locator('[data-task=inf]')
    expect(tarea.locator('.ttitle')).to_have_text('Entregar informe · 35 min')
    expect(p.locator('[data-task=rep] .ttitle')).to_have_text('Repasar 1 h 15 min')
    # El centro de la fila puede corresponder al botón de categoría en escritorio.
    tarea.locator('[data-tact=edit] .ttitle').click()
    expect(p.locator('#t-title')).to_have_value('Entregar informe')
    expect(p.locator('#t-min')).to_have_value('35')
    p.locator('#t-min').fill('65')
    p.locator('#t-go').click()
    expect(tarea.locator('.ttitle')).to_have_text('Entregar informe · 1 h 5 min')
    assert p.evaluate("state.tareas.items.find(x=>x.id==='inf').titulo") == 'Entregar informe'
    # La entrada rápida conserva los minutos al extraer una fecha del texto.
    p.locator('#tadd-input').fill('Revisar el borrador mañana 45 min')
    p.locator('#tadd-input').press('Enter')
    expect(p.locator('.ttitle').filter(has_text='Revisar el borrador')).to_have_text('Revisar el borrador · 45 min')
    p.goto(APP + 'agenda')
    expect(informe.locator('.ag-tema')).to_have_text('Entregar informe · 1 h 5 min')
    expect(informe.locator('[name=fin]')).to_have_value('14:15')
    assert not errores, errores
    print(ancho, 'tiempo por fecha, rutina, títulos sin duplicados y edición de tarea')
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which('chromium'))
        try:
            for ancho in [320, 1280]:
                probar(browser, ancho)
        finally:
            browser.close()
