"""Permisos y ajustes de la campana de Android simulados sin conexión."""
from pathlib import Path
from runpy import run_path
from shutil import which

from playwright.sync_api import expect, sync_playwright


widgets = run_path(str(Path(__file__).with_name('mis-widgets-ui.py')))


def conectar(p):
    widgets['conectar'](p)
    p.evaluate("""() => {
      window.semana = [];
      window.actividades = window.panel = false;
      Object.assign(OrgAndroid, {
        versionInstalada:()=>'1.0.55',
        canalActividadPermitido:()=>actividades,
        canalAgendaPermitido:()=>panel,
        programarAgenda:json=>{ window.semana=JSON.parse(json); return true; },
        avisosAgendaPendientes:()=>semana.length
      });
      window.opActualizarAvisos();
    }""")


def preparar(p):
    p.clock.set_fixed_time('2026-09-10T07:00:00-04:00')
    p.evaluate("""() => {
      document.querySelector('[data-view=estudio]').click();
      const r=est.crear({materiaNombre:'Álgebra',nombre:'Práctica',fecha:'2026-09-13',
        metaTipo:'ambas',metaEj:15,minEjSesion:5,meta:{min:120},
        fechas:{'2026-09-13':{min:0}},temas:[{t:'Repaso'}],
        config:{horaPref:'09:15',ejDia:5,unidadEj:'ejercicios',minDia:40,bloqueMin:40,
          vispera:'normal',repasos:false}});
      est.abrir(r.id);
    }""")
    p.locator('#eu-medalla').click()
    p.locator('#med-fin').click()
    p.evaluate("""() => {
      state.tareas.items.push({id:'informe',titulo:'Enviar informe',fecha:today(),
        hora:'14:15',min:25,lista:'inbox',hecha:false});
      state.enfoque.avisosEstudio={on:true,panel:true,desconexion:true,mod:Date.now()};
      save(); renderAll(); window.opActualizarAvisos();
      document.querySelector('[data-view=agenda]').click();
    }""")


def probar(browser):
    p, errores = widgets['agenda']['abrir'](browser, 320, permiso=False)
    conectar(p)
    preparar(p)
    p.locator('#av-campana').tap()
    expect(p.locator('#at-estudio-on')).to_be_checked()
    expect(p.locator('#at-permiso')).to_be_hidden()
    assert p.evaluate('peticiones===0 && !acciones.length')
    p.locator('#at-estudio-permiso').tap()
    assert p.evaluate('peticiones===1 && canalSolicitado===false')
    p.evaluate('permiso=true;opActualizarAvisos()')
    expect(p.locator('#at-estudio-permiso')).to_contain_text('Actividades')
    p.locator('#at-estudio-permiso').tap()
    assert p.evaluate('peticiones===2 && canalSolicitado===false')
    p.evaluate('actividades=true;opActualizarAvisos()')
    expect(p.locator('#at-estudio-estado')).to_contain_text('3 avisos en los próximos 14 días.')
    expect(p.locator('#at-estudio-estado')).to_contain_text('9:15')
    expect(p.locator('#at-permiso')).to_contain_text('resumen')
    p.locator('#at-permiso').tap()
    assert p.evaluate('peticiones===3 && canalSolicitado===true')
    p.evaluate('panel=true;opActualizarAvisos()')
    assert p.evaluate("semana.length===3 && semana.every(a=>a.texto.includes('Álgebra'))")
    assert p.evaluate('!acciones.length && leerAgenda().avisoDesconexion && leerAgenda().panel')
    widgets['comprobar_ancho'](p)
    p.locator('#at-estudio-flotante').tap()
    assert p.evaluate('acciones') == ['activar']
    p.evaluate("flotante='activo';opEstadoInicio()")
    expect(p.locator('#at-estudio-flotante')).to_be_hidden()
    p.locator('#at-estudio-on').tap()
    assert p.evaluate('!semana.length && state.enfoque.avisosEstudio.mod>Date.now()')
    # Un aviso general posterior no debe reactivar el estudio que se silenció.
    p.locator('#at-permiso').tap()
    assert p.evaluate("semana.length===1 && semana[0].texto.includes('Enviar informe')")
    p.locator('#at-avisos').tap()
    p.locator('#at-visual').tap()
    p.locator('#at-visible').tap()
    assert p.evaluate('!leerAgenda().avisoDesconexion && !leerAgenda().panel')
    p.reload()
    conectar(p)
    p.evaluate('permiso=actividades=panel=true;opActualizarAvisos()')
    p.locator('#av-campana').tap()
    for control in ['at-visual', 'at-visible', 'at-estudio-on']:
        expect(p.locator('#' + control)).not_to_be_checked()
    p.locator('#at-estudio-on').tap()
    assert p.evaluate('semana.length===3 && !leerAgenda().avisoDesconexion && !leerAgenda().panel')
    assert not errores, errores
    print('Estudio, canales, barra flotante y preferencias independientes al volver a abrir la app')
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        with pw.chromium.launch(executable_path=which('chromium')) as browser:
            probar(browser)
