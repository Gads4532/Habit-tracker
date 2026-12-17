"""Combinar, excluir y recuperar apartados de la agenda de hoy."""
from pathlib import Path
from shutil import which
from playwright.sync_api import expect, sync_playwright


URL = 'https://app.test/?v=agenda'
HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()


def comprobar(browser, ancho):
    movil = ancho < 600
    p = browser.new_page(viewport={'width': ancho, 'height': 820}, is_mobile=movil,
                         has_touch=movil, timezone_id='America/Caracas', service_workers='block')
    p.set_default_timeout(6000)
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url == URL else r.fulfill(json={}))
    p.clock.set_fixed_time('2026-12-10T13:02:00Z')
    p.goto(URL)
    if ancho == 390:
        # Un invitado aislado no hereda ni sobrescribe la preferencia del perfil anterior.
        p.evaluate("""() => {
          localStorage.setItem('ag-pestana', JSON.stringify({d:today(), k:'otro'}));
          localStorage.setItem('habit-invitado-aislado', '1');
        }""")
        p.reload()
    p.evaluate("""() => {
      state.habits = [{id:'h', nombre:'Caminar', modo:'check', meta:1, dias:[0,1,2,3,4,5,6],
          horas:['09:00'], creado:today(), beneficios:[], contras:[]}];
      const a = state.enfoque.agendaHoy;
      a.organizado = Date.now();
      a.ocultos = ['sueno:bajar'];
      a.items = [
        {id:'x', tipo:'libre', h:'14:30', min:20, t:'Dibujar'},
        {id:'y', tipo:'libre', h:'17:00', min:30, t:'Repasar álgebra', cat:'estudio', estL:1}
      ];
      save();
    }""")
    p.reload()
    p.locator('#ag-detalles').click()
    lista = p.locator('.ag-tablero')
    filtros = p.locator('.ag-pest')
    resumen = filtros.locator('.ag-pest-resumen')
    excluir = filtros.get_by_role('button', name='Excluir', exact=True)

    def chip(k):
        return filtros.locator(f'[data-ag-pest="{k}"]')

    def pulsar(b):
        b.tap() if movil else b.click()

    def abrir_filtros():
        acceso = p.locator('.ag-ver-filtros')
        expect(acceso).to_have_attribute('aria-expanded', 'false')
        pulsar(acceso)
        expect(filtros).to_be_visible()

    def visibles(*titulos):
        filas = lista.locator('.ag-it')
        expect(filas).to_have_count(len(titulos))
        for titulo in titulos:
            expect(filas.filter(has_text=titulo)).to_have_count(1)
        assert filtros.evaluate('el => el.scrollWidth <= el.clientWidth + 1')

    abrir_filtros()
    visibles('Caminar', 'Repasar álgebra', 'Dibujar')
    pulsar(chip('habito'))
    pulsar(chip('estudio'))
    visibles('Caminar', 'Repasar álgebra')
    expect(resumen).to_contain_text('Solo Hábitos, Estudio')
    expect(chip('habito')).to_have_attribute('aria-pressed', 'true')
    expect(chip('estudio')).to_have_attribute('aria-pressed', 'true')
    pulsar(chip('todo'))
    pulsar(excluir)
    expect(excluir).to_have_attribute('aria-pressed', 'true')
    visibles('Caminar', 'Repasar álgebra', 'Dibujar')
    pulsar(chip('habito'))
    visibles('Repasar álgebra', 'Dibujar')
    expect(p.locator('.ag-lista #ag-foco')).to_be_hidden()
    pulsar(chip('otro'))
    visibles('Repasar álgebra')
    expect(resumen).to_contain_text('Todo menos Hábitos, Otras')
    p.reload()
    abrir_filtros()
    visibles('Repasar álgebra')
    expect(excluir).to_have_attribute('aria-pressed', 'true')
    expect(chip('habito')).to_have_attribute('aria-pressed', 'true')
    pulsar(p.locator('.ag-elegir-vista summary'))
    pulsar(p.locator('[data-agc-vista="cal"]'))
    expect(p.locator('.agc-vista')).to_contain_text('Repasar álgebra')
    expect(p.locator('.agc-vista')).not_to_contain_text('Caminar')
    expect(p.locator('.agc-vista')).not_to_contain_text('Dibujar')
    pulsar(p.locator('[data-agc-vista="lista"]'))
    # Una categoría nueva se ve automáticamente al excluir otras.
    p.evaluate("""() => {
      state.tareas.items.push({id:'m', titulo:'Visitar el museo', hora:'16:00', lista:'inbox', hecha:false});
      state.enfoque.agendaHoy.items.push({id:'t', ref:'m', t:'Visitar el museo', tipo:'tarea', h:'16:00', min:20});
      save();
    }""")
    p.reload()
    abrir_filtros()
    visibles('Repasar álgebra', 'Visitar el museo')
    pulsar(chip('estudio'))
    pulsar(chip('tarea'))
    visibles()
    pulsar(p.locator('[data-ag-ver-todo]'))
    visibles('Caminar', 'Repasar álgebra', 'Dibujar', 'Visitar el museo')
    expect(excluir).to_have_attribute('aria-pressed', 'false')
    expect(chip('todo')).to_have_attribute('aria-pressed', 'true')
    if ancho == 390:
        assert p.evaluate("JSON.parse(localStorage.getItem('ag-pestana')).k") == 'otro'
    else:
        # La selección individual de las versiones anteriores sigue siendo válida.
        p.evaluate("localStorage.setItem('ag-pestana', JSON.stringify({d:today(), k:'otro'}))")
        p.reload()
        abrir_filtros()
        visibles('Dibujar')
    assert not errores, errores
    print(ancho, 'selección múltiple, exclusiones, recarga, calendario y restablecimiento', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which('chromium'))
        try:
            for ancho in [320, 390, 1280]:
                comprobar(browser, ancho)
        finally:
            browser.close()
