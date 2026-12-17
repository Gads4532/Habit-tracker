"""Una pausa sigue la serie entre días y dispositivos, nunca el título."""
from pathlib import Path
from shutil import which

from playwright.sync_api import expect, sync_playwright


APP = 'https://app.test/?v='
HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()


def probar(browser, ancho):
    movil = ancho < 600
    p = browser.new_page(viewport={'width': ancho, 'height': 820}, is_mobile=movil,
                         has_touch=movil, timezone_id='America/Caracas', service_workers='block')
    p.set_default_timeout(6000)
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url.startswith(APP) else r.fulfill(json={}))
    p.clock.install(time='2026-12-14T12:00:00Z')
    p.goto(APP + 'agenda')
    p.evaluate("""() => {
      const e = state.enfoque, mañana = '2026-12-15';
      for (const id of ['diaria','otra']) state.tareas.items.push({
        id, lista:'inbox', titulo:'Repasar apuntes', fecha:today(), hecha:false,
        hora:id==='diaria' ? '09:00' : '', repite:id==='diaria' ? 'dia' : '', creado:Date.now()
      });
      const libre = {tipo:'libre', ref:'', t:'Ensayo breve', h:'10:00', min:15, hecho:false};
      e.agendaHoy.items.push({...libre,id:'libre-hoy',serieAgenda:'grupo'});
      e.agendaPlanes[mañana] = {fecha:mañana, organizado:Date.now(), items:[
        {...libre,id:'copia',serieAgenda:'grupo'}, {...libre,id:'independiente',h:'11:00'}
      ]};
      save();
    }""")
    p.reload()
    p.locator('#ag-detalles').click()
    tablero = p.locator('#ag-tablero-hoy')
    tareas = tablero.locator('.ag-it').filter(has_text='Repasar apuntes')
    libres = tablero.locator('.ag-it').filter(has_text='Ensayo breve')

    def pulsar(el):
        el.tap() if movil else el.click()

    def quitar(fila):
        pulsar(fila.locator('.ag-mas-fila'))
        pulsar(fila.locator('.ag-quitar-hoy'))
        form = p.locator('#ag-quitar-periodo')
        pulsar(form.locator('[name=alcance][value=siempre]'))
        pulsar(form.locator('[type=submit]'))
        expect(form).to_be_hidden()
        expect(fila).to_have_count(0)

    expect(tareas).to_have_count(2)
    quitar(tablero.locator('[data-id="auto:2026-12-14:tarea:diaria"]'))
    expect(tareas).to_have_count(1)
    expect(tablero.locator('[data-id="auto:2026-12-14:tarea:otra"]')).to_be_visible()
    quitar(tablero.locator('[data-id="libre-hoy"]'))

    # Completar desde Tareas debe generar la siguiente aunque esté fuera de Agenda.
    p.goto(APP + 'tareas')
    pulsar(p.locator('[data-task="diaria"] [data-tact=toggle]'))
    p.wait_for_function("state.tareas.items.some(x=>x.origen==='diaria')")
    p.goto(APP + 'agenda')
    p.reload()
    expect(tareas).to_have_count(1)
    expect(libres).to_have_count(0)
    assert p.evaluate("""() => {
      const hija = state.tareas.items.find(x=>x.origen==='diaria');
      const filas = agm.filas('2026-12-15');
      return hija?.fecha==='2026-12-15' && !hija.hecha &&
        !filas.some(x=>x.tipo==='tarea' && x.ref===hija.id) &&
        filas.filter(x=>x.tipo==='libre').map(x=>x.id).join() === 'independiente';
    }""")
    p.clock.set_system_time('2026-12-15T12:00:00Z')
    p.reload()
    expect(tablero.locator('[data-id="independiente"]')).to_be_visible()
    expect(libres).to_have_count(1)
    expect(tareas).to_have_count(0)

    # Una reactivación más nueva gana incluso si la copia anterior se guardó luego.
    p.evaluate("window.copiaAnterior = structuredClone(state)")
    pulsar(p.locator('.ag-menu summary'))
    pulsar(p.locator('[data-ag-pausas]'))
    pulsar(p.locator('#ag-pausas [data-ag-restaurar][aria-label*="Repasar apuntes"]'))
    expect(tareas).to_have_count(1)
    expect(libres).to_have_count(1)
    for inverso in [False, True]:
        assert p.evaluate("""inverso => {
          const a = structuredClone(copiaAnterior), b = structuredClone(state);
          a.cambiado = b.cambiado + 1000;
          const fusion = inverso ? mergeStates(a,b) : mergeStates(b,a);
          const reglas = Object.values(fusion.enfoque.agPausas);
          return reglas.length===2 && reglas.some(r=>r.clave==='tarea:diaria' && r.hasta==='2026-12-14') &&
            reglas.some(r=>r.clave==='libre:serie:grupo' && !r.baja && !r.hasta);
        }""", inverso)
    p.reload()
    expect(tareas).to_have_count(1)
    expect(libres).to_have_count(1)
    assert not errores, errores
    print(ancho, 'serie recurrente, homónimas, copias libres, reactivación y fusión', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw, pw.chromium.launch(executable_path=which('chromium')) as browser:
        for ancho in [390, 1280]:
            probar(browser, ancho)
