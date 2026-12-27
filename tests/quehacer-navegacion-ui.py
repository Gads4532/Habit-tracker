"""Accesos a Qué hacer, prioridad personal y regreso, incluso de vacaciones."""
from pathlib import Path
from shutil import which

from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_text()
APP = 'https://app.test/'


def comprobar(browser, ancho):
    movil = ancho < 600
    p = browser.new_page(viewport={'width': ancho, 'height': 820}, service_workers='block',
                         timezone_id='America/Caracas', color_scheme='dark' if ancho == 390 else 'light',
                         is_mobile=movil, has_touch=movil,
                         user_agent='Android OrgPersonalAndroid/1.0' if ancho == 320 else None)
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.add_init_script("localStorage.setItem('habit-solo-local','1')")
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url.startswith(APP) and r.request.is_navigation_request()
            else r.fulfill(json={}))
    p.set_default_timeout(10000)
    p.clock.set_fixed_time('2026-12-24T15:00:00Z')
    p.goto(APP + '?v=quehacer', timeout=30000)
    el = p.locator
    volver = el('#ir-inicio')
    titulo = 'Qué hacer si no sé qué hacer'

    def ver_quehacer():
        expect(el('#title')).to_have_text(titulo)
        expect(el('#view-quehacer')).to_have_js_property('hidden', False)
        assert el('#title').evaluate("t => t.scrollWidth <= t.clientWidth + 1")
        assert p.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")

    def atras():
        if ancho == 320:
            assert p.evaluate('window.opAtras()')
        else:
            volver.click()

    # El enlace funciona aunque todavía se abra Prioridades por defecto.
    ver_quehacer()
    atras()
    expect(el('#view-prioridades')).to_be_visible()
    expect(el('#pr-quehacer')).to_have_count(0)
    p.evaluate("""() => {
        localStorage.setItem('habit-inicio', 'quehacer');
        localStorage.setItem('accesos-prioritarios', JSON.stringify(['tareas','agenda']));
        renderAll();
    }""")
    filas = el('#view-prioridades .acceso-grid [data-abrir]')
    assert filas.evaluate_all('bs => bs.map(b=>b.dataset.abrir)') == ['tareas', 'agenda']
    expect(el('#pr-quehacer [data-abrir=quehacer]')).to_be_in_viewport(ratio=1)
    el('#pr-quehacer [data-abrir=quehacer]').click()
    ver_quehacer()
    expect(volver).to_have_text('‹ Prioridades')
    p.evaluate("document.querySelector('.tabs [data-view=tareas]').click()")
    expect(volver).to_have_text('‹ Qué hacer')
    atras()
    ver_quehacer()
    atras()
    expect(el('#view-prioridades')).to_be_visible()
    el('[data-tdn=apartados]').click()
    el('#ap-buscar').fill('incentivos')
    el('#ap-lista [data-ir=quehacer]').click()
    ver_quehacer()
    atras()
    expect(el('#view-apartados')).to_be_visible()
    el('[data-tdn=rapido]').click()
    el('#rp-mas > summary').click()
    el('#rp-mas [data-ir=quehacer]').click()
    ver_quehacer()
    atras()
    expect(el('#view-rapido')).to_be_visible()
    el('[data-tdn=inicio]').click()
    el('#ini-directorio > summary').click()
    el('#ini-directorio [data-ir=quehacer]').click()
    ver_quehacer()
    atras()
    expect(el('#view-inicio')).to_be_visible()
    el('#buscar-opciones').click()
    el('#buscar-opciones-campo').fill(titulo)
    el('#buscar-opciones-campo').press('Enter')
    ver_quehacer()

    # Fijar a mano el mismo acceso no lo duplica ni modifica su orden.
    p.evaluate("""() => {
        localStorage.setItem('accesos-prioritarios', JSON.stringify(['tareas','quehacer','agenda']));
        document.querySelector('.tabs [data-view=prioridades]').click();
    }""")
    expect(el('#pr-quehacer')).to_have_count(0)
    assert filas.evaluate_all('bs => bs.map(b=>b.dataset.abrir)') == ['tareas', 'quehacer', 'agenda']

    p.evaluate("""() => {
      state.enfoque.vacaciones={act:{desde:today(),hasta:'2026-12-25',t:Date.now()},hist:[],u:Date.now()};
      save();renderAll();
    }""")
    p.goto(APP, timeout=30000)
    ver_quehacer()
    expect(el('#vac-pausa')).to_be_hidden()
    expect(el('#vac-barra')).to_be_visible()
    volver.click()
    expect(el('#view-apartados')).to_be_visible()
    if ancho == 320:
        assert p.evaluate('window.opAtras()')
        ver_quehacer()
        assert not p.evaluate('window.opAtras()')
        p.evaluate("document.querySelector('.tabs [data-view=identidad]').click()")
        expect(el('#vac-pausa')).to_be_hidden()
        atras()
        ver_quehacer()
        volver.click()
    el('[data-tdn=rapido]').click()
    el('#view-rapido [data-ir=quehacer]').click()
    ver_quehacer()
    expect(el('#vac-pausa')).to_be_hidden()
    assert not errores, errores
    print(ancho, 'accesos a Qué hacer, prioridad y vacaciones verificados', flush=True)
    p.close()

if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which('chromium'))
        try:
            for ancho in [320, 390, 1280]:
                comprobar(browser, ancho)
        finally:
            browser.close()
