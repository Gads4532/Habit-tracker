"""Journaling guiado con fechas y datos locales ficticios. Se simula toda la red."""
from datetime import date, timedelta
from pathlib import Path
from shutil import which

from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
APP = 'https://app.test/?v=journal'
LUNES = date(2026, 12, 28)
SEMANA = [(LUNES + timedelta(days=i)).isoformat() for i in range(7)]
LIBRE = 'Una entrada independiente del ejercicio.'
RESPUESTA = 'Hoy escribí <b>sin prisa</b>.\n</textarea><i id="texto-de-prueba">Texto</i>'


def probar(browser, ancho):
    movil = ancho < 600
    p = browser.new_page(viewport={'width': ancho, 'height': 800}, has_touch=movil,
                         is_mobile=movil, service_workers='block', reduced_motion='reduce',
                         timezone_id='America/Caracas', color_scheme='dark' if ancho == 390 else 'light')
    p.set_default_timeout(8000)
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url == APP else r.fulfill(json={}))
    p.add_init_script("localStorage.setItem('habit-solo-local','1')")
    panel = p.locator('#view-journal')
    respuesta = panel.locator('#jg-respuesta')
    temas = panel.locator('[data-jg-tema]')
    dias = panel.locator('[data-jg-dia]')

    def ir(dia):
        p.clock.set_fixed_time(dia + 'T11:00:00-04:00')
        p.goto(APP)
        expect(panel.locator('#jg-hoy')).to_be_visible()
        assert p.evaluate('today()') == dia

    def pulsar(selector):
        el = panel.locator(selector) if isinstance(selector, str) else selector
        el.tap() if movil else el.click()

    def guiadas():
        return p.evaluate('state.enfoque.diario.filter(x => x.guia)')

    def comprobar_vista():
        assert panel.evaluate('e => e.scrollWidth <= e.clientWidth + 1')
        expect(panel.locator('#texto-de-prueba')).to_have_count(0)

    def semana(areas, entradas):
        expect(panel.locator('#jg-semana')).to_contain_text(f'{areas}/7')
        pulsar('#jg-semana')
        expect(dias).to_have_count(7)
        assert dias.evaluate_all('els => els.map(e=>e.dataset.jgDia)') == SEMANA
        expect(panel.locator('[data-jg-ver]')).to_have_count(entradas)
        expect(dias.locator('[aria-label="Área explorada"]')).to_have_count(areas)
        comprobar_vista()
        pulsar('#jg-volver')

    ir(SEMANA[0])
    expect(panel.locator('#jg-hoy')).to_be_in_viewport()
    comprobar_vista()
    semana(0, 0)
    # El diario libre sigue en su sitio y no cuenta como respuesta guiada.
    pulsar('#jr-new')
    panel.locator('#jr-txt').fill(LIBRE)
    pulsar('#jr-ok')
    expect(panel.locator('#jr-new')).to_be_visible()
    libre = p.evaluate('state.enfoque.diario[0]')
    assert libre['txt'] == LIBRE and not guiadas()

    pulsar('#jg-hoy')
    expect(respuesta).to_have_value('')
    respuesta.fill(RESPUESTA)
    p.evaluate('renderAll()')
    expect(respuesta).to_have_value(RESPUESTA)
    pulsar('#jg-sig')
    expect(respuesta).to_have_value('')
    respuesta.fill('Me ayudó tomar una pausa.')
    pulsar('#jg-ant')
    expect(respuesta).to_have_value(RESPUESTA)
    comprobar_vista()
    pulsar('#jg-volver')
    expect(panel.locator('#jg-continuar')).to_be_visible()
    p.reload()
    assert not guiadas()
    pulsar('#jg-continuar')
    expect(respuesta).to_have_value(RESPUESTA)
    pulsar('#jg-sig')
    expect(respuesta).to_have_value('Me ayudó tomar una pausa.')
    if ancho == 320:
        # Al fallar el guardado no se concede la recompensa ni se pierde la respuesta.
        xp = p.evaluate('window.cons._t.xpTotal()')
        p.evaluate("""() => {
            window.escribir = Storage.prototype.setItem;
            Storage.prototype.setItem = function(k, v) {
                if (k === KEY) throw new DOMException('Lleno', 'QuotaExceededError');
                return window.escribir.call(this, k, v);
            };
        }""")
        pulsar('#jg-guardar')
        expect(panel.locator('#jg-estado')).to_contain_text('No se pudo guardar')
        expect(respuesta).to_have_value('Me ayudó tomar una pausa.')
        assert not guiadas() and p.evaluate('window.cons._t.xpTotal()') == xp
        p.evaluate('() => { Storage.prototype.setItem = window.escribir }')
    pulsar('#jg-guardar')
    expect(panel.locator('#jr-new')).to_be_visible()
    comprobar_vista()
    original, = guiadas()
    if ancho == 320:
        assert p.evaluate('window.cons._t.xpTotal()') == xp + 10
    assert original['d'] == SEMANA[0] and RESPUESTA in original['txt']
    assert original['guia']['area'] and original['guia']['tema']
    assert 'Me ayudó tomar una pausa.' in original['txt']

    # Corregir conserva la misma entrada, el tema y las demás respuestas.
    pulsar(panel.locator(f'[data-jr="{original["id"]}"]').last)
    expect(respuesta).to_have_value(RESPUESTA)
    respuesta.fill('Releí la lección con calma.')
    pulsar('#jg-guardar')
    expect(panel.locator('#jr-new')).to_be_visible()
    p.reload()
    guardada, = guiadas()
    assert guardada['id'] == original['id'] and guardada['guia']['tema'] == original['guia']['tema']
    assert 'Releí la lección con calma.' in guardada['txt'] and RESPUESTA not in guardada['txt']
    assert 'Me ayudó tomar una pausa.' in guardada['txt']
    semana(1, 1)

    pulsar('#jg-temas')
    expect(temas).to_have_count(42)
    comprobar_vista()
    buscar = panel.locator('#jg-buscar')
    buscar.fill('sin-coincidencias-zzzz')
    expect(panel.locator('[data-jg-tema]:visible')).to_have_count(0)
    buscar.fill('dinero')
    alternativa = panel.locator('[data-jg-tema]:visible').first
    expect(alternativa).to_be_visible()
    pulsar(alternativa)
    respuesta.fill('Revisaré mis gastos el viernes.')
    pulsar('#jg-guardar')
    expect(panel.locator('#jr-new')).to_be_visible()
    guardada, otra = guiadas()
    assert otra['guia']['tema'] != guardada['guia']['tema']
    assert otra['id'] != guardada['id'] and otra['d'] == SEMANA[0]
    assert p.evaluate('state.enfoque.diario[0]') == libre
    entradas = 2
    if ancho == 320:
        # Dos temas del mismo ámbito son dos entradas, pero cuentan como una sola área.
        pulsar('#jg-temas')
        buscar.fill('constancia')
        pulsar(panel.locator('[data-jg-tema]:visible').first)
        respuesta.fill('Preparar el escritorio me facilita empezar.')
        pulsar('#jg-guardar')
        entradas += 1
        assert guiadas()[-1]['guia']['area'] == otra['guia']['area']
        assert guiadas()[-1]['guia']['tema'] != otra['guia']['tema']
        semana(2, entradas)

    # La semana que termina en enero sigue empezando el lunes de diciembre.
    ir(SEMANA[-1])
    semana(2, entradas)
    pulsar('#jg-hoy')
    pulsar(panel.get_by_text('Leer lo escrito esta semana', exact=True))
    expect(panel).to_contain_text('Releí la lección con calma.')
    expect(panel).to_contain_text('Revisaré mis gastos el viernes.')
    expect(panel).not_to_contain_text(LIBRE)
    respuesta.fill('Mi conclusión de la semana.')
    pulsar('#jg-guardar')
    expect(panel.locator('#jr-new')).to_be_visible()
    assert guiadas()[-1]['d'] == SEMANA[-1]
    semana(3, entradas + 1)
    ir('2027-01-04')
    expect(panel.locator('#jg-semana')).to_contain_text('0/7')
    pulsar('#jg-semana')
    expect(dias).to_have_count(7)
    expect(dias.first).to_have_attribute('data-jg-dia', '2027-01-04')
    expect(dias.last).to_have_attribute('data-jg-dia', '2027-01-10')
    assert len(guiadas()) == entradas + 1
    if ancho == 320:
        # Las seis semanas anteriores recorren los 42 temas, cada uno una sola vez.
        expect(panel.locator('#jg-next')).to_be_disabled()
        propuestas = []
        for i in range(6):
            pulsar('#jg-prev')
            if i == 0:
                expect(panel.locator('[data-jg-ver]')).to_have_count(entradas + 1)
            propuestas.extend(dias.evaluate_all(
                'els => els.map(e => e.querySelector("small").parentElement.textContent)'))
        assert len(set(propuestas)) == 42
        pulsar('#jg-esta')
        expect(dias.first).to_have_attribute('data-jg-dia', '2027-01-04')
        # Ni la entrada ni lo que quedó a medio escribir se muestran a la cuenta siguiente.
        pulsar('#jg-volver')
        pulsar('#jg-hoy')
        respuesta.fill('Borrador de mi cuenta local')
        assert p.evaluate("saveAuth({uid:'demo', access_token:'simulado', expires_at:4102444800000})")
        expect(panel.locator('#jg-hoy')).to_be_visible()
        expect(panel.locator('#jg-continuar')).to_be_hidden()
        expect(panel.locator('[data-jr]')).to_have_count(0)
        assert not p.evaluate('state.enfoque.diario.length')
        pulsar('#jg-hoy')
        expect(respuesta).to_have_value('')
    assert not errores, errores
    print(ancho, 'escritura libre, preguntas, borrador, edición, catálogo y balance semanal', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw, pw.chromium.launch(executable_path=which('chromium')) as navegador:
        for ancho in [320, 390, 1280]:
            probar(navegador, ancho)
