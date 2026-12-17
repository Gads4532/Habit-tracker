"""Verifica la vista de agenda entre dos navegadores con el API de cuenta simulado."""
import json
from pathlib import Path
from shutil import which
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
APP = 'https://app.test/?v=agenda'
CUENTA = '00000000-0000-4000-8000-000000000001'


def probar(browser):
    preferencias, errores = {}, []
    def responder(r):
        if r.request.url == APP:
            return r.fulfill(body=HTML, content_type='text/html')
        url = urlsplit(r.request.url)
        if url.path == '/rest/v1/agenda_vistas':
            uid = r.request.headers['authorization'].removeprefix('Bearer ')
            if r.request.method == 'POST':
                dato = r.request.post_data_json
                assert dato['user_id'] == uid
                if dato['revision'] > preferencias.get(uid, {}).get('revision', 0):
                    preferencias[uid] = dato
            else:
                assert parse_qs(url.query)['user_id'] == ['eq.' + uid]
            return r.fulfill(json=[preferencias[uid]] if uid in preferencias else [])
        return r.fulfill(json=[] if '/rest/v1/' in url.path else {})

    def nuevo(ancho, anterior=None):
        ctx = browser.new_context(viewport={'width':ancho, 'height':844}, service_workers='block')
        p = ctx.new_page()
        p.on('pageerror', lambda e: errores.append(str(e)))
        p.route('**/*', responder)
        sesion = json.dumps({'uid':CUENTA, 'access_token':CUENTA, 'expires_at':4102444800000})
        p.add_init_script('localStorage.setItem("habit-auth", '+json.dumps(sesion)+')')
        if anterior:
            p.add_init_script('if (!sessionStorage.migrado) {localStorage.setItem("ag-vista", '+json.dumps(anterior)+');sessionStorage.migrado="1"}')
        p.goto(APP)
        return p

    def elegida(p, vista):
        expect(p.locator('[data-agc-vista="'+vista+'"]')).to_have_attribute('aria-pressed','true')

    escritorio = nuevo(1280, 'una')
    elegida(escritorio, 'una')
    escritorio.wait_for_function("!localStorage.getItem('ag-vista') && !JSON.parse(localStorage.getItem('ag-vista:'+auth.uid)).pendiente")
    assert preferencias[CUENTA]['vista'] == 'una'
    movil = nuevo(390, 'cal')
    elegida(movil, 'una')
    movil.locator('[data-agc-vista=lista]').click()
    movil.wait_for_function("!JSON.parse(localStorage.getItem('ag-vista:'+auth.uid)).pendiente")
    escritorio.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    elegida(escritorio,'lista')

    movil.context.set_offline(True)
    movil.locator('.ag-elegir-vista summary').click()
    movil.locator('[data-agc-vista=cal]').click()
    assert movil.evaluate("JSON.parse(localStorage.getItem('ag-vista:'+auth.uid)).pendiente")
    assert preferencias[CUENTA]['vista'] == 'lista'
    movil.context.set_offline(False)
    movil.wait_for_function("!JSON.parse(localStorage.getItem('ag-vista:'+auth.uid)).pendiente")
    escritorio.reload()
    elegida(escritorio,'cal')

    # Cambia de cuenta en el mismo navegador. Sus preferencias son independientes.
    movil.evaluate("""() => saveAuth({uid:'otra',access_token:'otra',expires_at:4102444800000})""")
    elegida(movil,'lista')
    movil.locator('.ag-elegir-vista summary').click()
    movil.locator('[data-agc-vista=una]').click()
    movil.wait_for_function("!JSON.parse(localStorage.getItem('ag-vista:'+auth.uid)).pendiente")
    assert preferencias['otra']['vista'] == 'una' and preferencias[CUENTA]['vista'] == 'cal'
    assert not errores, errores
    print('Dos dispositivos, migración, cambio sin conexión, recarga y separación por cuenta',flush=True)
    for p in (movil, escritorio):
        p.context.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which('chromium'))
        try:
            probar(browser)
        finally:
            browser.close()
