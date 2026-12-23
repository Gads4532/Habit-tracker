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


def comprobar_actualizacion_visible(browser):
    # Incluso con Ajustes abierto antes de que el teléfono exponga el actualizador.
    p, errores = agenda['abrir'](browser, 320, puente=False)
    fila = ajustes(p)
    p.evaluate("""() => {
        window.actualizar = window.web = 0
        swReg = {active:true, update:async () => web++}
        opUltimaWeb = 0
        window.OrgAndroid = puentePrueba
        OrgAndroid.versionInstalada = () => '1.0.40'
        OrgAndroid.actualizarApp = () => actualizar++
        opActualizarAvisos()
        opActualizarAvisos()
    }""")
    expect(fila).to_contain_text('1.0.40')
    expect(fila).to_contain_text('Disponible · Android 1.0.42')
    boton = fila.get_by_role('button', name='Actualizar app', exact=True)
    expect(boton).to_have_count(1)
    expect(boton).to_be_in_viewport(ratio=1)
    assert p.evaluate('web === 1 && actualizar === 0')
    boton.tap()
    assert p.evaluate('actualizar') == 1
    p.locator('#s-inicio').select_option('inicio')
    p.locator('dialog[open] .hecho-btn').tap()
    expect(fila).not_to_be_visible()
    assert p.evaluate("localStorage.getItem('habit-inicio') === 'inicio' && actualizar === 1")
    aviso = p.locator('#op-android-upd')
    expect(aviso).to_be_visible()
    aviso.locator('.op-actualizar').tap()
    assert p.evaluate('actualizar') == 2
    aviso.locator('#op-android-ocultar').tap()
    p.evaluate('opActualizarAvisos()')
    expect(aviso).not_to_be_visible()
    expect(ajustes(p).locator('.op-actualizar')).to_be_visible()
    assert not errores, errores
    p.close()

    p, errores = agenda['abrir'](browser, 360)
    p.evaluate("""() => {
        OrgAndroid.versionInstalada = () => '1.0.42'
        OrgAndroid.actualizarApp = () => {}
        opActualizarAvisos()
    }""")
    expect(aviso := p.locator('#op-android-upd')).not_to_be_visible()
    oficial = p.evaluate('OP_APK')
    asset = {'state': 'uploaded', 'browser_download_url': 'https://otro.test/app.apk'}
    consultas = []

    def version(route):
        consultas.append(route.request.headers)
        route.fulfill(json={'tag_name': 'android', 'body': 'Compilación 43 (ejemplo).', 'assets': [asset]})

    p.route('https://api.github.com/repos/**', version)
    for i in range(3):
        p.evaluate('() => { opConsultaAPK = 0; return opConsultarAPK() }')
        if not i:
            expect(aviso).not_to_be_visible()
            asset['browser_download_url'] = oficial
    expect(aviso).to_contain_text('1.0.43 disponible')
    assert len(consultas) == 2 and not any('referer' in h or 'authorization' in h for h in consultas)
    assert not errores, errores
    p.close()

    p, errores = agenda['abrir'](browser, 320, ua=agenda['CHROME_ANDROID'], puente=False, pwa=True)
    fila = ajustes(p)
    expect(fila.locator('.op-actualizar')).to_have_count(0)
    expect(fila.locator('button')).to_have_text('Actualizar versión web')
    expect(p.locator('#op-android-upd')).not_to_be_visible()
    assert not errores, errores
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw, pw.chromium.launch(executable_path=which('chromium')) as browser:
        comprobar(browser)
        comprobar_actualizacion_visible(browser)
    print('Actualizaciones web, Android actual y anterior, acceso web, errores de red.')
