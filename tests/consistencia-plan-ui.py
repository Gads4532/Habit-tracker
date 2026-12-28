"""Prioridades incluye la consistencia diaria y conserva las áreas y sus metas SMART."""
from pathlib import Path
from runpy import run_path
from shutil import which

from playwright.sync_api import expect, sync_playwright


plan = run_path(str(Path(__file__).with_name('panal-plan-ui.py')))
CAFE = '[data-pr-cons-id="cafe"]'


def probar(browser, ancho):
    page = browser.new_page(viewport={'width': ancho, 'height': 850}, is_mobile=ancho < 600,
                            has_touch=ancho < 600, timezone_id='America/Caracas', service_workers='block')
    errores = []
    page.on('pageerror', lambda e: errores.append(e.stack))
    page.route('**/*', lambda r: r.fulfill(body=plan['HTML'], content_type='text/html')
               if r.request.url == plan['APP'] else r.fulfill(json={}))
    page.set_default_timeout(10000)
    js, q = page.evaluate, page.locator
    plan['preparar'](page)
    panel = q('#pr-progreso')
    hoja = q('#sheet-body')
    centro = panel.locator('.pr-global strong')
    promedio = centro.inner_text()
    cafe = panel.locator('.pr-cons-plan ' + CAFE)
    assert js("""() => {
      const datos=state.enfoque;
      datos.consistencias=consNorm([{id:'cafe',t:'Café diario',tipo:'max',n:1,unidad:'cafés',
        cat:'salud',dias:[0,1,2,3,4,5,6],comb:{tipo:'antes',hora:'12:00',inclusiva:true},creado:'2026-12-01'}]);
      datos.consLog={'2026-12-26':{cafe:{v:1,h:true,ok:true,okc:true,en:Date.now()-86400000}}};
      if(!PT.put('prioridad:grupo:cons:cafe',{pp:5}))return false;
      save();return true;
    }""")
    previo = js("state.enfoque.consLog['2026-12-26'].cafe")
    page.reload()

    def sin_desborde(zona):
        expect(zona).to_be_visible()
        assert zona.evaluate('e=>e.scrollWidth<=e.clientWidth+1'), ancho
        assert js('document.documentElement.scrollWidth<=innerWidth+1'), ancho

    def portada():
        expect(panel.locator('.pr-tit h2')).to_contain_text('46')
        expect(panel.locator('button.pr-isla[data-pr-grupo]')).to_have_count(15)
        expect(panel.locator('[data-pr-fila-area]')).to_have_count(15)
        expect(centro).to_have_text(promedio)
        expect(panel.locator(CAFE)).to_have_count(1)
        sin_desborde(panel)

    def cumplimiento(cantidad, ok):
        assert js("""() => {
          const r=state.enfoque.consLog[today()].cafe;
          return [r.v,r.okc];
        }""") == [cantidad, ok]
        assert js("""prDatosMetas().filter(m=>m.id==='cons:cafe').map(m=>m.pct)""") == [29 if ok else 14]
        expect(cafe).to_contain_text('29%' if ok else '14%')
        expect(centro).to_have_text(promedio)
        assert js("state.enfoque.consLog['2026-12-26'].cafe") == previo

    portada()
    panel.locator('.pr-todas').click()
    filas = hoja.locator('#pr-mis-metas .pr-meta-item')
    expect(filas).to_have_count(46)
    expect(filas.filter(has_text='Café diario')).to_have_count(1)
    hoja.locator('[data-pr-otros]').click()
    expect(filas).to_have_count(2)
    expect(filas.filter(has_text='Café diario')).to_have_count(0)
    page.keyboard.press('Escape')

    panel.locator('[data-pr-individuales]').click()
    expect(cafe).to_have_count(1)
    expect(panel.locator(CAFE)).to_have_count(1)
    expect(panel.locator('.pr-widget')).to_have_count(45)
    expect(panel.locator('[data-clave^="smart:"]')).to_have_count(45)
    panel.locator('[data-pr-agrupadas]').click()
    panel.locator('[data-pr-grupo="4"]').click()
    expect(hoja.locator('[data-pa-meta] option')).to_have_count(3)
    expect(hoja.locator(CAFE)).to_have_count(1)
    sin_desborde(hoja)
    hoja.locator(CAFE).click()
    expect(hoja).to_contain_text('Hasta las 12:00 PM')
    sin_desborde(hoja)
    # Si no ha tomado café, no hay una hora que confirmar.
    q('#cd-cero').click()
    cumplimiento(0, True)
    cafe.click()
    q('#cd-mas').click()
    q('[data-cd-h=si]').click()
    q('#cd-ok').click()
    cumplimiento(1, True)
    page.reload()
    portada()
    cumplimiento(1, True)

    # La cantidad y el horario deben cumplirse a la vez.
    cafe.click()
    q('[data-cd-h=no]').click()
    q('#cd-ok').click()
    cumplimiento(1, False)
    cafe.click()
    q('[data-cd-h=si]').click()
    q('#cd-mas').click()
    q('#cd-ok').click()
    cumplimiento(2, False)
    page.reload()
    portada()
    cumplimiento(2, False)
    assert js("state.enfoque.consistencias[0].comb") == {
        'tipo': 'antes', 'hora': '12:00', 'inclusiva': True}

    assert js("state.enfoque.consistencias.length") == 1
    assert js("state.enfoque.metas.length") == 47
    assert not errores, errores
    print(ancho, '15 áreas, una consistencia y registro de café con límite diario y horario')
    page.close()


if __name__ == '__main__':
    with sync_playwright() as pw, pw.chromium.launch(executable_path=which('chromium')) as browser:
        for ancho in [320, 390, 1280]:
            probar(browser, ancho)
