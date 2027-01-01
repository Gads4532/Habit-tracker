"""Añadir conserva el borrador por cuenta y los selectores de hora al editar."""
from pathlib import Path
from shutil import which
from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
APP = 'https://app.test/?v=agenda'


def probar(browser, ancho):
    movil = ancho < 600
    p = browser.new_page(viewport={'width': ancho, 'height': 750}, color_scheme='dark' if movil else 'light',
                         is_mobile=movil, has_touch=movil, timezone_id='America/Caracas', service_workers='block')
    errores = []
    p.on('pageerror', lambda error: errores.append(str(error)))
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url == APP else r.fulfill(json={}))
    p.set_default_timeout(5000)
    p.clock.set_fixed_time('2026-12-10T12:15:00Z')
    p.goto(APP)
    p.locator('#ag-detalles').click()

    def tocar(selector):
        boton = p.locator(selector)
        boton.tap() if movil else boton.click()

    def abrir_rapido():
        tocar('.ag-menu summary')
        tocar('#ag-anadir-rapido')

    def sin_desbordar():
        assert p.locator('#sheet-body').evaluate('el => el.scrollWidth <= el.clientWidth + 1')

    titulo = p.locator('#qa-in')
    inicio = p.locator('#qa-h')
    fin = p.locator('#qa-fin')
    texto = 'Estudio Persona y Organización'
    abrir_rapido()
    botones = p.locator('[data-qa-tipo]')
    expect(botones).to_have_count(6)
    for boton in botones.all():
        expect(boton).to_be_in_viewport(ratio=1)
    titulo.fill(texto)
    tocar('[data-qc=hora]')
    tocar('[data-qh="15:30"]')
    expect(inicio).to_have_value('15:30')
    # Los selectores nativos siguen conectados después de input y change.
    original = inicio.element_handle()
    inicio.fill('17:05')
    assert original.evaluate('el => el.isConnected')
    fin.fill('17:50')
    sin_desbordar()
    tocar('[data-qa-tipo=estudio]')
    expect(p.locator('#ae-t')).to_have_value(texto)
    expect(p.locator('#ae-h')).to_have_value('17:05')
    expect(p.locator('#ae-fin')).to_have_value('17:50')
    sin_desbordar()
    p.locator('#ae-t').fill('Geometría')
    p.locator('#ae-fin').fill('18:10')
    tocar('#aa-volver')
    expect(titulo).to_have_value('Geometría')
    expect(p.locator('[data-qc=tipo]')).to_have_text('Estudio')
    expect(fin).to_have_value('18:10')
    tocar('[data-qa-tipo=estudio]')
    p.keyboard.press('Escape')
    expect(titulo).to_have_value('Geometría')
    tocar('#qa-x')
    p.reload()
    abrir_rapido()
    expect(titulo).to_have_value('Geometría')
    expect(inicio).to_have_value('17:05')
    expect(fin).to_have_value('18:10')
    tocar('[data-qa-tipo=estudio]')
    tocar('#ae-ok')
    expect(p.locator('#sheet')).to_be_hidden()
    assert p.evaluate("""state.enfoque.agendaHoy.items.some(x=>
        x.estL && x.t==='Geometría' && x.h==='17:05' && x.min===65)""")

    # La hoja «Añadir» de la lista abre Tarea y permite ir a Estudio y volver.
    tocar('#ag-add')
    tocar('#aa-nueva > summary')
    p.locator('#at-n').fill('Revisar el trabajo')
    p.locator('#at-h').fill('15:00')
    p.locator('#at-fin').fill('15:45')
    p.locator('#aa-tipos').select_option('estudio')
    expect(p.locator('#ae-t')).to_have_value('Revisar el trabajo')
    p.locator('#ae-fin').fill('15:55')
    tocar('#aa-volver')
    expect(p.locator('#aa-tipos')).to_have_value('tarea')
    expect(p.locator('#at-n')).to_have_value('Revisar el trabajo')
    expect(p.locator('#at-fin')).to_have_value('15:55')
    tocar('#aa-close')

    # Guardar desde el + después de volver mantiene Estudio y la fecha elegida.
    abrir_rapido()
    expect(titulo).to_have_value('')
    titulo.fill('Álgebra')
    tocar('[data-qc=dia]')
    tocar('[data-qa-dia="1"]')
    tocar('[data-qa-tipo=estudio]')
    p.locator('#ae-h').fill('08:00')
    p.locator('#ae-fin').fill('08:17')
    tocar('#aa-volver')
    expect(p.locator('[data-qc=tipo]')).to_have_text('Estudio')
    expect(p.locator('[data-qc=dia]')).to_have_text('Mañana')
    tocar('#qa-ok')
    assert p.evaluate("""window.planDuraciones('2026-12-11').items.some(x=>
        x.estL && x.t==='Álgebra' && x.h==='08:00' && x.min===17)""")

    abrir_rapido()
    expect(titulo).to_have_value('')
    titulo.fill('Actualizar el informe')
    tocar('[data-qc=tipo]')
    tocar('[data-qa-elegir=tarea]')
    tocar('[data-qc=dia]')
    tocar('[data-qa-dia="1"]')
    tocar('[data-qc=min]')
    tocar('[data-qm="25"]')
    tocar('[data-qc=hora]')
    inicio.fill('10:05')
    p.keyboard.press('Escape')
    abrir_rapido()
    expect(p.locator('[data-qc=tipo]')).to_have_text('Tarea')
    expect(p.locator('[data-qc=dia]')).to_have_text('Mañana')
    expect(fin).to_have_value('10:30')
    tocar('#sheet-body .hecho-btn')
    expect(p.locator('#sheet')).to_be_hidden()
    assert p.evaluate("""state.tareas.items.some(x=>x.titulo==='Actualizar el informe'
        && x.fecha==='2026-12-11' && x.hora==='10:05' && x.min===25)""")
    abrir_rapido()
    expect(titulo).to_have_value('')
    titulo.fill('Otro informe')
    tocar('[data-qc=dia]')
    tocar('[data-qa-dia="1"]')
    tocar('[data-qa-tipo=tarea]')
    expect(p.locator('#aa-crear')).to_contain_text('Mañana')
    p.locator('#at-h').fill('12:10')
    tocar('#aa-crear')
    assert p.evaluate("""state.tareas.items.some(x=>x.titulo==='Otro informe'
        && x.fecha==='2026-12-11' && x.hora==='12:10')""")
    abrir_rapido()
    expect(titulo).to_have_value('')
    titulo.fill('Borrador personal')
    tocar('#qa-x')
    p.evaluate("saveAuth({uid:'prueba',access_token:'simulado',expires_at:4102444800000})")
    # La otra cuenta entra en la vista breve y conserva su propia elección.
    expect(p.locator('#ag-detalles')).to_have_attribute('aria-expanded','false')
    tocar('#ag-detalles')
    abrir_rapido()
    expect(titulo).to_have_value('')
    tocar('#qa-x')
    p.evaluate('saveAuth(null)')
    expect(p.locator('#ag-detalles')).to_have_attribute('aria-expanded','true')
    abrir_rapido()
    expect(titulo).to_have_value('Borrador personal')
    tocar('#qa-descartar')
    tocar('#qa-x')
    abrir_rapido()
    expect(titulo).to_have_value('')
    assert not errores, errores
    print(ancho, 'Añadir, horas, Estudio, Atrás, descarte y aislamiento por cuenta', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which('chromium'))
        try:
            for ancho in [320, 390, 1280]:
                probar(browser, ancho)
        finally:
            browser.close()
