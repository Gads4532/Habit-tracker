"""Práctica a meta SMART, agenda y revisión de una semana en un perfil de prueba."""
from pathlib import Path
from runpy import run_path
from shutil import which

from playwright.sync_api import expect, sync_playwright


base = run_path(str(Path(__file__).with_name('aprendizaje-ui.py')))


def probar(browser, ancho):
    page = browser.new_page(viewport={'width': ancho, 'height': 820}, is_mobile=ancho < 600,
                            timezone_id='America/Caracas', service_workers='block', color_scheme='dark')
    errores = []
    page.on('pageerror', lambda e: errores.append(e.stack))
    page.route('**/*', base['responder'])
    page.set_default_timeout(12000)
    js, q = page.evaluate, page.locator
    base['preparar'](page)
    panel = q('#view-aprendizaje')
    hoja = q('#sheet-body')

    def pulsa(s):
        q(s).first.click()
        assert not errores, errores

    def ancho_ok():
        assert hoja.evaluate('e=>e.scrollWidth<=e.clientWidth+1'), ancho

    pulsa('[data-ap-ficha="1"]')
    pulsa('.ap-detalle details summary')
    expect(q('.ap-detalle a')).to_have_attribute('target', '_blank')
    pulsa('[data-ap-meta]')
    assert not js("PT.keys('aprendizaje:fuente:')"), 'Vínculo previo a guardar'
    titulo = 'Leer un cuento esta semana'
    q('#mt-n-t').fill(titulo)
    pulsa('#mt-ap-elegir')
    pulsa('#mt-ap-pick [data-ap-ficha="1"]')
    expect(q('#mt-n-t')).to_have_value(titulo)
    for _ in range(3):
        pulsa('#mt-n-sig')
    expect(q('[data-mt-ed]')).to_have_count(3)
    expect(q('#mt-n-pp')).to_have_value('Marca la página donde empiezas')
    expect(q('#mt-ap-min')).to_have_value('10')
    q('#mt-ap-min').fill('12')
    q('#mt-ap-hora').fill('17:00')
    ancho_ok()
    pulsa('#mt-n-sig')
    q('#mt-n-por').fill('Comentar la historia con mi familia')
    pulsa('#mt-n-sig')
    expect(q('#mt-ap')).to_be_visible()
    m = js('state.enfoque.metas.at(-1)')
    x = js('state.tareas.items.at(-1)')
    assert m['t'] == titulo and m['proposito']['area'] == 7
    assert x['min'] == 12 and x['hora'] == '17:00' and x['id'] == m['vinc'][0]['ref']
    assert js("id=>PT.get('aprendizaje:fuente:meta:'+id)", m['id']) == 1
    assert js("id=>PT.get('aprendizaje:fuente:tarea:'+id)", x['id']) == 1
    pulsa('#mt-ap')
    expect(q('.ap-detalle h2')).to_contain_text('Leer y llevar')
    pulsa('[data-ap-evento]')
    expect(q('#bt-e-t')).to_have_value('Leer y llevar la cuenta de páginas')
    pulsa('#bt-e-ok')
    page.wait_for_function("state.enfoque.metas.at(-1).vinc.some(x=>x.tipo==='bt')", timeout=6000)
    assert js("PT.get('aprendizaje:fuente:bt:'+state.enfoque.bloquesT.at(-1).id)") == 1
    page.reload()
    pulsa('[data-ap-revision]')
    q('[data-ap-meta-semana]').select_option(m['id'])
    q('[name=evidencia]').fill('Dos capítulos')
    q('[name=obstaculo]').fill('Ruido')
    q('[name=siguiente]').fill('Estudiar en la biblioteca')
    ancho_ok()
    pulsa('[data-ap-guardar-rev]')
    pulsa('[data-ap-prev]')
    expect(q('[name=evidencia]')).to_have_value('')
    pulsa('[data-ap-next]')
    expect(q('[name=evidencia]')).to_have_value('Dos capítulos')
    page.reload()
    expect(panel.locator('.ap-hero h2')).to_contain_text('Leer y llevar')
    pulsa('[data-ap-revision]')
    expect(q('[name=obstaculo]')).to_have_value('Ruido')
    pulsa('[data-ap-plan]')
    expect(q('[data-ap-titulo]')).to_have_value('Estudiar en la biblioteca')
    q('[data-ap-pasos]').fill('Prepara el libro\nLee una página')
    pulsa('[data-ap-arrancar]')
    expect(q('#temp-chip')).to_be_visible()
    expect(q('#ag-ap-ejecucion')).to_contain_text('Prepara el libro')
    pulsa('#ag-ap-ejecucion [data-ap-ejecutar]')
    pulsa('#temp-chip')
    expect(q('#tm-ap')).to_contain_text('Lee una página')
    pulsa('#tm-ap [data-ap-ejecutar]')
    pulsa('#tm-ap [data-ap-ejecutar]')
    assert not js('state.tareas.items.at(-1).hecha')
    fin = js('window.temp.estado().fin')
    pulsa('#tm-ap [data-ap-ver]')
    pulsa('[data-ap-cambiar]')
    pulsa('[data-ap-reemplazo] [data-ap-ficha="13"]')
    expect(q('#tm-ap')).to_contain_text('Escoge un ejemplo')
    pulsa('#tm-ap [data-ap-ver]')
    pulsa('[data-ap-ocultar]')
    expect(q('#ag-ap-ejecucion')).not_to_be_visible()
    pulsa('#tm-ap [data-ap-elegir]')
    pulsa('#tm-ap [data-ap-ficha="1"]')
    expect(q('#tm-ap')).to_contain_text('Práctica completada')
    assert js('window.temp.estado().fin') == fin
    page.goto(base['APP'])
    pulsa('[data-ap-historial]')
    expect(hoja).to_contain_text('Práctica completada')
    pulsa('button[data-indice="0"]')
    expect(q('[data-ap-check]:checked')).to_have_count(2)
    expect(q('.ap-pasos')).to_contain_text('Prepara el libro')
    assert not errores, errores
    print(ancho, 'meta, bloque, revisión, ejecución e historial')
    page.close()


if __name__ == '__main__':
    with sync_playwright() as pw, pw.chromium.launch(executable_path=which('chromium')) as browser:
        for ancho in [320, 1280]:
            probar(browser, ancho)
