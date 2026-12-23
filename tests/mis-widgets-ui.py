"""Selección de widgets en un teléfono simulado, sin tráfico a Android ni a la nube."""
from pathlib import Path
from runpy import run_path
from shutil import which

from playwright.sync_api import expect, sync_playwright


agenda = run_path(str(Path(__file__).with_name('agenda-widget-ui.py')))


def conectar(p):
    p.evaluate("""() => {
      window.inicio = {minimalist:true, accesos:true, widgets:false,
        fijados:[], externos:0, misWidgets:false};
      window.acciones = [];
      window.flotante = 'permiso';
      Object.assign(OrgAndroid, {
        inicioTelefono:()=>JSON.stringify(inicio),
        verMisWidgets:()=>acciones.push('panel'),
        fijarMisWidgets:()=>{acciones.push('fijar');return true},
        anadirAcceso:id=>{acciones.push(id);return true},
        estadoFlotante:()=>flotante,
        agendaFlotante:activar=>acciones.push(activar?'activar':'quitar')
      });
      opActualizarAvisos();
    }""")


def comprobar_ancho(p):
    assert p.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
    assert p.locator('#at-panel, #mw-hoy, button[data-mw-tipo]').evaluate_all(
        'els=>els.every(e=>e.scrollWidth<=e.clientWidth+1)')


def comprobar_widgets(browser, ancho):
    p, errores = agenda['abrir'](browser, ancho, permiso=False)
    conectar(p)
    agenda['preparar'](p)
    p.locator('[data-ag-avisos]').tap()
    p.locator('[data-at-vista=widgets]').tap()
    p.locator('#at-elegir-widgets').tap()
    expect(p.locator('#mw-fijar')).to_be_hidden()
    expect(p.locator('#mw-flotante')).to_be_disabled()
    p.evaluate('inicio.externos = 1; opEstadoInicio()')
    expect(p.locator('#mw-flotante')).to_be_enabled()
    expect(p.locator('#mw-resumen')).to_contain_text('1 externo')
    p.evaluate('inicio.externos = 0; opEstadoInicio()')

    def tipo(nombre):
        return p.locator(f'button[data-mw-tipo="{nombre}"]')

    for nombre in ['agenda', 'habitos', 'tareas', 'estudio', 'metas', 'meditacion', 'sueno', 'pausa']:
        expect(tipo(nombre)).to_be_visible()
    for nombre in ['habitos', 'tareas', 'estudio']:
        tipo(nombre).tap()
    tipo('tareas').tap()
    assert p.evaluate('leerAgenda().widgets') == ['habitos', 'estudio']
    assert p.evaluate('!peticiones && !fijadas && !acciones.length')
    p.locator('#mw-hoy summary').tap()
    comprobar_ancho(p)
    actividad = p.locator('#mw-hoy label').filter(has_text='Dibujar').locator('input[type=checkbox]')
    actividad.check()
    p.wait_for_function("""() => leerAgenda().widgets.includes('elegidas') &&
        leerAgenda().dias[0].filas.some(f=>f.titulo.includes('Dibujar') && f.elegida)""")
    copia = p.evaluate('leerAgenda()')
    assert copia['widgets'] == ['habitos', 'estudio', 'elegidas']
    grupos = {f['titulo']: f.get('grupo') for f in copia['dias'][0]['filas']}
    for titulo, grupo in [('Preparar material', 'habitos'), ('Cerrar la lectura', 'metas'),
                          ('Repasar álgebra', 'estudio'), ('Enviar informe', 'tareas')]:
        assert any(titulo in t and g == grupo for t, g in grupos.items()), grupos
    assert sum(bool(f.get('elegida')) for dia in copia['dias'] for f in dia['filas']) == 1
    assert 'Detalle privado' not in p.evaluate('sessionStorage.agenda')
    assert p.evaluate('!peticiones && !acciones.length')
    p.locator('#mw-panel').tap()
    p.locator('#mw-inicio').tap()
    p.locator('#mw-flotante').tap()
    assert p.evaluate('acciones') == ['panel', 'widgets', 'activar']
    assert p.evaluate('!peticiones && !fijadas')
    p.evaluate("inicio.fijados.push('widgets'); flotante = 'activo'; opEstadoInicio()")
    expect(p.locator('#mw-inicio')).to_be_disabled()
    p.locator('#mw-flotante').tap()
    assert p.evaluate('acciones.at(-1)') == 'quitar'

    # El acceso de edición del widget vuelve a abrir la selección guardada.
    p.locator('#at-cerrar').tap()
    p.reload()
    conectar(p)
    p.evaluate('opAbrirMisWidgets()')
    expect(tipo('habitos')).to_be_visible()
    expect(tipo('habitos')).to_have_attribute('aria-pressed', 'true')
    expect(tipo('tareas')).to_have_attribute('aria-pressed', 'false')
    assert p.evaluate('leerAgenda().widgets') == copia['widgets']
    p.locator('#mw-hoy summary').tap()
    expect(actividad).to_be_checked()
    actividad.uncheck()
    p.wait_for_function('!leerAgenda().dias[0].filas.some(f=>f.elegida)')
    assert p.evaluate('leerAgenda().widgets') == ['habitos', 'estudio']
    comprobar_ancho(p)

    # Al cambiar de launcher se habilita el widget del sistema sin fijarlo solo.
    p.evaluate("""() => {
        Object.assign(inicio,{minimalist:false,widgets:true});
        opActualizarAvisos();
    }""")
    fijar = p.locator('#mw-fijar')
    expect(fijar).to_be_visible()
    assert p.evaluate('!acciones.length')
    fijar.tap()
    assert p.evaluate('acciones') == ['fijar']
    comprobar_ancho(p)

    # Las categorías permanecen, las actividades concretas corresponden solo a su fecha.
    actividad.check()
    p.clock.set_fixed_time('2027-01-01T09:00:00-04:00')
    p.reload()
    conectar(p)
    p.wait_for_function("leerAgenda()?.dias[0].fecha === '2027-01-01' && leerAgenda().widgets")
    assert p.evaluate('leerAgenda().widgets') == ['habitos', 'estudio']
    assert p.evaluate('!leerAgenda().dias[0].filas.some(f=>f.elegida)')
    assert not errores, errores
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw, pw.chromium.launch(executable_path=which('chromium')) as browser:
        for ancho in [320, 390]:
            comprobar_widgets(browser, ancho)
            print(f'{ancho} px · selección, actividades, permisos, recarga y cambio de launcher')
