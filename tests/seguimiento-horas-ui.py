"""Seguimiento al empezar, vencer y archivar el día, sin responder por la persona."""
import re
from pathlib import Path
from shutil import which

from playwright.sync_api import expect, sync_playwright


ROOT = Path(__file__).resolve().parents[1]
HTML = (ROOT / 'index.html').read_bytes()
APP = 'https://app.test/?v=agenda'
FUERA = 'https://app.test/pausa-prueba'
DIA = '2026-12-11'
MANANA = '2026-12-12'
TITULO = 'Preparar el taller de lectura'
SIN_CONFIRMAR = re.compile('Sin confirmar', re.I)


def probar(browser):
    p = browser.new_page(viewport={'width': 360, 'height': 820}, has_touch=True,
                         is_mobile=True, timezone_id='America/Caracas', service_workers='block')
    p.set_default_timeout(10000)
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))

    def responder(r):
        if r.request.url == APP:
            return r.fulfill(body=HTML, content_type='text/html')
        if r.request.url == FUERA:
            return r.fulfill(body='<title>Pausa de la prueba</title>', content_type='text/html')
        return r.fulfill(json={})

    p.route('**/*', responder)
    p.add_init_script("localStorage.setItem('habit-solo-local','1')")
    p.clock.install(time='2026-12-11T13:55:00Z')  # 09:55 en Caracas
    p.goto(APP)
    p.evaluate("""([hoy, manana, titulo]) => {
      const e = state.enfoque;
      const plan = (fecha, id, t, h) => ({
        fecha, organizado:Date.now(), ocultos:['sueno:bajar'], completa:false,
        items:[{id, tipo:'libre', t, h, min:20, hecho:false}]
      });
      e.agendaHoy = plan(hoy, 'taller', titulo, '10:00');
      e.agendaPlanes = {[manana]:plan(manana, 'biblioteca', 'Visitar la biblioteca', '10:15')};
      save();
    }""", [DIA, MANANA, TITULO])
    p.reload()
    panel = p.locator('#view-agenda [data-seg-panel]')
    hoja = p.locator('#sheet-body')
    fila = hoja.locator('[data-seg-abrir="taller"]')

    def sin_evasiones():
        # Los avisos y las observaciones automáticas sí pueden dejar registros.
        respuestas = p.evaluate("""() => Object.values(state.enfoque.seguimiento?.registros || {})
          .filter(x => x && x.estado === 'evite')""")
        assert not respuestas, respuestas

    def revisar_fila(patron):
        panel.locator('[data-seg-lista]').tap()
        expect(fila).to_be_visible()
        expect(fila.locator('..')).to_contain_text(TITULO)
        expect(fila.locator('..')).to_contain_text(patron)
        p.keyboard.press('Escape')
        expect(fila).to_be_hidden()

    def historial():
        boton = panel.locator('[data-seg-hist]:visible')
        if not boton.count():
            panel.locator('[data-seg-lista]').tap()
            boton = hoja.locator('[data-seg-hist]')
        boton.tap()
        expect(hoja).to_contain_text(TITULO)
        expect(hoja).to_contain_text(SIN_CONFIRMAR)
        sin_evasiones()

    # Antes de la hora, el único bloque aún no está vencido.
    expect(panel).to_be_visible()
    assert p.evaluate('today()') == DIA
    expect(panel).not_to_contain_text(SIN_CONFIRMAR)
    sin_evasiones()

    # No se recarga ni se responde entre las dos transiciones.
    aviso = p.locator('#toast.on button')
    p.clock.fast_forward(5 * 60_000)
    expect(aviso).to_have_text('Responder')
    aviso.tap()
    expect(hoja.locator('[data-seg-resp=curso]')).to_be_visible()
    p.keyboard.press('Escape')
    p.clock.fast_forward(3 * 60_000)  # 10:03
    revisar_fila(re.compile('en curso|ahora|en horario|estás haciendo', re.I))
    sin_evasiones()
    p.clock.fast_forward(7 * 60_000)  # 10:10
    expect(aviso).to_have_text('Responder')
    p.clock.fast_forward(10_000)
    expect(aviso).to_have_count(0)
    p.clock.fast_forward(590_000)
    expect(aviso).to_have_text('Responder')
    aviso.tap()
    expect(hoja).to_contain_text(SIN_CONFIRMAR)
    p.keyboard.press('Escape')
    p.clock.fast_forward(3 * 60_000)  # 10:23
    revisar_fila(SIN_CONFIRMAR)
    sin_evasiones()
    assert p.evaluate("""() => state.enfoque.agendaHoy.items.some(
      x => x.id === 'taller' && !x.hecho)""")

    # La app se cierra con la agenda antigua y vuelve a abrirse al día siguiente.
    # El propio arranque debe archivar el día antes de aplicar el nuevo plan.
    p.goto(FUERA)
    p.clock.fast_forward(24 * 60 * 60_000)
    p.goto(APP)
    expect(panel).to_be_visible()
    assert p.evaluate('today()') == MANANA
    assert p.evaluate("""([ayer, hoy, titulo]) => {
      const e = state.enfoque;
      return e.agendaHoy.fecha === hoy &&
        e.agendaHoy.items.some(x => x.id === 'biblioteca') &&
        !e.agendaHoy.items.some(x => x.id === 'taller') &&
        e.agendaHist[ayer]?.some(x => x.t === titulo && !x.hecho);
    }""", [DIA, MANANA, TITULO])
    historial()
    p.reload()
    expect(panel).to_be_visible()
    historial()
    assert not errores, errores
    print('360 px · cambio de hora, vencimiento e historial del día anterior sin evasiones', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which('chromium'))
        try:
            probar(browser)
        finally:
            browser.close()
