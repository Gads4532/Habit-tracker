"""La actividad en curso acompaña a la persona sin marcar la agenda por ella."""
import re
from pathlib import Path
from shutil import which

from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
AGENDA = 'https://app.test/?v=agenda'
ANDROID = 'https://app.test/?interfaz=2.58.0'
ACTUAL = 'Repasar <guía> de Cálculo II'
SIGUIENTE = 'Preparar la exposición'


def probar(browser, ancho):
    movil = ancho < 600
    p = browser.new_page(viewport={'width': ancho, 'height': 844},
                         is_mobile=movil, has_touch=movil,
                         color_scheme='dark' if ancho == 320 else 'light',
                         timezone_id='America/Caracas', service_workers='block')
    p.set_default_timeout(8000)
    errores = []
    p.on('pageerror', lambda e: errores.append(e.stack))
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url in [AGENDA, ANDROID] else r.fulfill(json={}))
    p.add_init_script("localStorage.setItem('habit-solo-local','1')")
    p.clock.set_fixed_time('2026-12-11T10:15:00-04:00')
    p.goto(AGENDA)
    p.evaluate("""([actual, siguiente]) => {
      Object.assign(state.enfoque.agendaHoy, {
        fecha:today(), organizado:Date.now(), completa:false, ocultos:['sueno:bajar'],
        items:[
          {id:'sin',tipo:'libre',t:'Sin hora',h:'',min:20},
          {id:'pasado',tipo:'libre',t:'Aún pendiente',h:'09:45',min:20},
          {id:'hecho',tipo:'libre',t:'Ya terminado',h:'10:00',min:90,hecho:true},
          {id:'repaso',tipo:'libre',t:actual,h:'10:05',min:35},
          {id:'expo',tipo:'libre',t:siguiente,h:'11:00',min:30}
        ]
      });
      save();
    }""", [ACTUAL, SIGUIENTE])
    panel = p.locator('#seg-entrada')
    titulo = panel.locator('#seg-actividad')

    def pulsar(boton):
        boton.tap() if movil else boton.click()

    def accion(nombre):
        return panel.locator(f'[data-entrada="{nombre}"]')

    def visible(nombre):
        expect(panel).to_be_in_viewport(ratio=1)
        expect(titulo).to_contain_text(nombre)
        expect(titulo).to_be_in_viewport()
        assert titulo.evaluate('e => parseFloat(getComputedStyle(e).fontSize) >= 20')
        assert panel.evaluate('e => e.scrollWidth <= e.clientWidth+1')
        assert p.evaluate('document.documentElement.scrollWidth <= innerWidth+1')

    def respuestas():
        return p.evaluate("""() => Object.values(state.enfoque.seguimiento?.registros || {})
          .filter(x=>x.dia===today() && !x.anulado).map(x=>[x.estado,x.h])""")

    def volver(hora):
        # La pestaña estaba en segundo plano al cambiar el intervalo.
        p.evaluate("""() => {
          Object.defineProperty(document,'hidden',{configurable:true,value:true});
          Object.defineProperty(document,'visibilityState',{configurable:true,value:'hidden'});
          document.dispatchEvent(new Event('visibilitychange'));
        }""")
        p.clock.set_fixed_time('2026-12-11T'+hora+':00-04:00')
        p.evaluate("""() => {
          delete document.hidden; delete document.visibilityState;
          document.dispatchEvent(new Event('visibilitychange'));
        }""")

    p.goto(ANDROID)
    visible(ACTUAL)
    expect(panel).to_contain_text(re.compile('¿Estás haciendo', re.I))
    expect(panel).to_contain_text('10:05 AM')
    expect(panel).to_contain_text('10:40 AM')
    expect(accion('si')).to_be_visible()
    expect(accion('no')).to_be_visible()
    expect(panel.get_by_role('button', name=re.compile('cerrar|ocultar|descartar', re.I))).to_have_count(0)
    assert not respuestas()
    p.keyboard.press('Escape')
    visible(ACTUAL)
    pulsar(accion('si'))
    assert respuestas() == [['curso', '10:05']]
    assert not p.evaluate("state.enfoque.agendaHoy.items.find(x=>x.id==='repaso').hecho")
    visible(ACTUAL)
    for vista in ['inicio', 'apartados']:
        pulsar(p.locator(f'[data-tdn={vista}]'))
        expect(p.locator('#view-'+vista)).to_be_visible()
        visible(ACTUAL)
    p.locator('#contenido-app').evaluate('e=>e.scrollTop=e.scrollHeight')
    visible(ACTUAL)
    p.goto(AGENDA)
    visible(ACTUAL)
    expect(accion('si')).to_be_hidden()
    assert respuestas() == [['curso', '10:05']]
    expect(p.locator('#ag-tablero-hoy [data-id=repaso]')).to_be_visible()

    # El fin es exclusivo y no se sustituye la actividad por la siguiente antes de hora.
    volver('10:40')
    expect(panel).to_be_hidden()
    volver('11:02')
    visible(SIGUIENTE)
    pulsar(accion('no'))
    expect(accion('iniciar')).to_be_visible()
    pulsar(accion('mover'))
    expect(p.locator('#sheet-body h2').first).to_have_text(SIGUIENTE)
    p.keyboard.press('Escape')
    expect(p.locator('#sheet')).to_be_hidden()
    visible(SIGUIENTE)
    if not accion('iniciar').is_visible():
        pulsar(accion('no'))
    pulsar(accion('iniciar'))
    assert p.evaluate("window.temp.estado()?.id") == 'expo'
    assert not p.evaluate("state.enfoque.agendaHoy.items.find(x=>x.id==='expo').hecho")
    expect(accion('iniciar')).to_be_hidden()
    visible(SIGUIENTE)
    # La actividad diaria también aparece al entrar por Inicio. No requiere abrir Agenda.
    p.evaluate('''() => {
      window.temp.dejar();
      state.enfoque.constantes = kcNorm([{id:'desarrollo', t:'Trabajar en la app',
        dias:[], h:'19:00', min:30, cat:'proyecto', desde:today(), hechos:{},
        creado:Date.now(), mod:Date.now()}]);
      save();
    }''')
    volver('18:59')
    expect(panel).to_be_hidden()
    p.goto(ANDROID)
    volver('19:00')
    visible('Trabajar en la app')
    expect(panel).to_contain_text('7:30 PM')
    pulsar(accion('no'))
    pulsar(accion('iniciar'))
    assert p.evaluate('''() => {
      const bloques=state.enfoque.agendaHoy.items.filter(x=>x.ref==='desarrollo');
      return bloques.length===1 && window.temp.estado()?.id===bloques[0].id;
    }''')
    volver('19:30')
    expect(panel).to_be_hidden()
    assert not errores, errores
    print(ancho, 'Actividad visible, confirmación, cambio de hora, reprogramar e iniciar')
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw, pw.chromium.launch(executable_path=which('chromium')) as browser:
        for ancho in [320, 390, 1280]:
            probar(browser, ancho)
