"""La semana queda a mano y las franjas vacías aparecen al arrastrar o abrir Detalles."""
from pathlib import Path
from shutil import which

from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
APP = 'https://app.test/?v=agenda'
HOY = '2026-12-30'


def probar(browser, ancho):
    movil = ancho < 600
    p = browser.new_page(viewport={'width': ancho, 'height': 820}, locale='es-VE',
                         timezone_id='America/Caracas', service_workers='block',
                         is_mobile=movil, has_touch=movil)
    errores = []
    p.on('pageerror', lambda error: errores.append(str(error)))
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url == APP else r.fulfill(json={}))
    p.add_init_script("localStorage.setItem('habit-solo-local','1')")
    p.clock.set_fixed_time('2026-12-30T14:00:00Z')
    p.goto(APP)
    p.evaluate("""() => {
      Object.assign(state.enfoque.agendaHoy, {
        organizado:Date.now(), ocultos:['sueno:bajar'], items:[
          {id:'m', t:'Leer', tipo:'libre', h:'08:00', min:20, hecho:true},
          {id:'n', t:'Escribir', tipo:'libre', h:'21:00', min:10}
        ]
      });
      save(); renderAll();
    }""")
    semana = p.get_by_role('navigation', name='Días de la semana', exact=True)
    dias = semana.locator('button')

    def tocar(control):
        control.tap() if movil else control.click()

    def ver(fecha):
        expect(dias).to_have_count(7)
        expect(semana).to_be_in_viewport(ratio=1)
        expect(semana.locator('[aria-pressed=true]')).to_have_attribute('data-agd-fecha', fecha)
        assert semana.evaluate('n => n.scrollWidth <= n.clientWidth+1')
        assert dias.evaluate_all('ns => ns.every(n => n.getBoundingClientRect().height >= 44)')
        if fecha != HOY:
            nav = p.locator('.agd-nav')
            expect(nav).to_be_visible()
            assert nav.evaluate("""n => {
                const marco = n.getBoundingClientRect();
                const dia = n.querySelector('.agd-dia').getBoundingClientRect();
                const botones = [...n.querySelectorAll('button')].map(b => b.getBoundingClientRect());
                return Math.abs(dia.left + dia.right - marco.left - marco.right) <= 2
                    && n.scrollWidth <= n.clientWidth + 1
                    && botones.every(b => b.width >= 44 && b.height >= 44 &&
                        (b.right <= dia.left || b.left >= dia.right || b.top >= dia.bottom));
            }"""), (ancho, fecha)
        for nombre in ['Mañana', 'Tarde', 'Noche']:
            grupo = p.locator(f'#view-agenda .ag-franja[aria-label="{nombre}"]')
            expect(grupo).to_have_count(1)
            if fecha == HOY and not grupo.locator('.ag-it').count():
                expect(grupo).to_be_hidden()
            else:
                expect(grupo.locator('h3')).to_be_visible()
        assert p.evaluate('document.documentElement.scrollWidth <= innerWidth+1')

    def ir(fecha):
        b = semana.locator(f'[data-agd-fecha="{fecha}"]')
        b.tap() if movil else b.click()
        ver(fecha)
        expect(p.locator('#sheet')).to_be_hidden()
        assert p.evaluate('window.agDiaVer() || today()') == fecha

    expect(p.locator('#ag-detalles')).to_have_attribute('aria-expanded','false')
    ver(HOY)
    expect(semana.locator('[aria-current=date]')).to_have_attribute('data-agd-fecha',HOY)
    expect(dias.locator('strong')).to_have_text(['28','29','30','31','1','2','3'])
    expect(p.locator('.ag-terminadas summary')).to_have_text('Completadas (1)')
    expect(p.locator('[data-id=n]')).to_be_visible()
    tarde = p.locator('#ag-tablero-hoy .ag-franja[aria-label="Tarde"]')
    expect(tarde).to_be_hidden()
    asa = p.locator('[data-id=n] [data-asa-visual]')
    asa.scroll_into_view_if_needed()
    if movil:
        sesion = p.context.new_cdp_session(p)
        caja = asa.bounding_box()
        sesion.send('Input.dispatchTouchEvent', {'type':'touchStart','touchPoints':[
            {'x':caja['x'] + caja['width']/2, 'y':caja['y'] + caja['height']/2}]})
    else:
        asa.hover()
        p.mouse.down()
    expect(tarde.locator('.ag-destino')).to_be_visible()
    if movil:
        sesion.send('Input.dispatchTouchEvent', {'type':'touchCancel','touchPoints':[]})
    else:
        p.mouse.up()
    expect(tarde).to_be_hidden()
    tocar(p.locator('#ag-detalles'))
    expect(tarde.locator('h3')).to_be_visible()
    expect(p.locator('.ag-terminadas')).to_have_count(0)
    expect(p.locator('[data-id=m]')).to_be_visible()
    tocar(p.locator('#ag-detalles'))
    expect(tarde).to_be_hidden()
    expect(p.locator('[data-id=m]')).to_be_hidden()
    ir('2026-12-28')
    if ancho == 320:
        p.evaluate("document.documentElement.style.fontSize = '200%'")
        ver('2026-12-28')
        assert dias.evaluate_all('ns => ns.every(n => n.scrollWidth <= n.clientWidth+1)')
        p.evaluate("document.documentElement.style.fontSize = ''")
    ir('2027-01-03')
    expect(p.locator('[data-ag-confirmar]')).to_be_visible()
    p.locator('.agd-nav [data-agd="1"]').click()
    ver('2027-01-04')
    expect(dias.locator('strong')).to_have_text(['4','5','6','7','8','9','10'])
    expect(semana.locator('[aria-current=date]')).to_have_count(0)
    p.locator('.agd-nav [data-agd="-1"]').click()
    ver('2027-01-03')
    p.locator('.agd-nav [data-agd="0"]').click()
    ver(HOY)
    ir('2026-12-31')
    ir(HOY)
    expect(p.locator('[data-id=n]')).to_be_visible()
    assert not p.evaluate('window.planDuraciones("2026-12-31")')
    p.evaluate("""() => {state.enfoque.agendaHoy.items=[]; save(); renderAll()}""")
    ver(HOY)
    expect(p.locator('.ag-libre')).to_be_visible()
    assert not errores, errores
    print(ancho, 'semana, fecha local, cambio de año, tramos vacíos y navegación sin confirmar', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw, pw.chromium.launch(executable_path=which('chromium')) as browser:
        for ancho in [320,390,1280]:
            probar(browser, ancho)
