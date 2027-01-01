"""Permisos asíncronos y bloqueo de WhatsApp con un puente de Android simulado."""
from pathlib import Path
from runpy import run_path
from shutil import which
from playwright.sync_api import expect, sync_playwright

widgets = run_path(str(Path(__file__).with_name('mis-widgets-ui.py')))
agenda = widgets['agenda']


def movil(browser, ancho):
    p, errores = agenda['abrir'](browser, ancho, permiso=False)
    widgets['conectar'](p)
    p.evaluate("""() => {
        window.regla = {activa:false};
        window.actividades = true;
        window.pruebas = 0;
        window.semana = [];
        Object.assign(OrgAndroid, {
          versionInstalada: () => '1.0.36',
          estadoWhatsApp: () => JSON.stringify(regla),
          configurarWhatsApp: () => acciones.push('regla'),
          canalActividadPermitido: () => actividades,
          programarAgenda: json => { semana = JSON.parse(json); return true },
          avisosAgendaPendientes: () => semana.length,
          probarNotificacion: () => { pruebas++; return permiso && actividades; }
        })
    }""")
    agenda['preparar'](p)
    p.locator('#av-campana').tap()
    return p, errores


def cambiar(p, dato):
    p.evaluate(dato + '; opActualizarAvisos()')


def comprobar(browser, ancho):
    p, errores = movil(browser, ancho)
    for selector in ['#at-permiso', '#at-wa', '#at-situacion', '#at-probar']:
        expect(p.locator(selector)).to_be_in_viewport(ratio=1)
    assert p.evaluate('!peticiones && !semana.length')
    p.locator('#at-permiso').tap()
    assert p.evaluate('peticiones === 1 && canalSolicitado === false && !semana.length')
    cambiar(p, 'permiso=false')
    expect(p.locator('#at-avisos')).not_to_be_checked()
    expect(p.locator('#at-permiso')).to_be_visible()
    p.locator('#at-permiso').tap()
    cambiar(p, 'permiso=true')
    expect(p.locator('#at-avisos')).to_be_checked()
    expect(p.locator('#at-permiso')).to_be_hidden()
    assert p.evaluate('peticiones === 2 && semana.length > 0')
    p.locator('#at-wa').tap()
    assert p.evaluate("acciones.join() === 'regla' && leerAgenda().dias[0].filas.some(x=>x.hecha)")
    cambiar(p, 'regla = {activa:true,permiso:false,cantidad:3,hechas:1}')
    expect(p.locator('#at-wa')).to_contain_text('Accesibilidad')
    cambiar(p, 'regla.permiso=true')
    expect(p.locator('#at-wa')).to_contain_text('1 de 3')
    cambiar(p, 'regla.confirmada=true')
    expect(p.locator('#at-wa')).to_contain_text('por hoy')
    cambiar(p, 'actividades=false')
    expect(p.locator('#at-situacion')).to_contain_text('bloqueado')
    assert p.evaluate('!semana.length')
    p.locator('#at-probar').tap()
    assert p.evaluate('peticiones === 3 && !pruebas')
    cambiar(p, 'actividades=true')
    expect(p.locator('#at-prueba-estado')).to_contain_text('publicó')
    assert p.evaluate('pruebas === 1 && semana.length')
    p.locator('#at-avisos').tap()
    assert p.evaluate('!semana.length')
    p.locator('#at-permiso').tap()
    assert p.evaluate('peticiones === 3 && semana.length')
    assert not errores, errores
    p.close()


def borradores(browser):
    p, errores = movil(browser, 390)
    p.locator('#at-volver').tap()
    p.locator('#av-texto').fill('Preparar la reunión')
    p.locator('#av-programar').tap()
    assert p.evaluate('peticiones === 1')
    cambiar(p, 'permiso=false')
    expect(p.locator('#av-personal-estado')).to_contain_text('Sin permiso')
    expect(p.locator('#av-texto')).to_have_value('Preparar la reunión')
    p.locator('#av-programar').tap()
    cambiar(p, 'permiso=true')
    expect(p.locator('#av-personal-estado')).to_contain_text('Aviso programado')
    assert p.evaluate("Object.keys(avisos).filter(k=>k.startsWith('agenda|personal-')).length === 1")
    cambiar(p, 'permiso=false')
    p.locator('#av-ajustes').tap()
    p.locator('#av-max').select_option('8')
    cambiar(p, 'permiso=false')
    expect(p.locator('#av-max')).to_have_value('8')
    p.locator('#av-on').tap()
    cambiar(p, 'permiso=true')
    expect(p.locator('#av-err')).to_contain_text('activados')
    expect(p.locator('#av-max')).to_have_value('8')
    assert not errores, errores
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw, pw.chromium.launch(executable_path=which('chromium')) as browser:
        for ancho in (320, 390):
            comprobar(browser, ancho)
            print(ancho, 'px · permiso, reintento, prueba de canal y WhatsApp')
        borradores(browser)
        print('El permiso conserva el recordatorio y los ajustes, sin pedir un segundo toque.')
