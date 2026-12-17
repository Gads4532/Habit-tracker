"""Flujo breve de agenda, duración y desplazamiento conjunto sin tocar citas fijas."""
from pathlib import Path
from shutil import which
from playwright.sync_api import expect, sync_playwright

HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
APP = 'https://app.test/?v=agenda'


def probar(browser, ancho):
    p = browser.new_page(viewport={'width': ancho, 'height': 844},
                         timezone_id='America/Caracas', service_workers='block')
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url == APP else r.fulfill(json={}))
    p.clock.set_fixed_time('2026-12-11T13:00:00Z')
    p.goto(APP)
    p.locator('#ag-detalles').click()
    p.locator('.ag-menu summary').click()
    p.locator('#ag-reorganizar').click()

    def actividad(titulo, hora):
        p.locator('#op-agregar').click()
        p.locator('#op-nombre').fill(titulo)
        p.locator('#op-inicio').fill(hora)
        p.locator('#op-actividad [data-minutos="30"]').click()
        p.locator('#op-actividad [type=submit]').click()
        fila = p.locator('#og-orden .og-r').filter(has_text=titulo)
        expect(fila).to_be_visible()
        assert fila.evaluate('e => e.scrollWidth <= e.clientWidth+1')

    actividad('Borrador', '10:00')
    p.locator('#op-cancelar').click()
    p.locator('.ag-menu summary').click()
    p.locator('#ag-reorganizar').click()
    expect(p.locator('#op-wrap')).not_to_contain_text('Borrador')
    actividad('Preparar el informe', '11:45')
    actividad('Revisar el informe', '16:00')
    expect(p.locator('#og-orden .og-r').filter(has_text='Preparar').locator('[data-tl-fin]')).to_have_value('12:15')
    p.locator('#op-ok').click()
    p.reload()
    p.get_by_role('button', name='Editar horas', exact=True).click()
    panel = p.locator('#ag-panel-horas')
    primero = panel.get_by_label('Hora de Preparar el informe')
    segundo = panel.get_by_label('Hora de Revisar el informe')
    segundo.fill('23:55')
    panel.locator('[data-mover-min="15"]').click()
    expect(primero).to_have_value('11:45')
    expect(panel.get_by_role('status')).to_contain_text('otro día')
    segundo.fill('16:00')
    panel.locator('[data-mover-min="15"]').click()
    expect(primero).to_have_value('12:00')
    expect(segundo).to_have_value('16:15')
    expect(panel.get_by_label('Fin de Preparar el informe')).to_have_value('12:30')
    panel.get_by_role('button', name='Guardar horas').click()
    p.reload()
    fila = p.locator('.ag-it').filter(has_text='Preparar el informe')
    expect(fila.locator('.ag-intervalo-corto')).to_contain_text('12:00 PM–12:30 PM')
    fila.locator('.ag-intervalo-corto').click()
    expect(fila.get_by_label('Inicio de Preparar el informe')).to_be_visible()
    expect(fila.get_by_label('Inicio de Preparar el informe')).to_have_value('12:00')
    expect(fila.get_by_label('Fin de Preparar el informe')).to_have_value('12:30')
    p.evaluate("window.orgPropuesta('2026-12-12')")
    actividad('Repasar derivadas', '09:15')
    p.locator('#op-ok').click()
    p.reload()
    assert p.evaluate("""state.enfoque.agendaPlan.items.some(x=>
        x.t==='Repasar derivadas' && x.h==='09:15' && x.min===30)""")
    assert not errores, errores
    print(ancho, 'borrador, actividad, intervalos, movimiento conjunto, mañana y recarga', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which('chromium'))
        try:
            for ancho in [320, 390, 1280]:
                probar(browser, ancho)
        finally:
            browser.close()
