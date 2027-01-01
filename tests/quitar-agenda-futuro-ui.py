"""Quitar desde la lista de una fecha futura antes y después de confirmar el día."""
from pathlib import Path
from shutil import which

from playwright.sync_api import expect, sync_playwright


URL = 'https://app.test/?v=agenda'
HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()


def probar(browser, ancho):
    movil = ancho < 600
    p = browser.new_page(viewport={'width': ancho, 'height': 820}, is_mobile=movil,
                         has_touch=movil, timezone_id='America/Caracas', service_workers='block')
    p.set_default_timeout(7000)
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url == URL else r.fulfill(json={}))
    p.clock.install(time='2026-12-10T12:00:00Z')
    p.goto(URL)
    p.evaluate("""() => {
      state.habits = [{id:'r', rutina:true, nombre:'Antes de salir'},
        ...['Preparar mochila','Llenar botella','Revisar llaves','Caminar'].map((nombre,i) => ({
          id:'h'+i, nombre, padre:i<3 ? 'r' : '', orden:i, modo:'check', meta:1, min:5,
          dias:[0,1,2,3,4,5,6], horas:[['08:00','08:05','08:10','09:00'][i]],
          creado:today(), beneficios:[], contras:[]
        }))];
      state.tareas.items.push({id:'carta', titulo:'Enviar carta', hora:'10:00', min:20,
        fecha:'2026-12-11', hecha:false, lista:'inbox'});
      state.enfoque.agendaHist = {'2026-12-09': [
        {id:'ayer',t:'Preparar informe',h:'16:00',tipo:'libre',min:20}
      ]};
      save();
    }""")
    p.reload()
    futura = p.locator('.agd-fut')
    rutina = futura.locator('.ag-rut-dia').filter(has_text='Antes de salir')
    paso = rutina.locator('.agm-it').filter(has_text='Llenar botella')
    tarea = futura.locator('.agm-it').filter(has_text='Enviar carta')
    habito = futura.locator('.agm-it').filter(has_text='Caminar')
    form = p.locator('#ag-quitar-periodo')

    def pulsar(el):
        el.tap() if movil else el.click()

    def dia(delta):
        pulsar(p.locator(f'[data-agd="{delta}"]').first)

    def quitar(fila):
        boton = fila.locator(':scope > [data-agm-quitar]')
        expect(boton).to_be_visible()
        expect(boton).to_have_attribute('aria-haspopup', 'dialog')
        assert boton.bounding_box()['height'] >= 44
        assert futura.evaluate('el => el.scrollWidth <= el.clientWidth + 1')
        pulsar(boton)
        expect(form).to_be_visible()
        expect(form.locator('[name=alcance][value=dia]')).to_be_checked()
        expect(fila).to_have_count(1)
        pulsar(form.locator('[type=submit]'))
        expect(form).to_be_hidden()
        expect(fila).to_have_count(0)
        assert not errores, errores

    # La propuesta aún no está confirmada. Quitar solo un paso y conservar los demás.
    dia(1)
    habito.locator('[data-ac-inicio]').fill('14:10')
    pulsar(habito.locator('[data-agm-quitar]'))
    expect(form).to_be_visible()
    # La fecha base es la que se está viendo. No se admiten semanas sin días ni plazos vacíos.
    pulsar(form.locator('[name=alcance][value=semana]'))
    pulsar(form.locator('[name=dias][value="4"]'))
    expect(form.locator('[type=submit]')).to_be_disabled()
    pulsar(form.locator('[name=alcance][value=cantidad]'))
    form.locator('[name=cantidad]').fill('0')
    expect(form.locator('[type=submit]')).to_be_disabled()
    form.locator('[name=cantidad]').fill('3')
    expect(form.locator('[role=status]')).to_contain_text('13 dic')
    p.keyboard.press('Escape')
    expect(form).to_be_hidden()
    expect(habito).to_be_visible()
    pulsar(rutina.locator('summary'))
    expect(rutina.locator(':scope > [data-agm-rut=r]')).to_be_visible()
    quitar(paso)
    expect(rutina.locator('.agm-it')).to_have_count(2)
    expect(habito.locator('[data-ac-inicio]')).to_have_value('14:10')
    pulsar(futura.locator('[data-ag-confirmar]'))
    expect(futura.locator('[data-ag-confirmada]')).to_be_visible()
    p.reload()
    dia(1)
    expect(futura.locator('[data-ag-confirmada]')).to_be_visible()
    expect(paso).to_have_count(0)
    expect(rutina.locator('.agm-it')).to_have_count(2)

    # La tarea también tiene Mover. Su botón Quitar no debe abrirlo ni cambiar la fecha.
    expect(tarea.locator('[data-agm-it]')).to_be_visible()
    quitar(tarea)
    pulsar(rutina.locator('summary'))
    quitar(rutina)
    p.reload()
    expect(p.locator('#ag-tablero-hoy [data-rut=r]')).to_contain_text('de 3')
    assert p.evaluate("""state.tareas.items.some(t => t.id==='carta' &&
        t.fecha==='2026-12-11' && !t.hecha)""")
    dia(1)
    expect(futura.locator('[data-ag-confirmada]')).to_be_visible()
    expect(tarea).to_have_count(0)
    expect(rutina).to_have_count(0)
    expect(habito).to_be_visible()
    dia(1)
    expect(rutina.locator('.agm-it')).to_have_count(3)
    expect(paso).to_have_count(1)
    dia(0)
    dia(-1)
    expect(p.locator('.agd-it').filter(has_text='Preparar informe')).to_be_visible()
    expect(p.locator('[data-agm-quitar]')).to_have_count(0)
    assert not errores, errores
    print(ancho, 'quitar en propuesta y día confirmado, recarga y otras fechas intactas', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which('chromium'))
        try:
            for ancho in (320, 1280):
                probar(browser, ancho)
        finally:
            browser.close()
