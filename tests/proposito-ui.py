"""Propósito como apartado, acciones de hoy, metas SMART y correcciones de XP."""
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
    vista = el('#view-proposito')

    def cabe():
        panel = hoja if hoja.is_visible() else vista.locator('.enf')
        assert panel.evaluate('b=>b.scrollWidth <= b.clientWidth+1'), ancho
        assert p.evaluate('document.documentElement.scrollWidth <= innerWidth+1'), ancho

    def tocar(selector):
        boton = el(selector)
        boton.tap() if movil else boton.click()

    def xp():
        return p.evaluate('state.enfoque.xp.total')

    antes = xp()
    tocar('#mt-proposito')
    expect(vista).to_be_visible()
    expect(hoja).to_be_hidden()
    expect(vista.locator('#pp-titulo')).to_have_text('Mi propósito')
    expect(el('[data-pp-area]')).to_have_count(17)
    expect(vista).to_contain_text('0 XP')
    tocar('#view-proposito .pp details:has(.pp-ranks) > summary')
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
    tocar('#pp-vision > details:first-of-type > summary')
    expect(vista).to_contain_text('Mi visión a corto plazo')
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
        expect(vista.locator('.pp-banner')).to_contain_text('Oro')
        tocar('[data-pp-meta]')
        p.once('dialog', lambda d: d.accept())
        el('[data-mt-avx]').last.click()
        expect(el('#mt-f-proposito')).to_contain_text('· 5 XP')
        el('[data-mt-et-ok]').first.click()
        expect(el('#mt-f-proposito')).to_contain_text('35 XP')
        tocar('#mt-f-proposito')
        expect(vista.locator('.pp-banner')).to_contain_text('Plata')
    cabe()
    p.reload(timeout=30000)
    expect(el('#mt-proposito')).to_contain_text('35 XP')
    expect(el('#mt-proposito')).to_contain_text('Ayudar a mi comunidad')
    tocar('#buscar-opciones')
    el('#buscar-opciones-campo').fill('proposito')
    el('#buscar-opciones-campo').press('Enter')
    expect(vista.locator('#pp-titulo')).to_have_text('Mi propósito')
    el('#pp-buscar').fill('educacion')
    expect(el('[data-pp-area]:visible')).to_have_count(1)
    tocar('[data-pp-area="2"]')
    expect(vista).to_contain_text('Preparar una guía')
    antes = xp()
    tocar('[data-pp-meta]')
    tocar('#mt-f-edit')
    el('#pp-destino').select_option('')
    tocar('#mt-ed-ok')
    tocar('#mt-f-x')
    tocar('#pp-atras')
    tocar('#pp-metas')
    expect(el('#view-metas')).to_be_visible()
    expect(el('#mt-proposito')).to_contain_text('0 XP')
    tocar('#mt-proposito')
    tocar('[data-pp-area="15"]')
    tocar('#pp-vincular')
    el('#pp-plazo').select_option('largo')
    tocar('#pp-unir')
    expect(vista.locator('.pp-banner')).to_contain_text('35 XP')
    assert xp() == antes
    assert p.evaluate("""() => {
        const [m] = state.enfoque.metas;
        return m.proposito.area===15 && m.proposito.horizonte==='largo' &&
            m.avances.length===1 && m.etapas[0].hecho && state.enfoque.metas.length===1;
    }""")
    p.evaluate("document.documentElement.style.fontSize='21px'")
    cabe()
    tocar('#buscar-opciones')
    el('#buscar-opciones-campo').fill('educacion y formacion')
    el('#buscar-opciones-campo').press('Enter')
    expect(vista.locator('#pp-titulo')).to_have_text('Educación y formación continua')
    p.locator('.tabs [data-view=apartados]').evaluate('b=>b.click()')
    el('#ap-buscar').fill('proposito')
    tocar('#ap-lista [data-ir=proposito]')
    expect(vista.locator('#pp-titulo')).to_have_text('Mi propósito')
    p.locator('.tabs [data-view=identidad]').evaluate('b=>b.click()')
    tocar('[data-pp-identidad]')
    expect(vista).to_contain_text('Ayudar a mi comunidad')

    # Una meta futura figura primero en la colección para comprobar que la
    # propuesta diaria respeta la fecha de inicio. El progreso usa la etapa real.
    p.evaluate("""() => {
        const crear = (id, inicio, paso) => ({
            id, t:'Presentar un análisis '+id, modo:'etapas', inicio, fecha:'2026-03-10',
            proposito:{area:4, horizonte:'corto'},
            etapas:[{id:id+'-1', t:paso, fecha:inicio},
                    {id:id+'-2', t:'Corregir la presentación', fecha:'2026-03-10'}]
        });
        state.enfoque.metas = mtNorm([
            crear('futura', '2026-03-01', 'Preparar el próximo trimestre'),
            crear('actual', today(), 'Grabar un ensayo de tres minutos')
        ]);
        save();
    }""")
    p.reload(timeout=30000)
    tocar('#mt-proposito')
    accion = vista.locator('#pp-accion')
    expect(accion).to_contain_text('Grabar un ensayo de tres minutos')
    expect(accion).not_to_contain_text('Preparar el próximo trimestre')
    cabe()
    estado = 'state.enfoque.metas.map(m=>m.etapas.map(e=>e.hecho))'
    antes = xp()
    tocar('#pp-hecho')
    assert p.evaluate(estado) == [[False, False], [True, False]]
    expect(vista.locator('.pp-banner')).to_contain_text('30 XP')
    tocar('#toast button')
    assert p.evaluate(estado) == [[False, False], [False, False]]
    assert xp() == antes
    expect(accion).to_contain_text('Grabar un ensayo de tres minutos')
    tocar('#pp-hecho')
    p.reload(timeout=30000)
    assert p.evaluate(estado) == [[False, False], [True, False]]
    tocar('#mt-proposito')
    expect(accion).to_contain_text('Corregir la presentación')
    expect(vista.locator('.pp-banner')).to_contain_text('30 XP')

    # Durante las vacaciones el gesto es opcional, sin activar las metas.
    p.evaluate("""() => {
        state.enfoque.vacaciones = {act:{desde:today(), hasta:'2026-02-05', t:Date.now()}};
        save();
    }""")
    p.reload(timeout=30000)
    el('.tabs [data-view=proposito]').evaluate('b=>b.click()')
    expect(vista).to_be_visible()
    expect(accion).to_contain_text('Elegir un tema')
    expect(vista.locator('#pp-hecho, #pp-metas')).to_have_count(0)
    assert p.evaluate(estado) == [[False, False], [True, False]]
    assert not errores, errores
    print(ancho, 'propósito, metas SMART, acción, rangos, deshacer y vacaciones verificados', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which('chromium'))
        for ancho in [320, 390, 1280]:
            comprobar(browser, ancho)
        browser.close()
