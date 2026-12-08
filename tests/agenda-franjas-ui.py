"""Comprueba la agenda por franjas y la edición conjunta de horas en su interfaz."""
from pathlib import Path
from shutil import which
from playwright.sync_api import expect, sync_playwright

APP = 'https://app.test/?v=agenda'
HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()


def probar(browser, ancho):
    p = browser.new_page(viewport={'width': ancho, 'height': 820},
                         timezone_id='America/Caracas', service_workers='block')
    errores = []
    p.on('pageerror', lambda error: errores.append(str(error)))
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url == APP else r.fulfill(json={}))
    p.clock.set_fixed_time('2026-12-07T13:00:00Z')
    p.goto(APP)
    p.evaluate("""() => {
      const a = state.enfoque.agendaHoy;
      a.ocultos = ['sueno:bajar'];
      a.items = ['00:00','11:59','12:00','18:59','19:00','23:59',''].map((h,i) => ({
        id:'turno'+i, t:i===1?'Journaling del 23/11/2026':'Actividad '+i, tipo:'libre',
        h, hecho:i===3, min:25, ref:'', alta:Date.now()
      }));
      const tareas = state.tareas.items;
      tareas.push({id:'uni',titulo:'Estudio universitario del día',hora:'14:00',hecha:false,lista:'inbox'});
      a.items.push({id:'ag-uni',t:'Estudio universitario del día',tipo:'tarea',ref:'uni',h:'14:00',min:25});
      tareas.push({id:'futura', titulo:'Preparar el informe', fecha:'2026-12-08',hora:'18:59', hecha:false,lista:'inbox'});
      save();
    }""")
    p.reload()
    lista = p.locator('.ag-lista')
    fila = lista.locator('[data-id=turno1]')
    for nombre, ids in [('Mañana',[0,1]),('Tarde',[2,3]),('Noche',[4,5]),('Sin hora',[6])]:
        grupo = lista.get_by_role('region',name=nombre,exact=True)
        for i in ids:
            expect(grupo.locator(f'[data-id=turno{i}]')).to_be_visible()
    titulo = fila.locator('.ag-tema')
    medidas = titulo.evaluate("""el => {
      const caja = el.getBoundingClientRect(), fila = el.closest('.ag-it').getBoundingClientRect();
      const rango = document.createRange(); rango.selectNodeContents(el);
      return { ancho:caja.width/fila.width, visible:[...rango.getClientRects()].every(r =>
        r.x>=fila.x && r.right<=fila.right+1 && r.bottom<=caja.bottom+1),
        inferior:el.closest('.ag-it').querySelector('.ag-fila-controles').getBoundingClientRect().top>=caja.bottom };
    }""")
    assert medidas['ancho'] > .60 and medidas['visible'] and medidas['inferior'], medidas
    editar = p.get_by_role('button',name='Editar horas',exact=True)
    panel = p.locator('#ag-panel-horas')
    nombre = panel.get_by_label('Hora de Journaling del 23/11/2026',exact=True)
    # El orden manual se conserva dentro de cada franja.
    fila.locator('[data-asa-visual]').press('ArrowUp')
    expect(lista.get_by_role('region',name='Mañana').locator('.ag-it').first).to_have_attribute('data-id','turno1')
    editar.click()
    expect(panel.get_by_label('Hora de Actividad 3',exact=True)).to_have_count(0)
    nombre.fill('19:00')
    panel.get_by_role('button',name='Cancelar').click()
    editar.click()
    expect(nombre).to_have_value('11:59')
    nombre.fill('19:00')
    panel.get_by_label('Hora de Estudio universitario del día').fill('09:05')
    panel.get_by_role('button',name='Guardar horas').click()
    p.reload()
    expect(lista.get_by_role('region', name='Noche').locator('[data-id=turno1]')).to_be_visible()
    expect(lista.get_by_role('region', name='Mañana').locator('[data-id=ag-uni]')).to_be_visible()
    assert p.evaluate("state.tareas.items.find(x=>x.id==='uni').hora==='09:05'")
    lista.locator('[data-ag-pest=tarea]').click()
    expect(lista.locator('[data-id=turno1]')).to_have_count(0)
    editar.click()
    expect(nombre).to_have_value('19:00')
    panel.get_by_role('button',name='Cancelar').click()
    p.locator('[data-agd="1"]').first.click()
    editar.click()
    futura = panel.get_by_label('Hora de Preparar el informe')
    futura.fill('19:00')
    panel.get_by_label('Fin de Preparar el informe').fill('19:43')
    panel.get_by_role('button',name='Guardar horas').click()
    expect(p.locator('.agd-rows').get_by_role('region',name='Noche')).to_contain_text('Preparar el informe')
    assert p.evaluate("state.tareas.items.find(x=>x.id==='futura').hora==='19:00'")
    p.reload()
    assert p.evaluate("state.tareas.items.find(x=>x.id==='futura').min===43")
    assert not errores, errores
    print(ancho,'límites, texto completo, edición múltiple, filtros y día siguiente',flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which('chromium'))
        try:
            for ancho in [320,390,1280]:
                probar(browser, ancho)
        finally:
            browser.close()
