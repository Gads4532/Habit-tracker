"""Integración de Billuyo sin red y con almacenamiento ficticio en cada origen."""
import json
from pathlib import Path
from shutil import which
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


APP = 'https://gads4532.github.io/Habit-tracker/'
BILLUYO = 'https://gads4532.github.io/Finanzas-personales/'
HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
SIMULACION = """<!doctype html><meta charset="utf-8"><title>Billuyo</title>
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <p id="saldo"></p><button id="anotar">Anotar gasto</button>
  <script>
    const cuenta = JSON.parse(localStorage.getItem('finanzas-v1'));
    const saldo = document.getElementById('saldo');
    saldo.textContent = cuenta.saldo;
    document.getElementById('anotar').onclick = () => {
      cuenta.saldo -= 5;
      localStorage.setItem('finanzas-v1', JSON.stringify(cuenta));
      saldo.textContent = cuenta.saldo;
    };
  </script>"""


def comprobar(browser, ancho, app=APP, android=False):
    externo = app != APP or android
    movil = ancho < 600
    ajustes = {'user_agent': 'Mozilla/5.0 (Linux; Android 13) OrgPersonalAndroid/1.0'} if android else {}
    origen = 'https://' + urlsplit(BILLUYO).netloc
    cuenta = {'saldo': 50, 'nombre': 'Cuenta de prueba'}
    datos = {'origins': [{'origin': origen, 'localStorage': [
        {'name': 'finanzas-v1', 'value': json.dumps(cuenta)}
    ]}], 'cookies': []}
    ctx = browser.new_context(viewport={'width': ancho, 'height': 844},
                              timezone_id='America/Caracas', service_workers='block',
                              storage_state=datos, is_mobile=movil, has_touch=movil, **ajustes)
    solicitudes = []
    errores = []

    def responder(ruta):
        url = ruta.request.url
        if url == app:
            ruta.fulfill(body=HTML, content_type='text/html')
        elif url.startswith(BILLUYO.rstrip('/')):
            solicitudes.append(url)
            ruta.fulfill(body=SIMULACION, content_type='text/html')
        else:
            ruta.abort()

    # Interceptar también la primera navegación de cada pestaña nueva.
    ctx.route('**/*', responder)
    ctx.on('page', lambda pagina: pagina.on('pageerror', lambda e: errores.append(str(e))))
    p = ctx.new_page()
    p.set_default_timeout(6000)
    p.clock.set_fixed_time('2026-12-12T15:00:00Z')
    p.goto(app)

    def tocar(control):
        control.tap() if movil else control.click()

    dialogo = p.locator('dialog#finanzas-dialog')
    marco = p.locator('iframe#billuyo')
    saldo = 50
    for entrada in ['cabecera', 'apartados', 'inicio', 'rapido', 'prioridades']:
        vista = 'prioridades' if entrada == 'cabecera' else entrada
        tocar(p.locator(f'[data-tdn={vista}]'))
        previa = p.locator('#view-' + vista)
        expect(previa).to_be_visible()
        if entrada == 'cabecera':
            acceso = p.locator('a#abrir-finanzas')
            expect(acceso).to_be_visible()
            expect(acceso).to_have_attribute('href', BILLUYO)
            expect(marco).to_have_count(0)
            assert not solicitudes, solicitudes
        elif vista == 'apartados':
            campo = p.get_by_role('searchbox', name='Buscar apartado')
            acceso = p.locator('.ap-t[data-ir=finanzas]')
            for texto in ['finanzas personales', 'Billuyo']:
                campo.fill(texto)
                expect(acceso).to_be_visible()
        elif vista == 'prioridades':
            tocar(previa.locator('[data-edit]'))
            tocar(previa.locator('[data-agregar=finanzas]'))
            tocar(previa.locator('[data-edit]'))
            acceso = previa.locator('[data-abrir=finanzas]')
        else:
            tocar(previa.locator('#ini-directorio > summary' if vista == 'inicio' else '#rp-mas > summary'))
            acceso = previa.locator('[data-ir=finanzas]')
        assert p.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
        previas = len(solicitudes)

        if externo:
            with ctx.expect_page(timeout=6000) as nueva:
                tocar(acceso)
            pagina = nueva.value
            expect(pagina).to_have_url(BILLUYO)
            expect(pagina.locator('#saldo')).to_have_text(str(saldo))
            assert pagina.evaluate('window.opener === null')
            expect(dialogo).to_be_hidden()
            assert not any(f.url.startswith(BILLUYO) for f in p.frames)
            pagina.close()
        else:
            tocar(acceso)
            expect(dialogo).to_have_js_property('open', True)
            expect(dialogo.locator('iframe#billuyo')).to_be_visible()
            frame = p.frame_locator('iframe#billuyo')
            expect(frame.locator('#saldo')).to_have_text(str(saldo))
            assert len(ctx.pages) == 1
            assert dialogo.evaluate('el => el.scrollWidth <= el.clientWidth + 1')
            if entrada == 'cabecera':
                tocar(frame.locator('#anotar'))
                saldo -= 5
                expect(frame.locator('#saldo')).to_have_text(str(saldo))
            tocar(dialogo.locator('#finanzas-volver'))
            expect(dialogo).to_be_hidden()
            assert p.evaluate("JSON.parse(localStorage.getItem('finanzas-v1'))") == {**cuenta, 'saldo': saldo}
        expect(marco).to_have_count(0)
        assert solicitudes[previas:] == [BILLUYO], solicitudes
        expect(previa).to_be_visible()
        expect(p).to_have_url(app)
        if vista == 'apartados':
            expect(campo).to_have_value('Billuyo')
    assert not errores, errores
    print(ancho, 'Android' if android else app, 'pestaña nueva' if externo else 'integración y regreso', flush=True)
    ctx.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which('chromium'))
        try:
            for ancho in [320, 390, 1280]:
                comprobar(browser, ancho)
            comprobar(browser, 1280, app='https://app.test/')
            comprobar(browser, 390, android=True)
        finally:
            browser.close()
