"""Distingue la instalación Android de la web, con permisos y red simulados."""
from pathlib import Path
from runpy import run_path
from shutil import which

from playwright.sync_api import expect, sync_playwright

agenda = run_path(str(Path(__file__).with_name('agenda-widget-ui.py')))


def ajustes(p):
    p.locator('#open-ajustes').tap()
    fila = p.locator('#s-version')
    expect(fila).to_be_visible()
    assert fila.evaluate('e => e.scrollWidth <= e.clientWidth + 1')
    return fila


def comprobar(browser):
    p, errores = agenda['abrir'](browser, 320)
    expect(p.locator('#ver a')).to_have_attribute('href', p.evaluate('OP_APK'))
    fila = ajustes(p)
    expect(fila.locator('a')).to_have_attribute('href', p.evaluate('OP_APK'))
    expect(fila).to_contain_text('sin versión identificada')
    assert not errores
    p.close()

    p, errores = agenda['abrir'](browser, 390)
    p.evaluate("OrgAndroid.versionInstalada = () => '1.0.35'")
    fila = ajustes(p)
    expect(fila).to_contain_text('Web v' + p.evaluate('APP_VERSION'))
    expect(fila).to_contain_text('App Android v1.0.35')
    expect(fila.locator('a')).to_have_attribute('href', p.evaluate('OP_APK'))
    buscar = fila.locator('button')
    estado = fila.get_by_role('status')
    p.evaluate("swReg = {active:true, update: async () => {throw Error('Red')}}")
    buscar.tap()
    expect(estado).to_contain_text('No se pudo comprobar')
    p.evaluate('swReg.update = async () => {}')
    buscar.tap()
    expect(estado).to_have_text('Sin actualizaciones web pendientes.')
    p.evaluate("""() => { swReg.update = async () => {
        const worker = swReg.installing = new EventTarget()
        worker.state = 'installing'
        setTimeout(() => {
            swReg.installing = null
            swReg.waiting = worker
            worker.state = 'installed'
            worker.dispatchEvent(new Event('statechange'))
        }, 50)
    }}""")
    buscar.tap()
    expect(estado).to_contain_text('Actualización web lista')
    expect(p.locator('#upd')).to_be_visible()
    assert not errores
    p.close()

    p, errores = agenda['abrir'](browser, 320)
    p.evaluate("""() => {
        window.actualizar = window.bloqueos = 0
        OrgAndroid.versionInstalada = () => '1.0.38'
        OrgAndroid.actualizarApp = () => window.actualizar++
        OrgAndroid.abrirBloqueos = () => window.bloqueos++
    }""")
    fila = ajustes(p)
    expect(fila.locator('a')).to_have_count(0)
    assert p.evaluate("window.actualizar === 0 && window.bloqueos === 0")
    fila.get_by_role('button', name='Actualizar app', exact=True).tap()
    p.locator('#s-bloqueos').tap()
    assert p.evaluate("window.actualizar === 1 && window.bloqueos === 1")
    assert not errores, errores
    p.close()

    p, errores = agenda['abrir'](browser, 320, ua=agenda['CHROME_ANDROID'], puente=False, pwa=True)
    expect(p.locator('#ver')).to_have_text('Acceso web v' + p.evaluate('APP_VERSION'))
    expect(p.locator('#ver a')).to_have_count(0)
    p.context.set_offline(True)
    p.evaluate("document.getElementById('check-upd').click()")
    expect(p.locator('.ver [role=status]')).to_contain_text('Sin conexión')
    assert not errores
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw, pw.chromium.launch(executable_path=which('chromium')) as browser:
        comprobar(browser)
    print('Actualizaciones web, Android actual y anterior, acceso web, errores de red.')
