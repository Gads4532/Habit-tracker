"""Verifica los accesos al modo del sistema y la conservación de la sesión de enfoque."""
from pathlib import Path
from shutil import which
from playwright.sync_api import expect, sync_playwright

APP = 'https://app.test/?v=enfoque'
HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()

def probar(browser, ancho, puente):
    p = browser.new_page(viewport={'width':ancho,'height':844}, service_workers='block')
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    if puente:
        p.add_init_script('window.aperturas=0;window.pausas=0;window.OrgAndroid={abrirPausa(){window.pausas++},abrirConcentracion(){window.aperturas++}}')
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html') if r.request.url == APP else r.fulfill(json={}))
    p.goto(APP)
    p.locator('#abrir-concentracion').click()
    hoja = p.locator('#sheet-body')
    expect(hoja.get_by_role('heading', name='Modo concentración')).to_be_visible()
    expect(hoja).to_contain_text('WhatsApp')
    hoja.get_by_text('Ocultar mensajes que ya estaban en pantalla').click()
    expect(hoja.get_by_text('Descarta las notificaciones', exact=False)).to_be_visible()
    if puente:
        hoja.locator('#f-bienestar').click()
        assert p.evaluate('aperturas') == 1
        assert p.evaluate('pausas') == 0
        hoja.locator('#f-pausa').click()
        assert p.evaluate('pausas') == 1
    else:
        expect(hoja.get_by_text('Abre Ajustes en tu teléfono',exact=False)).to_be_visible()
        expect(hoja.locator('#f-bienestar, #f-pausa')).to_have_count(0)
    hoja.get_by_role('button',name='Cerrar',exact=True).click()
    p.locator('[data-go=enfoque]').click()
    p.locator('#f-que').fill('Leer el capítulo')
    p.locator('#f-concentracion > summary').click()
    if puente:
        p.locator('#f-bienestar').click()
        assert p.evaluate('aperturas') == 2
        hoja.locator('#f-pausa').click()
        assert p.evaluate('pausas') == 2
    expect(p.locator('#f-que')).to_have_value('Leer el capítulo')
    p.locator('#f-cancel').click()
    assert not errores, errores
    print(ancho, 'modo del sistema y formulario', 'con puente' if puente else 'desde web', flush=True)
    p.close()

if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which('chromium'))
        try:
            for ancho, puente in [(320,True), (390,False), (1280,False)]:
                probar(browser,ancho,puente)
        finally:
            browser.close()
