"""Lupa de la cabecera, accesos, controles plegados, Atrás y modo vacaciones."""
from pathlib import Path
from shutil import which

from playwright.sync_api import expect, sync_playwright


RAIZ = Path(__file__).resolve().parents[1]
HTML = (RAIZ / 'index.html').read_bytes()
APP = 'https://gads4532.github.io/Habit-tracker/?v=prioridades'


def comprobar(browser, ancho):
    movil = ancho == 320
    extras = {'user_agent': 'Android OrgPersonalAndroid/1.0', 'is_mobile': True, 'has_touch': True} if movil else {}
    p = browser.new_page(viewport={'width': ancho, 'height': 820}, service_workers='block',
                         timezone_id='America/Caracas', **extras)
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.add_init_script("localStorage.setItem('habit-solo-local','1')")
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url == APP else r.fulfill(json={}))
    p.clock.set_fixed_time('2026-12-11T13:00:00Z')
    p.goto(APP)
    p.set_default_timeout(6000)
    lupa = p.locator('#buscar-opciones')
    dialogo = p.locator('#buscar-opciones-dialog')
    campo = p.locator('#buscar-opciones-campo')
    filas = p.locator('#buscar-opciones-lista button')

    def buscar(texto):
        lupa.click()
        expect(campo).to_be_focused()
        campo.fill(texto)

    buscar('configuracion')
    expect(filas.first.locator('span')).to_have_text('Ajustes')
    campo.press('ArrowDown')
    expect(filas.first).to_be_focused()
    p.keyboard.press('ArrowUp')
    expect(campo).to_be_focused()
    campo.fill('coincidencia inexistente')
    expect(filas).to_have_count(0)
    expect(p.locator('#buscar-opciones-estado')).to_contain_text('Sin resultados')
    if movil:
        assert p.evaluate('window.opAtras()')
    else:
        campo.press('Escape')
    expect(dialogo).to_be_hidden()
    p.keyboard.press('Control+k')
    expect(campo).to_have_value('')
    campo.fill('agenda')
    campo.press('Enter')
    expect(p.locator('#view-agenda')).to_be_visible()

    # Buscar una acción de Más solo debe mostrarla. Comprobar la preferencia y la acción.
    horas = p.locator('#ag-horas')
    expect(horas).to_be_hidden()
    antes = horas.get_attribute('aria-pressed')
    buscar('ocultar HORAS')
    p.locator('#buscar-opciones-ambito button').last.click()
    filas.first.click()
    expect(horas).to_be_focused()
    expect(horas).to_be_in_viewport()
    expect(horas).to_have_attribute('aria-pressed', antes)
    assert p.evaluate("localStorage.getItem(claveCuenta('ag-detalles-hoy'))") is None
    buscar('sueno')
    campo.press('Enter')
    expect(p.locator('#view-sueno')).to_be_visible()
    buscar('calculadora ciclos')
    filas.first.click()
    expect(dialogo).to_be_hidden()
    expect(p.locator('#su-calc-h')).to_be_focused()

    # Todas las cabeceras internas, incluidas las vistas con Shadow DOM.
    if movil:
        vistas = p.locator('.tabs .tab').evaluate_all("bs => bs.map(b => b.dataset.view)")
        for vista in vistas:
            if vista == 'finanzas':
                continue
            p.locator(f'.tabs [data-view="{vista}"]').evaluate('b => b.click()')
            expect(lupa).to_be_visible()
            assert lupa.evaluate("""b => {
                const r = b.getBoundingClientRect();
                return r.left >= 0 && r.width >= 44 && r.right <= innerWidth &&
                    [...document.querySelectorAll('header.top .g-ajustes, #ir-inicio, .g-streak')].every(x => {
                        const t = x.getBoundingClientRect();
                        return x === b || !t.width || t.right <= r.left || t.left >= r.right;
                    });
            }"""), vista
    else:
        p.evaluate("document.querySelector('.tabs [data-view=finanzas]').click()")
        expect(p.locator('#finanzas-dialog')).to_be_visible()
        p.locator('#finanzas-buscar').click()
        campo.fill('estudio')
        campo.press('Enter')
        expect(p.locator('#finanzas-dialog')).to_be_hidden()
        expect(p.locator('#view-estudio')).to_be_visible()

    p.evaluate("""() => {
        state.enfoque.vacaciones = {act:{desde:'2026-12-10',hasta:'2026-12-15',t:Date.now()}};
        save();
    }""")
    p.reload()
    expect(p.locator('#vac-pausa')).to_be_visible()
    buscar('nueva tarea')
    expect(filas).to_have_count(0)
    campo.fill('areas de vida')
    expect(filas.first.locator('span')).to_have_text('Propósito')
    campo.press('Enter')
    expect(p.locator('#view-proposito')).to_be_visible()
    expect(p.locator('#title')).to_have_text('Propósito')
    expect(p.locator('#sheet')).to_be_hidden()
    expect(p.locator('#vac-barra')).to_be_visible()
    buscar('diario')
    filas.filter(has_text='Journal').first.click()
    expect(p.locator('#view-journal')).to_be_visible()
    expect(p.locator('#vac-barra')).to_be_visible()
    buscar('cambiar fin vacaciones')
    filas.first.click()
    expect(p.locator('#s-vac-cambiar')).to_be_focused()
    assert p.evaluate("!!state.enfoque.vacaciones.act")
    assert not errores, errores
    print(ancho, 'lupa global, navegación, búsqueda local y vacaciones verificadas', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        navegador = pw.chromium.launch(executable_path=which('chromium'))
        try:
            for ancho in (320, 1280):
                comprobar(navegador, ancho)
        finally:
            navegador.close()
