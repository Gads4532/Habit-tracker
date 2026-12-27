"""De la práctica de un hábito al reloj de Hoy, sin marcar el hábito por hacer el mínimo."""
from pathlib import Path
from shutil import which
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
APP = 'https://app.test/?v='


def responder(ruta):
    url = urlsplit(ruta.request.url)
    if url.netloc == 'app.test' and url.path == '/' and ruta.request.resource_type == 'document':
        ruta.fulfill(body=HTML, content_type='text/html')
    else:
        ruta.fulfill(json={})


def probar(browser, ancho):
    movil = ancho < 600
    p = browser.new_page(viewport={'width': ancho, 'height': 850}, timezone_id='America/Caracas',
                         is_mobile=movil, has_touch=movil, service_workers='block')
    p.add_init_script("localStorage.setItem('habit-solo-local','1')")
    p.set_default_timeout(12000)
    p.route('**/*', responder)
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.clock.install(time='2026-12-10T15:34:00Z')
    p.goto(APP + 'hoy')

    def pulsar(el):
        el.tap() if movil else el.click()

    def reloj():
        return p.evaluate('window.temp.estado()')

    def progreso():
        return p.evaluate('''() => ({
            hecho: isDone(state.habits[0], today()),
            xp: state.enfoque.xp.total,
            agenda: state.enfoque.agendaHoy.items.some(i => i.hecho)
        })''')

    # El selector respeta un título propio y deja la señal, el mínimo y los pasos editables.
    pulsar(p.locator('#add'))
    nombre = p.locator('#hb-edit-nombre')
    nombre.fill('Mi lectura')
    pulsar(p.locator('#hb-practica'))
    p.locator('#ap-elegir .ap-picker input').fill('páginas')
    pulsar(p.locator('#ap-elegir [data-ap-ficha="1"]'))
    expect(nombre).to_have_value('Mi lectura')
    expect(p.locator('#form [name=minima]')).to_have_value('Leer una página')
    expect(p.locator('#form [name=despuesDe]')).to_have_value('Al abrir el libro')
    paso1 = 'Marca la página donde empiezas'
    paso2 = 'Lee durante el tiempo que reservaste'
    expect(p.locator('#hb-practica-min')).to_have_value('10')
    pulsar(p.locator('#hb-edit-horario > summary'))
    pulsar(p.locator('#hb-ops [data-op=hora]'))
    p.locator('#h-hour').select_option('11')
    p.locator('#h-min').select_option('35')
    expect(p.locator('#hb-h-fin')).to_have_value('11:45')
    pulsar(p.locator('#form button[type=submit]'))
    h = p.evaluate('state.habits[0]')
    assert h['practicaId'] == 1 and h['pasosPractica'][:2] == [paso1, paso2], h

    assert h['min'] == 10 and h['duracionesHora']['11:35'] == 10, h
    p.evaluate("""() => {
        Object.assign(state.enfoque.agendaHoy, {organizado:Date.now(), ocultos:['sueno:bajar']});
        save();
    }""")
    p.goto(APP + 'agenda')
    tablero = p.locator('.ag-tablero')
    pulsar(tablero.get_by_role("button", name="Iniciar · Mi lectura"))
    expect(p.locator('#temp-chip')).to_be_visible()
    inicio = reloj()
    assert inicio['ref'] == h['id'] and inicio['min'] == 10 and 0 < inicio['quedan'] <= 600, inicio
    antes = progreso()
    assert not antes['hecho'] and not antes['agenda'], antes
    panel = p.locator('#ag-ap-ejecucion')
    avanzar = panel.locator('[data-ap-ejecutar]')
    expect(avanzar).to_have_text(paso1)
    expect(avanzar).to_be_visible()
    assert panel.evaluate('e => e.scrollWidth <= e.clientWidth + 1')
    pulsar(avanzar)
    expect(avanzar).to_have_text(paso2)
    p.clock.fast_forward(15000)
    p.reload()
    expect(avanzar).to_have_text(paso2)
    assert 0 < reloj()['quedan'] <= inicio['quedan'] - 14

    # Registrar el mínimo conserva el reloj, sus plazos y el estado pendiente del hábito.
    minimo = panel.locator('[data-ap-breve]')
    expect(panel).to_contain_text('Leer una página')
    pulsar(minimo)
    expect(panel).to_contain_text('Mínimo registrado')
    expect(avanzar).to_have_text(paso2)
    p.clock.fast_forward(3000)
    final = reloj()
    assert final['id'] == inicio['id'] and final['fin'] == inicio['fin'] and not final.get('pausa'), final
    assert progreso() == antes, progreso()
    p.reload()
    expect(minimo).to_have_text('Deshacer mínimo')
    expect(avanzar).to_have_text(paso2)
    assert progreso() == antes, progreso()
    pulsar(minimo)
    expect(minimo).to_have_text('Hice el mínimo')
    assert progreso() == antes, progreso()
    assert not errores, errores
    p.close()
    print(f'{ancho}px · práctica desde el hábito, pasos, recarga y mínimo sin completar ✓')


if __name__ == '__main__':
    with sync_playwright() as pw, pw.chromium.launch(executable_path=which('chromium')) as browser:
        for ancho in (320, 390, 1280):
            probar(browser, ancho)
