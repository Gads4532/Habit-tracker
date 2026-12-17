"""Crea un plan desde Agenda y lo sigue desde Hábitos en móvil y escritorio."""
from pathlib import Path
from shutil import which

from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
URL = 'https://app.test/?v='


def probar(browser, ancho):
    movil = ancho < 600
    p = browser.new_page(viewport={'width': ancho, 'height': 750}, is_mobile=movil,
                         has_touch=movil, timezone_id='America/Caracas', service_workers='block')
    p.set_default_timeout(5000)
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url.startswith(URL) else r.fulfill(json={}))

    def pulsar(selector):
        boton = p.locator(selector)
        if movil:
            boton.tap()
        else:
            boton.click()

    def fecha(dia):
        p.clock.set_fixed_time(f'2026-12-{dia}T14:00:00Z')

    hoja = p.locator('#sheet-body')
    vinculo = p.locator('#list .mp-vinculo')
    lista = p.locator('.ag-lista')

    def abrir_meta_del_habito():
        expect(vinculo).to_be_hidden()
        pulsar('#list .habit:has(> .mp-vinculo) > .row > .title')
        expect(vinculo).to_be_visible()
        pulsar('#list .mp-vinculo')

    def sin_desborde():
        assert hoja.evaluate('el => el.scrollWidth <= el.clientWidth + 1'), ancho

    fecha(10)
    p.goto(URL + 'agenda')
    pulsar('#ag-detalles')
    pulsar('[aria-controls="ag-util-metas"]')
    pulsar('.ag-utiles [data-mp-lista]')
    pulsar('#sheet-body [data-mp-nueva]')
    pulsar('[data-mp-ej=estudio]')
    p.locator('#mp-base [name=t]').fill('Dominar cálculo')
    sin_desborde()
    pulsar('#mp-base button[type=submit]')
    fase1 = p.locator('[data-fase="0"]')
    expect(fase1.locator('.mp-vista')).to_contain_text('1 guía de ejercicios')
    fase1.locator('[name=veces]').fill('1')
    fase1.locator('[name=resultado]').fill('Resolver una guía sin ayuda')
    fase1.locator('[name=motivo]').fill('Reconocer mis dudas')
    expect(fase1.locator('[name=fecha]')).to_have_value('2026-12-10')
    expect(fase1.locator('[name=criterio]')).to_have_value('completo')
    sin_desborde()
    pulsar('#mp-guardar')
    expect(hoja).to_contain_text('Fase 1 de 3')
    origen = hoja.locator('.mp-hoy .mp-origen')
    expect(origen).to_be_visible()
    expect(origen).to_have_text('Hábito · Estudio')
    expect(hoja.locator('[data-mp-min]')).to_have_count(0)
    sin_desborde()
    pulsar('#mp-cerrar')
    expect(lista).to_contain_text('Resolver 1 guía de ejercicios')
    expect(lista).to_contain_text('Dominar cálculo')
    expect(lista).not_to_contain_text('Resolver 2 guías')
    fila = lista.locator('.ag-it').filter(has_text='Resolver 1 guía de ejercicios')
    expect(fila.locator('.ag-origen')).to_contain_text('Hábito')
    expect(fila).to_contain_text('Hábito · Estudio')
    meta = fila.locator('.ag-vinculos [data-mp-ver]')
    expect(meta).to_be_visible()
    for texto in ['Meta', 'Dominar cálculo', 'Fase 1/3', '0/1']:
        expect(meta).to_contain_text(texto)
    pulsar('.ag-lista .ag-it .ag-vinculos [data-mp-ver]')
    expect(hoja).to_contain_text('Dominar cálculo')
    expect(hoja).to_contain_text('Fase 1 de 3')
    # La ficha debe respetar los datos de este día y volver a la misma fase al guardar.
    pulsar('[data-mp-dia]')
    p.locator('#ag-hab-lugar').fill('En la biblioteca')
    pulsar('#ag-hab-hora [type=submit]')
    expect(hoja.locator('.mp-hoy')).to_contain_text('En la biblioteca')
    expect(hoja.locator('.mp-hoy')).not_to_contain_text('En mi escritorio')
    pulsar('#mp-cerrar')
    p.goto(URL + 'hoy')
    expect(vinculo).to_have_count(1)
    expect(vinculo).to_contain_text('Fase 1/3')
    abrir_meta_del_habito()
    pulsar('[data-mp-hoy]')
    expect(hoja).to_contain_text('Mañana · Fase 2 de 3')
    expect(hoja.locator('.mp-tramo').first).to_contain_text('1/1')
    expect(hoja.locator('[data-mp-hoy]')).to_have_count(0)
    pulsar('[data-mp-deshacer]')
    expect(hoja).to_contain_text('Fase 1 de 3')
    expect(hoja.locator('.mp-hoy')).to_contain_text('0/1')
    pulsar('[data-mp-hoy]')
    expect(hoja).to_contain_text('Mañana · Fase 2 de 3')
    pulsar('#mp-cerrar')
    p.reload()
    expect(vinculo).to_contain_text('1/1')
    expect(p.locator('#list')).not_to_contain_text('Resolver 2 guías')

    # La fase siguiente sustituye la anterior únicamente al cambiar de día.
    fecha(11)
    p.reload()
    expect(vinculo).to_have_count(1)
    expect(vinculo).to_contain_text('Fase 2/3')
    expect(p.locator('#list')).to_contain_text('Resolver 2 guías de ejercicios')
    expect(p.locator('#list')).not_to_contain_text('Resolver 1 guía')
    abrir_meta_del_habito()
    pulsar('#mp-pausa')
    expect(hoja.locator('#mp-pausa')).to_have_text('Reanudar')
    pulsar('#mp-cerrar')
    p.goto(URL + 'agenda')
    expect(lista).not_to_contain_text('Resolver 2 guías')
    pulsar('[aria-controls="ag-util-metas"]')
    pulsar('.ag-utiles [data-mp-lista]')
    pulsar('#sheet-body .mp-panel summary')
    pulsar('#sheet-body [data-mp-ver]')
    pulsar('#mp-pausa')
    expect(hoja.locator('#mp-pausa')).to_have_text('Pausar')
    expect(hoja.locator('[data-mp-hoy]')).to_be_visible()
    tramos = hoja.locator('.mp-tramo')
    otros = [tramos.nth(i).inner_text() for i in [0, 2]]
    assert 'Reconocer mis dudas' in otros[0] and 'Resolver una guía sin ayuda' in otros[0]
    pulsar('[data-mp-editar-fase="1"]')
    expect(hoja.locator('[data-fase]')).to_have_count(1)
    fase2 = p.locator('[data-fase="1"]')
    fase2.locator('[name=fase]').fill('Práctica de derivadas')
    fase2.locator('[name=resultado]').fill('Derivar polinomios sin apuntes')
    fase2.locator('[name=motivo]').fill('Preparar el parcial')
    fase2.locator('[name=veces]').fill('2')
    fase2.locator('[name=fecha]').fill('2026-12-12')
    fase2.locator('[name=criterio]').select_option('minimo')
    fase2.locator('[name=hora]').fill('15:30')
    fase2.locator('[name=categoria]').select_option('laboral')
    fase2.locator('[name=unidad]').fill('documentos de ejercicios')
    expect(fase2.locator('.mp-vista')).to_contain_text('2 documentos de ejercicios')
    sin_desborde()
    pulsar('#mp-guardar')
    expect(hoja).to_contain_text('Práctica de derivadas')
    expect(origen).to_have_text('Hábito · Trabajo')
    expect(tramos.first.locator('.mp-origen')).to_have_text('Hábito · Estudio')
    expect(hoja.locator('.mp-hoy')).to_contain_text('En mi escritorio')
    expect(tramos.nth(1)).to_contain_text('Derivar polinomios sin apuntes')
    expect(tramos.nth(1)).to_contain_text('Preparar el parcial')
    expect(tramos.nth(1)).to_contain_text('El mínimo también cuenta')
    expect(tramos.nth(1)).not_to_contain_text('Total previsto')
    expect(tramos.nth(2)).to_contain_text('Total previsto · 21 guías de ejercicios')
    expect(hoja.locator('[data-mp-min]')).to_be_visible()
    expect(hoja.locator('.mp-tramo').first).to_contain_text('1/1')
    expect(hoja.locator('.mp-hoy')).to_contain_text('3:30 PM')
    expect(hoja.locator('.mp-hoy')).to_contain_text('0/2')
    pulsar('#mp-cerrar')
    p.reload()
    expect(lista).to_contain_text('Resolver 2 documentos de ejercicios')
    expect(lista).not_to_contain_text('Resolver 2 guías')
    p.goto(URL + 'hoy')
    expect(vinculo).to_have_count(1)
    abrir_meta_del_habito()
    assert [tramos.nth(i).inner_text() for i in [0, 2]] == otros
    pulsar('[data-mp-hoy]')
    expect(hoja.locator('.mp-hoy')).to_contain_text('1 de 2')
    expect(hoja.locator('.mp-hoy')).to_contain_text('0/2')
    pulsar('[data-mp-hoy]')
    expect(hoja.locator('.mp-hoy')).to_contain_text('1/2')
    pulsar('[data-mp-deshacer]')
    expect(hoja.locator('.mp-hoy')).to_contain_text('0/2')
    pulsar('[data-mp-hoy]')
    pulsar('[data-mp-hoy]')
    pulsar('#mp-cerrar')

    # Dejar pasar un día mantiene los avances y propone retomar con el mínimo.
    fecha(13)
    p.reload()
    expect(vinculo).to_contain_text('1/2')
    abrir_meta_del_habito()
    expect(hoja.locator('.mp-hoy')).to_contain_text('Para retomar hoy')
    expect(hoja.locator('.mp-hoy')).to_contain_text('Leer el primer enunciado')
    expect(tramos.nth(1)).to_contain_text('Plazo vencido')
    pulsar('[data-mp-min]')
    expect(tramos.nth(1)).to_contain_text('2/2')
    expect(hoja).to_contain_text('Mañana · Fase 3 de 3')
    assert not errores, errores
    print(ancho, 'creación, cambio de fase, pausa, edición y progreso diario', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which('chromium'))
        try:
            for ancho in [320, 1280]:
                probar(browser, ancho)
        finally:
            browser.close()
