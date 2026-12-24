"""Propósito, tres horizontes SMART, áreas, rangos y correcciones sin XP duplicado."""
from pathlib import Path
from shutil import which
from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
APP = 'https://app.test/?v=metas'


def comprobar(browser, ancho):
    movil = ancho < 600
    p = browser.new_page(viewport={'width': ancho, 'height': 844},
                         color_scheme='dark' if ancho == 390 else 'light',
                         is_mobile=movil, has_touch=movil, service_workers='block',
                         timezone_id='America/Caracas')
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.add_init_script("localStorage.setItem('habit-solo-local','1')")
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url == APP else r.fulfill(json={}))
    p.set_default_timeout(10000)
    p.clock.set_fixed_time('2026-02-02T15:00:00Z')
    p.goto(APP, timeout=30000)
    el = p.locator
    hoja = el('#sheet-body')

    def cabe():
        assert hoja.evaluate('b=>b.scrollWidth <= b.clientWidth+1'), ancho
        assert p.evaluate('document.documentElement.scrollWidth <= innerWidth+1'), ancho

    def tocar(selector):
        boton = el(selector)
        boton.tap() if movil else boton.click()

    def xp():
        return p.evaluate('state.enfoque.xp.total')

    antes = xp()
    tocar('#mt-proposito')
    expect(el('#pp-titulo')).to_have_text('Propósito')
    expect(el('[data-pp-area]')).to_have_count(15)
    expect(hoja).to_contain_text('0 XP')
    tocar('#sheet-body .pp details:has(.pp-ranks) > summary')
    expect(el('.pp-ranks > span')).to_have_count(6)
    expect(el('.pp-ranks')).to_contain_text('Maestro')
    cabe()
    tocar('#pp-editar')
    el('#pp-frase').fill('Ayudar a mi comunidad')
    el('#pp-sentido').fill('Compartir el conocimiento')
    el('#pp-aporte').fill('Enseñar a quienes estén empezando')
    el('#pp-paso').fill('Elegir un tema')
    for k in ['corto', 'medio', 'largo']:
        el('#pp-'+k).fill('Mi visión a '+k+' plazo')
    tocar('#pp-guardar')
    tocar('#pp-vision > summary')
    tocar('#pp-vision details:first-of-type > summary')
    expect(hoja).to_contain_text('Mi visión a corto plazo')
    tocar('[data-pp-filtro="2"]')
    expect(el('[data-pp-area]:visible')).to_have_count(3)
    el('#pp-buscar').fill('2')
    expect(el('[data-pp-area]:visible')).to_have_count(1)
    tocar('[data-pp-area="2"]')
    tocar('#pp-editar')
    el('#pp-nombre').fill('Educación y formación continua')
    el('#pp-frase').fill('Dar tutorías de economía <b>en casa</b>')
    el('#pp-corto').fill('Preparar una guía')
    cabe()
    tocar('#pp-guardar')
    expect(el('.pp-box')).to_contain_text('<b>en casa</b>')
    expect(el('.pp-box b b')).to_have_count(0)
    assert xp() == antes
    fechas = {'corto': '2026-05-02', 'medio': '2027-02-02', 'largo': '2029-02-02'}
    for k in fechas:
        tocar('[data-pp-nueva='+k+']')
        if k != 'corto':
            tocar('#pp-ejemplo')
            expect(el('#mt-n-t')).to_have_value('Resolver y corregir guías de práctica')
        el('#mt-n-t').fill('Preparar guías de economía')
        tocar('#mt-n-sig')
        if k != 'corto':
            expect(el('#mt-n-meta')).to_have_value('48' if k == 'medio' else '144')
        el('#mt-n-met').fill('Guías completadas')
        el('#mt-n-meta').fill('2')
        el('#mt-n-uni').fill('guías')
        tocar('#mt-n-sig')
        expect(el('#mt-n-f')).to_have_value(fechas[k])
        if k != 'corto':
            for _ in range(3):
                tocar('#mt-n-atras')
            continue
        tocar('#mt-n-sig')
        tocar('#mt-n-sig')
        tocar('#mt-n-sig')
        expect(el('#mt-n-err')).to_contain_text('importa')
        el('#mt-n-por').fill('Para apoyar las tutorías')
        tocar('#mt-n-sig')
        expect(el('#mt-f-proposito')).to_contain_text('Corto plazo')
        tocar('#mt-f-1')
        tocar('#mt-f-1')
        expect(el('#mt-f-proposito')).to_contain_text('155 XP')
        tocar('#mt-f-proposito')
        expect(hoja.locator('.pp-banner')).to_contain_text('Oro')
        tocar('[data-pp-meta]')
        p.once('dialog', lambda d: d.accept())
        el('[data-mt-avx]').last.click()
        expect(el('#mt-f-proposito')).to_contain_text('· 5 XP')
        el('[data-mt-et-ok]').first.click()
        expect(el('#mt-f-proposito')).to_contain_text('35 XP')
        tocar('#mt-f-proposito')
        expect(hoja.locator('.pp-banner')).to_contain_text('Plata')
    cabe()
    p.reload(timeout=30000)
    expect(el('#mt-proposito')).to_contain_text('35 XP')
    expect(el('#mt-proposito')).to_contain_text('Ayudar a mi comunidad')
    tocar('#buscar-opciones')
    el('#buscar-opciones-campo').fill('proposito')
    el('#buscar-opciones-campo').press('Enter')
    expect(el('#pp-titulo')).to_have_text('Propósito')
    el('#pp-buscar').fill('educacion')
    expect(el('[data-pp-area]:visible')).to_have_count(1)
    tocar('[data-pp-area="2"]')
    expect(hoja).to_contain_text('Preparar una guía')
    antes = xp()
    tocar('[data-pp-meta]')
    tocar('#mt-f-edit')
    el('#pp-destino').select_option('')
    tocar('#mt-ed-ok')
    tocar('#mt-f-x')
    expect(el('#mt-proposito')).to_contain_text('0 XP')
    tocar('#mt-proposito')
    tocar('[data-pp-area="15"]')
    tocar('#pp-vincular')
    el('#pp-plazo').select_option('largo')
    tocar('#pp-unir')
    expect(hoja.locator('.pp-banner')).to_contain_text('35 XP')
    assert xp() == antes
    assert p.evaluate("""() => {
        const [m] = state.enfoque.metas;
        return m.proposito.area===15 && m.proposito.horizonte==='largo' &&
            m.avances.length===1 && m.etapas[0].hecho && state.enfoque.metas.length===1;
    }""")
    p.evaluate("document.documentElement.style.fontSize='21px'")
    cabe()
    tocar('#pp-salir')
    tocar('#buscar-opciones')
    el('#buscar-opciones-campo').fill('educacion y formacion')
    el('#buscar-opciones-campo').press('Enter')
    expect(el('#pp-titulo')).to_have_text('Educación y formación continua')
    tocar('#pp-salir')
    p.locator('.tabs [data-view=apartados]').evaluate('b=>b.click()')
    el('#ap-buscar').fill('proposito')
    tocar('#ap-lista [data-td=proposito]')
    expect(el('#pp-titulo')).to_have_text('Propósito')
    tocar('#pp-salir')
    p.locator('.tabs [data-view=identidad]').evaluate('b=>b.click()')
    tocar('[data-pp-identidad]')
    expect(hoja).to_contain_text('Ayudar a mi comunidad')
    assert not errores, errores
    print(ancho, 'propósito, metas SMART, rangos y reasignación verificados', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which('chromium'))
        for ancho in [320, 390, 1280]:
            comprobar(browser, ancho)
        browser.close()
