"""Prueba local del acceso a WhatsApp en la web. No se abre WhatsApp ni se envían datos."""
from pathlib import Path
from runpy import run_path
from shutil import which
from urllib.parse import unquote

from playwright.sync_api import expect, sync_playwright


agenda = run_path(str(Path(__file__).with_name('agenda-widget-ui.py')))
ANDROID = agenda['CHROME_ANDROID']
IPHONE = ('Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 '
          '(KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1')


def pagina(browser, ancho, ua, pwa):
    if ua:
        p, errores = agenda['abrir'](browser, ancho, puente=False, ua=ua, pwa=pwa)
    else:
        p = browser.new_page(viewport={'width': ancho, 'height': 850},
                             timezone_id='America/Caracas', service_workers='block')
        errores = []
        p.on('pageerror', lambda e: errores.append(str(e)))
        p.route('**/*', agenda['responder'])
        p.clock.set_fixed_time('2026-12-31T09:00:00-04:00')
        p.goto(agenda['APP'])
    p.set_default_timeout(5000)
    # Congelar Date mantiene el día estable. Solo avanza el reloj monótono del contador.
    simular = """
      window.aperturas = [];
      window.open = url => { aperturas.push(String(url)); return null; };
      window.instante = 1000;
      Object.defineProperty(performance, 'now', {value: () => instante, configurable: true});
    """
    p.add_init_script(simular)
    p.evaluate(simular)
    agenda['preparar'](p)
    return p, errores


def puerta(p):
    if not p.locator('#wa-web').is_visible():
        p.locator('#av-campana').click()
    p.locator('#wa-web').click()
    modal = p.locator('#wa-puerta')
    expect(modal).to_be_visible()
    assert modal.evaluate('e => e.scrollWidth <= e.clientWidth + 1')


def meta(p, n):
    campo = p.locator('#wa-cantidad')
    expect(campo).to_have_attribute('min', '1')
    expect(campo).to_have_attribute('max', '99')
    campo.fill(str(n))
    p.locator('#wa-guardar').click()


def avanzar(p, ms):
    p.evaluate('ms => { instante += ms; }', ms)


def sin_abrir(p):
    assert p.evaluate('aperturas') == []
    assert p.url.startswith(agenda['APP'].split('?')[0])


def comprobar_pendientes(p, android):
    puerta(p)
    enlace = p.locator('#wa-android')
    if android:
        expect(enlace).to_be_visible()
        href = unquote(enlace.get_attribute('href'))
        assert href.startswith('intent://agenda/telefono#Intent;scheme=organizacionpersonal;')
        assert 'package=io.github.gads4532.organizacion;' in href
        assert not any(t in href for t in ('Dibujar', 'informe', 'Desayunar', '2026-12-31'))
    else:
        expect(enlace).to_be_hidden()
    meta(p, 2)
    expect(p.locator('#wa-progreso')).to_contain_text('1 de 2')
    avanzar(p, 60000)
    expect(p.locator('#wa-confirmar, #wa-abrir')).to_be_hidden()
    sin_abrir(p)
    p.locator('#wa-ir-agenda').click()
    expect(p.locator('#wa-puerta')).to_be_hidden()
    expect(p.locator('#ag-tablero-hoy')).to_be_visible()
    sin_abrir(p)


def comprobar_cuenta(p):
    puerta(p)
    meta(p, 1)
    confirmar = p.locator('#wa-confirmar')
    expect(confirmar).to_be_disabled()
    avanzar(p, 29000)
    # Un clic enviado al botón antes de tiempo tampoco debe abrir una pestaña.
    confirmar.dispatch_event('click')
    sin_abrir(p)
    p.locator('#wa-cerrar').click()
    avanzar(p, 40000)
    puerta(p)
    expect(confirmar).to_be_disabled()
    avanzar(p, 29999)
    expect(confirmar).to_be_disabled()
    sin_abrir(p)
    avanzar(p, 1)
    expect(confirmar).to_be_enabled()
    sin_abrir(p)
    confirmar.click()
    urls = p.evaluate('aperturas')
    assert len(urls) == 1, urls
    movil = p.evaluate("/Android|iPhone/.test(navigator.userAgent)")
    assert urls == ['whatsapp://send' if movil else 'https://web.whatsapp.com/']
    p.reload()
    puerta(p)
    expect(p.locator('#wa-abrir')).to_be_visible()
    sin_abrir(p)
    # La confirmación de ayer nunca debe liberar el acceso del día siguiente.
    p.clock.set_fixed_time('2027-01-01T09:00:00-04:00')
    p.reload()
    puerta(p)
    expect(p.locator('#wa-abrir')).to_be_hidden()
    expect(p.locator('#wa-ir-agenda')).to_be_visible()
    sin_abrir(p)


def comprobar_reduccion(p):
    puerta(p)
    meta(p, 3)
    p.locator('#wa-ajustar').click()
    meta(p, 2)
    confirmar = p.locator('#wa-confirmar')
    expect(confirmar).to_be_disabled()
    avanzar(p, 30000)
    expect(confirmar).to_be_enabled()
    confirmar.click()
    expect(p.locator('#wa-progreso')).to_contain_text('1 de 2')
    sin_abrir(p)


if __name__ == '__main__':
    with sync_playwright() as pw, pw.chromium.launch(executable_path=which('chromium')) as browser:
        for nombre, ancho, ua, pwa in [('Escritorio', 1366, None, False),
                                        ('Chrome Android', 320, ANDROID, False),
                                        ('PWA Android', 390, ANDROID, True),
                                        ('iPhone simulado', 375, IPHONE, False)]:
            for caso in [comprobar_pendientes, comprobar_cuenta, comprobar_reduccion]:
                p, errores = pagina(browser, ancho, ua, pwa)
                if caso is comprobar_pendientes:
                    caso(p, ua == ANDROID)
                else:
                    caso(p)
                assert not errores, errores
                p.close()
            print(f'{nombre} · meta diaria, agenda, espera, cancelación, ajuste y cambio de fecha')
