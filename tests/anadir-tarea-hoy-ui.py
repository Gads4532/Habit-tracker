"""Alta de tareas desde el + de una agenda ya organizada y filtrada."""
from pathlib import Path
from shutil import which
from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
URL = 'https://app.test/?v=agenda'


def probar(browser, ancho):
    movil = ancho < 600
    p = browser.new_page(viewport={'width': ancho, 'height': 820}, is_mobile=movil,
                         has_touch=movil, timezone_id='America/Caracas', service_workers='block')
    p.set_default_timeout(6000)
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url == URL else r.fulfill(json={}))
    p.clock.set_fixed_time('2026-12-13T12:15:00Z')
    p.goto(URL)
    p.evaluate("""() => {
      state.habits = [{ id:'h', nombre:'Caminar', modo:'check', meta:1, min:15,
        dias:[0,1,2,3,4,5,6], horas:['09:00'], creado:today(), beneficios:[], contras:[] }];
      Object.assign(state.enfoque.agendaHoy, {
        items:[{id:'prev', t:'Repaso', tipo:'libre', min:50, h:'17:00'}],
        organizado:Date.now(), ocultos:['sueno:bajar']
      });
      save();
    }""")
    p.reload()
    p.locator('#ag-detalles').click()
    lista = p.locator('.ag-tablero')

    def tocar(elemento):
        boton = p.locator(elemento) if isinstance(elemento, str) else elemento
        boton.tap() if movil else boton.click()

    def abrir_rapido():
        tocar('.ag-menu summary')
        tocar('#ag-anadir-rapido')

    def rapida(titulo):
        abrir_rapido()
        p.locator('#qa-in').fill(titulo)
        tocar('[data-qc=tipo]')
        tocar('[data-qa-elegir=tarea]')
        expect(p.locator('[data-qc=dia]')).to_have_text('Hoy')

    def comprobar(titulo, franja, hora):
        expect(p.locator('#sheet')).to_be_hidden()
        expect(lista.locator('.ag-it').filter(has_text=titulo)).to_have_count(1)
        fila = lista.get_by_role('region', name=franja, exact=True).locator('.ag-it').filter(has_text=titulo)
        expect(fila).to_be_visible()
        expect(fila.locator('[name=inicio]')).to_have_value(hora)
        assert p.evaluate("""([nombre, hora]) => {
          const tareas = state.tareas.items.filter(t => t.titulo === nombre);
          if (tareas.length !== 1 || tareas[0].fecha !== today() || tareas[0].hora !== hora) return false;
          const filas = state.enfoque.agendaHoy.items.filter(x => x.tipo === 'tarea' && x.ref === tareas[0].id);
          return filas.length === 1 && filas[0].h === hora;
        }""", [titulo, hora]), titulo
        expect(lista).not_to_contain_text('Caminar')
        expect(lista).to_contain_text('Repaso')
        return fila

    # Una selección positiva incorpora la categoría recién guardada y conserva las demás.
    expect(lista).to_contain_text('Caminar')
    tocar('.ag-ver-filtros')
    tocar('[data-ag-pest=otro]')
    con_hora = 'Entregar el informe'
    rapida(con_hora)
    tocar('[data-qc=hora]')
    p.locator('#qa-h').fill('13:05')
    p.locator('#qa-fin').fill('13:45')
    tocar('#qa-ok')
    fila = comprobar(con_hora, 'Tarde', '13:05')
    expect(fila).to_be_in_viewport()
    expect(fila.locator('[name=fin]')).to_have_value('13:45')
    p.reload()
    comprobar(con_hora, 'Tarde', '13:05')

    # Si estaban excluidas Tareas y Hábitos, volver a mostrar únicamente Tareas.
    tocar('.ag-ver-filtros')
    tocar('[data-ag-excluir]')
    tocar('[data-ag-pest=tarea]')
    expect(lista).not_to_contain_text(con_hora)
    sin_hora = 'Revisar el borrador'
    rapida(sin_hora)
    tocar('#qa-ok')
    tocar(p.locator('#ag-confirmar-hora').get_by_role('button', name='Guardar sin hora'))
    expect(comprobar(sin_hora, 'Sin hora', '')).to_be_in_viewport()
    p.reload()
    fila = comprobar(sin_hora, 'Sin hora', '')
    tocar(fila.locator('.ag-intervalo-corto'))
    fila.locator('[name=inicio]').fill('19:20')
    fila.locator('[name=fin]').fill('20:05')
    tocar(fila.get_by_role('button', name='Guardar', exact=True))
    p.reload()
    fila = comprobar(sin_hora, 'Noche', '19:20')
    expect(fila.locator('[name=fin]')).to_have_value('20:05')
    comprobar(con_hora, 'Tarde', '13:05')

    # La hoja detallada también admite dejar la hora para después.
    tocar('.ag-ver-filtros')
    tocar('[data-ag-pest=tarea]')
    expect(lista).not_to_contain_text(sin_hora)
    detalle = 'Llamar a la biblioteca'
    abrir_rapido()
    p.locator('#qa-in').fill(detalle)
    tocar('[data-qa-tipo=tarea]')
    tocar(p.locator('#aa-nueva').get_by_role('button', name='Guardar sin hora'))
    comprobar(detalle, 'Sin hora', '')
    p.reload()
    comprobar(detalle, 'Sin hora', '')

    # Una tarea que antes era de mañana se puede poner en la agenda de hoy.
    p.evaluate("""() => {
      state.tareas.items.push(...['Consultar expediente','Reunir los materiales'].map((titulo,i) =>
        ({id:'f'+i, titulo, hora:'15:45', fecha:'2026-12-14', hecha:false, lista:'inbox'})));
      // Antes se podía crear una fila invisible en Hoy sin actualizar la fecha.
      state.enfoque.agendaHoy.items.push({id:'anterior', tipo:'tarea', ref:'f0', t:'Consultar expediente', h:'14:05', min:15});
      save();
    }""")
    tocar('#ag-add')
    tocar('#aa-tareas [data-x=f0]')
    p.locator('#ag-hora-elegida').fill('16:05')
    tocar('#ag-confirmar-hora [type=submit]')
    comprobar('Consultar expediente', 'Tarde', '16:05')
    p.reload()
    comprobar('Consultar expediente', 'Tarde', '16:05')
    tocar(p.locator('[data-agd="1"]').first)
    expect(p.locator('.agd-rows')).to_contain_text('Reunir los materiales')
    expect(p.locator('.agd-rows')).not_to_contain_text('Consultar expediente')
    assert not errores, errores
    print(ancho, 'tareas desde +, filtros, sin hora, edición, recarga y unicidad', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        with pw.chromium.launch(executable_path=which('chromium')) as browser:
            for ancho in [320, 390, 1280]:
                probar(browser, ancho)
