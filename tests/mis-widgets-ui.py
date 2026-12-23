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


def conectar_continuos(p):
    conectar(p)
    p.evaluate('''() => {
      Object.assign(window, {visibles:true, continua:false, canal:false});
      inicio.widgetsColocados = 0;
      Object.assign(OrgAndroid, {
        versionInstalada:()=>'1.0.37',
        widgetsInicioVisibles:()=>visibles, flotanteContinua:()=>continua,
        agendaFlotanteContinua:on=>acciones.push(on?'activar24':'quitar24'),
        canalFlotantePermitido:()=>canal,
        activarAvisosFlotante:()=>acciones.push('notificar'),
        desactivarWidgets:()=>acciones.push('desactivar'),
        reactivarWidgets:()=>acciones.push('reactivar')
      });
      opActualizarAvisos();
    }''')


def comprobar_continuos(browser, ancho):
    p, errores = agenda['abrir'](browser, ancho, permiso=False)
    conectar_continuos(p)
    agenda['preparar'](p)
    p.locator('#av-campana').tap()
    barra = p.locator('#mw-barra24')
    todos = p.locator('#mw-todos')
    aviso = p.locator('#mw-aviso24')
    detalle = p.locator('#mw-detalle')
    expect(barra).to_be_in_viewport(ratio=1)
    expect(barra).to_have_text('Activar barra 24/7')
    expect(todos).to_be_hidden()
    expect(aviso).to_be_hidden()
    assert p.evaluate('!peticiones && !acciones.length && !leerAgenda().widgets.length')

    # Solo se considera activa tras la confirmación y el permiso nativos.
    barra.tap()
    assert p.evaluate('acciones') == ['activar24']
    p.evaluate("opEstadoInicio()")
    expect(barra).to_have_text('Activar barra 24/7')
    p.evaluate("continua = true; flotante = 'activo'; opEstadoInicio()")
    expect(todos).to_have_accessible_name('Desactivar widgets')
    expect(todos).to_be_in_viewport(ratio=1)
    expect(aviso).to_be_visible()
    expect(barra).to_be_hidden()
    aviso.tap()
    assert p.evaluate('acciones') == ['activar24', 'notificar']
    assert p.evaluate('!peticiones')
    p.evaluate('permiso = true; opActualizarAvisos()')
    expect(aviso).to_be_visible()  # El canal sigue desactivado.
    p.evaluate('canal = true; opActualizarAvisos()')
    expect(aviso).to_be_hidden()
    expect(detalle).to_contain_text('notificación activas')
    expect(p.locator('#at-avisos')).not_to_be_checked()

    p.locator('[data-at-vista=sueno]').tap()
    expect(todos).to_be_hidden()
    p.locator('[data-at-vista=widgets]').tap()
    expect(todos).to_be_visible()
    expect(p.locator('#at-flotante')).to_be_hidden()
    p.locator('#at-elegir-widgets').tap()
    expect(p.locator('#mw-flotante')).to_be_hidden()
    p.locator('[data-mw-tipo=agenda]').tap()
    p.locator('[data-mw-tipo=metas]').tap()
    p.evaluate('inicio.widgets = true; inicio.widgetsColocados = 2; opEstadoInicio()')
    expect(p.locator('#mw-fijar')).to_be_enabled()
    expect(barra).to_have_text('Quitar solo la barra')
    comprobar_ancho(p)
    todos.tap()
    assert p.evaluate('acciones.at(-1)') == 'desactivar'
    p.evaluate("visibles = false; continua = false; flotante = 'apagado'; opEstadoInicio()")
    expect(todos).to_have_accessible_name('Reactivar widgets')
    expect(aviso).to_be_hidden()
    expect(barra).to_be_hidden()
    expect(p.locator('#mw-fijar')).to_be_disabled()
    assert p.evaluate('leerAgenda().widgets') == ['agenda', 'metas']
    p.locator('[data-mw-tipo=sueno]').tap()
    expect(p.locator('#mw-fijar')).to_be_disabled()
    p.locator('#at-elegir-widgets').tap()
    expect(p.locator('#at-anadir')).to_be_hidden()
    p.locator('[data-at-vista=avisos]').tap()
    todos.tap()
    assert p.evaluate('acciones.at(-1)') == 'reactivar'
    p.evaluate("visibles = true; continua = true; flotante = 'activo'; opEstadoInicio()")
    assert p.evaluate('leerAgenda().widgets') == ['agenda', 'metas', 'sueno']
    expect(todos).to_have_accessible_name('Desactivar widgets')
    p.locator('[data-at-vista=widgets]').tap()
    expect(p.locator('#at-anadir')).to_be_visible()

    # Revocación externa del permiso y posterior apagado de solo la barra.
    p.evaluate("flotante = 'permiso'; opEstadoInicio()")
    expect(detalle).to_contain_text('interrumpida')
    expect(barra).to_have_text('Activar barra 24/7')
    p.evaluate("flotante = 'activo'; opEstadoInicio()")
    barra.tap()
    assert p.evaluate('acciones.at(-1)') == 'quitar24'
    p.evaluate("continua = false; flotante = 'apagado'; opEstadoInicio()")
    expect(todos).to_be_visible()
    expect(barra).to_be_visible()
    p.evaluate("inicio.widgetsColocados = 0; opEstadoInicio()")
    expect(todos).to_be_hidden()
    p.evaluate("flotante = ''; opEstadoInicio()")
    expect(p.locator('#mw-control')).to_be_hidden()
    comprobar_ancho(p)
    assert not errores, errores
    p.close()


def comprobar_ancho(p):
    assert p.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
    assert p.locator('#at-panel, #mw-control, #mw-control button, #mw-hoy, button[data-mw-tipo]').evaluate_all(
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
            comprobar_continuos(browser, ancho)
            print(f'{ancho} px · barra 24/7, permisos de avisos y pausa con selección guardada')
            comprobar_widgets(browser, ancho)
            print(f'{ancho} px · selección, actividades, permisos, recarga y cambio de launcher')
