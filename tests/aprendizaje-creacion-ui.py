"""Prácticas en tareas y bloques con borradores editables y asociaciones que persisten."""
from pathlib import Path
from shutil import which

from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
TITULO = 'Ensayar una exposición y pedir una mejora'
PASOS = 'Escoge un ejemplo para la idea principal\nEnsaya en voz alta con ese ejemplo\nPide a alguien que señale una parte confusa'


def probar(browser, ancho, vista):
    movil = ancho < 600
    url = 'https://app.test/?v=' + vista
    page = browser.new_page(viewport={'width': ancho, 'height': 750}, color_scheme='dark' if movil else 'light',
                            is_mobile=movil, has_touch=movil, timezone_id='America/Caracas', service_workers='block')
    errores = []
    page.on('pageerror', lambda e: errores.append(e.stack))
    page.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html') if r.request.url == url else r.fulfill(json={}))
    page.set_default_timeout(10000)
    page.add_init_script("localStorage.setItem('habit-solo-local','1')")
    page.clock.set_fixed_time('2026-12-10T12:15:00Z')
    page.goto(url)
    loc = page.locator
    js = page.evaluate

    def elegir(prefijo, primera=True):
        loc('#' + prefijo + '-practica').click()
        selector = loc('#' + prefijo + '-opciones .ap-picker')
        selector.locator('input').fill('ensayar una exposición')
        assert selector.evaluate('e => e.scrollWidth <= e.clientWidth+1')
        selector.locator('[data-ap-ficha="13"]').click()
        expect(selector).to_have_count(0)
        if primera:
            expect(loc('#' + prefijo + ('-nota' if prefijo == 'bt-e' else '-pasos'))).to_have_value(PASOS)
        assert js('document.documentElement.scrollWidth <= innerWidth+1')
        if prefijo != 'tadd':
            assert loc('#sheet-body').evaluate('el => el.scrollWidth <= el.clientWidth + 1')

    def tarea(titulo, minutos, detalle, ficha=13):
        x = js('state.tareas.items.at(-1)')
        assert (x['titulo'], x.get('min'), x['detalle']) == (titulo, minutos, detalle), x
        assert js("id=>PT.get('aprendizaje:fuente:tarea:'+id)", x['id']) == ficha
        return x

    if vista == 'tareas':
        loc('#tadd-input').fill('Mi propia tarea')
        loc('#tadd-practica').click()
        loc('#tadd-opciones [data-ap-cancelar]').click()
        expect(loc('#tadd-input')).to_have_value('Mi propia tarea')
        elegir('tadd')
        expect(loc('#tadd-input')).to_have_value('Mi propia tarea')
        expect(loc('#tadd-minutos')).to_have_value('20')
        loc('#tadd-minutos').fill('33')
        loc('#tadd-pasos').fill('Editar borrador')
        elegir('tadd', primera=False)
        expect(loc('#tadd-minutos')).to_have_value('33')
        loc('#tadd-input').press('Enter')
        tarea('Mi propia tarea', 33, 'Editar borrador')
        elegir('tadd')
        expect(loc('#tadd-input')).to_have_value(TITULO)
        loc('#tadd-quitar').click()
        expect(loc('#tadd-input')).to_have_value('')
        loc('#tadd-input').fill('Tarea sin práctica')
        loc('#tadd .plus').click()
        tarea('Tarea sin práctica', None, '', None)
        loc('#tadd-input').fill('Revisar el borrador mañana 45 min')
        elegir('tadd')
        expect(loc('#tadd-minutos')).to_have_value('45')
        loc('#tadd .plus').click()
        assert js('state.tareas.items.at(-1).min===45')

        js("window.bt.ui.editor({})")
        loc('#bt-e-t').fill('Mi bloque')
        loc('#bt-e-min [data-m="50"]').click()
        elegir('bt-e')
        expect(loc('#bt-e-t')).to_have_value('Mi bloque')
        loc('#bt-e-h').fill('13:00')
        expect(loc('#bt-e-fin')).to_have_value('13:50')
        loc('#bt-e-x').click()
        assert js("!Object.keys(state.patrones).some(k=>k.startsWith('aprendizaje:fuente:bt:'))")
        js("window.bt.ui.editor({})")
        elegir('bt-e')
        expect(loc('#bt-e-t')).to_have_value(TITULO)
        loc('#bt-e-h').fill('13:00')
        expect(loc('#bt-e-fin')).to_have_value('13:20')
        loc('#bt-e-nota').fill('Mi nota')
        loc('#bt-e-ok').click()
        page.reload()
        expect(loc('#tadd-practica')).to_be_visible()
        b = js('state.enfoque.bloquesT.at(-1)')
        assert b['nota'] == 'Mi nota' and b['min'] == 20
        assert js("id=>PT.get('aprendizaje:fuente:bt:'+id)", b['id']) == 13
    else:
        loc('#ag-detalles').click()
        loc('#ag-add').click()
        loc('#aa-nueva > summary').click()
        loc('#at-n').fill('Revisar el trabajo')
        loc('#at-h').fill('15:00')
        elegir('at')
        expect(loc('#at-n')).to_have_value('Revisar el trabajo')
        expect(loc('#at-fin')).to_have_value('15:20')
        loc('#at-pasos').fill('Revisar dos borradores')
        loc('#at-fin').fill('15:55')
        loc('#aa-tipos').select_option('estudio')
        loc('#aa-volver').click()
        expect(loc('#at-pasos')).to_have_value('Revisar dos borradores')
        expect(loc('#at-fin')).to_have_value('15:55')
        loc('#aa-crear').click()
        tarea('Revisar el trabajo', 55, 'Revisar dos borradores')

        loc('.ag-menu summary').click()
        loc('#ag-anadir-rapido').click()
        loc('#qa-in').fill('Otro informe')
        loc('[data-qc=dia]').click()
        loc('[data-qa-dia="1"]').click()
        loc('[data-qa-tipo=tarea]').click()
        elegir('at')
        loc('#at-pasos').fill('Editar los cambios')
        loc('#aa-sin-hora').click()
        assert tarea('Otro informe', 20, 'Editar los cambios')['fecha'] == '2026-12-11'

        js('window.organizarDia()')
        expect(loc('#ot-practica')).to_have_count(1)
        loc('#ot-practica').evaluate("e=>e.closest('details').open=true")
        elegir('ot')
        expect(loc('#ot-ex')).to_have_value(PASOS.splitlines()[-1])
        loc('#ot-pasos').fill('Confirmar')
        loc('#ot-crear').click()
        tarea(TITULO, 20, 'Confirmar')
        loc('#og-cancel').click()

        js("""() => {
          state.enfoque.metas=mtNorm([{id:'meta1',t:'Mi meta',inicio:today(),fecha:'2027-03-01',
            proposito:{area:4,horizonte:'corto'},modo:'numero',meta:20,unidad:'sesiones'}]);
          save(); window.mt.abrir('meta1');
        }""")
        loc('#mt-f-nuevo').click()
        loc('[data-mt-nv=tarea]').click()
        elegir('mt-nv')
        expect(loc('#mt-nv-tt')).to_have_value(TITULO)
        loc('#mt-nv-pasos').fill('Añadir a mi meta')
        loc('#mt-nv-tok').click()
        x = tarea(TITULO, 20, 'Añadir a mi meta')
        assert js("id=>window.mt.de('tarea',id).includes('meta1')", x['id'])

    assert not errores, errores
    print(ancho, vista, 'borrador, selector, duración, pasos, vínculo y cancelación')
    page.close()


with sync_playwright() as pw, pw.chromium.launch(executable_path=which('chromium')) as browser:
    for ancho in [320, 1280]:
        for vista in ['tareas', 'agenda']:
            probar(browser, ancho, vista)
