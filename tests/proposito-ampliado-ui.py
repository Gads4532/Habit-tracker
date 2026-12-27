"""Propósito con 17 áreas y visión semestral. Perfil de prueba sin red."""
from pathlib import Path
from shutil import which

from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
APP = 'https://app.test/?v=metas'
AREAS = {16: 'Experiencias y disfrute', 17: 'Servicio y trascendencia'}
VISIONES = {
    'corto': 'Preparar una excursión de prueba',
    'medio': 'Conocer cuatro rutas nuevas',
    'largo': 'Completar una colección de rutas',
    'm6': 'Visitar dos reservas <locales>',
}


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
    vista = el('#view-proposito')
    hoja = el('#sheet-body')

    def tocar(selector):
        boton = el(selector)
        boton.tap() if movil else boton.click()

    def desplegar(selector):
        if not el(selector).evaluate('s => s.open'):
            tocar(selector + ' > summary')

    def cabe():
        panel = hoja if hoja.is_visible() else vista.locator('.enf')
        assert panel.evaluate('b=>b.scrollWidth <= b.clientWidth+1'), ancho
        assert p.evaluate('document.documentElement.scrollWidth <= innerWidth+1'), ancho

    def entrar(n):
        tocar(f'[data-pp-area="{n}"]')
        expect(vista.locator('#pp-titulo')).to_have_text(AREAS[n])
        for k in ('corto', 'medio', 'largo'):
            expect(vista.locator(f'[data-pp-nueva="{k}"]')).to_be_visible()

    tocar('#mt-proposito')
    expect(vista.locator('[data-pp-area]')).to_have_count(17)
    for n, nombre in AREAS.items():
        expect(vista.locator(f'[data-pp-area="{n}"]')).to_contain_text(nombre)
    el('#pp-buscar').fill('16')
    expect(vista.locator('[data-pp-area]:visible')).to_have_count(1)
    entrar(16)
    tocar('#pp-editar')
    el('#pp-frase').fill('Descubrir espacios naturales')
    desplegar('#pp-mas-visiones')
    for k, texto in VISIONES.items():
        el('#pp-' + k).fill(texto)
    cabe()
    tocar('#pp-guardar')
    desplegar('#pp-otros-plazos')
    for texto in VISIONES.values():
        expect(vista).to_contain_text(texto)
    expect(vista.locator('locales')).to_have_count(0)
    tocar('#pp-atras')
    entrar(17)
    desplegar('#pp-otros-plazos')
    tocar('[data-pp-nueva=m6]')
    tocar('#pp-ejemplo')
    assert el('#mt-n-t').input_value().strip()
    titulo = 'Organizar encuentros de intercambio de libros'
    el('#mt-n-t').fill(titulo)
    tocar('#mt-n-sig')
    assert float(el('#mt-n-meta').input_value().replace(',', '.')) > 0
    assert el('#mt-n-uni').input_value().strip()
    el('#mt-n-met').fill('Encuentros organizados')
    el('#mt-n-meta').fill('6')
    el('#mt-n-uni').fill('encuentros')
    tocar('#mt-n-sig')
    expect(el('#mt-n-f')).to_have_value('2026-08-02')
    cabe()
    tocar('#mt-n-sig')
    tocar('#mt-n-sig')
    el('#mt-n-por').fill('Facilitar el acceso a la lectura')
    tocar('#mt-n-sig')
    expect(el('#mt-f-proposito')).to_contain_text(AREAS[17])
    expect(el('#mt-f-proposito')).to_contain_text('6 meses')
    tocar('#mt-f-proposito')
    desplegar('#pp-otros-plazos')
    expect(vista.locator('[data-pp-meta]')).to_contain_text(titulo)
    cabe()

    p.reload(timeout=30000)
    metas = p.evaluate('state.enfoque.metas')
    assert len(metas) == 1
    m = metas[0]
    assert m['proposito'] == {'area': 17, 'horizonte': 'm6'}
    assert (m['t'], m['fecha'], m['meta'], m['unidad']) == (titulo, '2026-08-02', 6, 'encuentros')
    assert m['metrica'] == 'Encuentros organizados'
    assert m['porque'] == 'Facilitar el acceso a la lectura'
    tocar('#mt-proposito')
    entrar(16)
    expect(vista.locator('[data-pp-meta]')).to_have_count(0)
    tocar('#pp-editar')
    desplegar('#pp-mas-visiones')
    for k, texto in VISIONES.items():
        expect(el('#pp-' + k)).to_have_value(texto)
    tocar('#pp-cancelar')
    tocar('#pp-atras')
    entrar(17)
    desplegar('#pp-otros-plazos')
    expect(vista.locator('[data-pp-meta]')).to_have_count(1)
    tocar('[data-pp-meta]')
    tocar('#mt-f-edit')
    expect(el('#pp-destino')).to_have_value('17')
    expect(el('#pp-plazo')).to_have_value('m6')
    for k in VISIONES:
        expect(el(f'#pp-plazo option[value="{k}"]')).to_have_count(1)
    cabe()
    assert not errores, errores
    print(ancho, '17 áreas, visiones clásicas y semestral, ejemplo SMART editable y recarga', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw, pw.chromium.launch(executable_path=which('chromium')) as browser:
        for ancho in [320, 390, 1280]:
            comprobar(browser, ancho)
