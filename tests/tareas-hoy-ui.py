"""Una tarea con fecha de hoy se ve en su franja, aunque el día ya esté organizado."""
from pathlib import Path
from shutil import which
from playwright.sync_api import expect, sync_playwright


APP = 'https://app.test/?v='
HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()


def probar(browser, ancho, organizada):
    movil = ancho < 600
    p = browser.new_page(viewport={'width': ancho, 'height': 850}, timezone_id='America/Caracas',
                         is_mobile=movil, has_touch=movil, reduced_motion='reduce', service_workers='block')
    p.set_default_timeout(6500)
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url.startswith(APP) else r.fulfill(json={}))
    p.clock.set_fixed_time('2026-12-13T16:00:00Z')
    p.goto(APP + 'agenda')
    # Simula una tarea que ya se había guardado en Tareas y otra retirada a propósito.
    p.evaluate("""organizada => {
      const a = state.enfoque.agendaHoy;
      if (organizada) {
        a.organizado = Date.now() - 60000;
        if (organizada === 'vistos') a.vistos = ['tarea:omitida', 'tarea:posterior'];
        state.tareas.items.push({id:'posterior', lista:'inbox', titulo:'Corregir ensayo', fecha:today(),
          hora:'13:10', hecha:false, creado:Date.now()});
        if (a.vistos?.includes('tarea:omitida')) state.tareas.items.push({
          id:'omitida', lista:'inbox', titulo:'Excluir al planificar', fecha:today(), hecha:false,
          creado:a.organizado - 1000});
      }
      a.quit = {'tarea:retirada': Date.now()};
      for (const id of ['anterior', 'retirada']) {
        state.tareas.items.push({id, lista:'inbox', titulo:'Propuesta ' + id, fecha:today(), hecha:false});
      }
      save();
    }""", organizada)

    def pulsar(el):
        el.tap() if movil else el.click()

    def crear(texto, nombre):
        campo = p.locator('#tadd-input')
        campo.fill(texto)
        campo.press('Enter')
        expect(p.locator('.ttitle').filter(has_text=nombre)).to_be_visible()

    def editar(nombre):
        pulsar(p.locator('.ttitle').filter(has_text=nombre))
        expect(p.locator('#t-title')).to_have_value(nombre)

    p.goto(APP + 'tareas')
    crear('Preparar informe hoy a las 17:45 20 min', 'Preparar informe')
    crear('Leer tesis hoy', 'Leer tesis')
    crear('Comprar libro mañana a las 10:00', 'Comprar libro')
    crear('Práctica nueva', 'Práctica nueva')
    crear('Borrador aparte', 'Borrador aparte')
    editar('Práctica nueva')
    pulsar(p.locator('[data-tf=hoy]'))

    tablero = p.locator('.ag-tablero')
    tarde = tablero.get_by_role('region', name='Tarde', exact=True)
    sin_hora = tablero.get_by_role('region', name='Sin hora', exact=True)
    informe = tarde.locator('.ag-it').filter(has_text='Preparar informe')

    def comprobar_hoy():
        expect(informe).to_have_count(1)
        expect(informe.locator('[name=inicio]')).to_have_value('17:45')
        expect(informe.locator('[name=fin]')).to_have_value('18:05')
        for titulo in ('Leer tesis', 'Práctica nueva', 'Propuesta anterior'):
            expect(sin_hora.locator('.ag-it').filter(has_text=titulo)).to_have_count(1)
        if organizada:
            expect(tarde.locator('.ag-it').filter(has_text='Corregir ensayo')).to_have_count(1)
        for titulo in ('Comprar libro', 'Borrador aparte', 'Propuesta retirada', 'Excluir al planificar'):
            expect(tablero).not_to_contain_text(titulo)
        refs = p.evaluate("state.enfoque.agendaHoy.items.filter(x => x.tipo==='tarea').map(x => x.ref)")
        assert len(refs) == len(set(refs)), refs

    p.goto(APP + 'agenda')
    comprobar_hoy()
    p.reload()
    comprobar_hoy()

    # Mover desde los chips de Tareas y devolver con el selector de fecha.
    p.goto(APP + 'tareas')
    editar('Preparar informe')
    pulsar(p.locator('[data-tf=manana]'))
    p.goto(APP + 'agenda')
    expect(tablero).to_be_visible()
    expect(tablero).not_to_contain_text('Preparar informe')
    pulsar(p.locator('[data-agd="1"]').first)
    manana = p.locator('.agd-rows')
    expect(manana).to_contain_text('Comprar libro')
    expect(manana.locator('.agd-it').filter(has_text='Preparar informe')).to_have_count(1)

    p.goto(APP + 'tareas')
    editar('Preparar informe')
    p.locator('#t-date').fill('2026-12-13')
    pulsar(p.locator('#t-go'))
    p.goto(APP + 'agenda')
    comprobar_hoy()
    pulsar(p.locator('[data-agd="1"]').first)
    expect(manana).to_contain_text('Comprar libro')
    expect(manana).not_to_contain_text('Preparar informe')
    # Una decisión explícita puede recuperar la retirada sin escribirla de nuevo.
    p.goto(APP + 'tareas')
    editar('Propuesta retirada')
    pulsar(p.locator('[data-tf=hoy]'))
    p.goto(APP + 'agenda')
    expect(sin_hora.locator('.ag-it').filter(has_text='Propuesta retirada')).to_have_count(1)
    marca = p.evaluate('state.enfoque.agendaHoy.quit["tarea:retirada"]')
    assert marca < 0
    assert not errores, errores
    print(ancho, 'Tareas con y sin hora, recarga, cambio de fecha y vuelta a hoy', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        with pw.chromium.launch(executable_path=which('chromium')) as browser:
            for ancho in [320, 390, 1280]:
                probar(browser, ancho, organizada='vistos' if ancho == 1280 else ancho != 320)
