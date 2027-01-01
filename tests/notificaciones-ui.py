"""Avisos locales en primer plano, preferencias y puente de Android sin enviar avisos reales."""
from pathlib import Path
from shutil import which
from playwright.sync_api import expect, sync_playwright

URL = 'https://app.test/?v=agenda'
HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()


def abrir(browser, ancho, android=False):
    opciones = {'user_agent': 'OrgPersonalAndroid/1.0'} if android else {}
    p = browser.new_page(viewport={'width': ancho, 'height': 780}, timezone_id='America/Caracas',
                         is_mobile=ancho < 600, has_touch=ancho < 600, service_workers='block', **opciones)
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url == URL else r.fulfill(json={}))
    if android:
        p.add_init_script("""window.avisos = {}; window.OrgAndroid = {
          avisosPermitidos: () => true, canalSuenoPermitido: () => true,
          programarAviso: (k, at, t, body) => avisos[k] = {at, t, body},
          cancelarAviso: k => delete avisos[k]
        }""")
    p.clock.install(time='2026-12-10T13:59:30Z')
    p.goto(URL)
    p.evaluate("""() => {
      const a = state.enfoque.agendaHoy;
      a.ocultos = ['sueno:bajar'];
      a.items = ['10:00', '10:10', '09:30', ''].map((h,i) => ({
        id:'a'+i, tipo:'libre', t:['Leer <guía>', 'Repasar', 'Hecha', 'Sin hora'][i],
        h, min:20, hecho:i===2, ref:''
      }));
      state.habits = ['Silenciado','Justificado','Música'].map((nombre,i) => ({
        nombre, id:'h'+i, sinAviso:!i, modo:'check', meta:1, orden:i, dias:[0,1,2,3,4,5,6],
        horas:['08:30'], creado:'2026-12-01', beneficios:[], contras:[]
      }));
      state.log.h1 = {[today()]:'just'};
      a.items.push({id:'m',tipo:'habito',ref:'h2',h:'16:00',t:'Música',horaHoy:1,hf:'08:30',min:10});
      state.enfoque.consistencias = [{id:'c',tipo:'antes',t:'Terminar la lectura',hora:'10:30',
        dias:[0,1,2,3,4,5,6],aviso:true,creado:today()}];
      save();
    }""")
    p.reload()
    return p, errores


def comprobar_campana(p, pendientes=False):
    boton = p.locator('#av-campana')
    expect(boton).to_be_visible()
    expect(boton).to_have_accessible_name('Ver notificaciones, hay avisos sin leer' if pendientes else 'Ver notificaciones')
    expect(boton).to_have_text('')
    expect(p.locator('#av-cuenta')).to_have_count(0)


def abrir_historial(p):
    p.locator('#av-campana').click()
    expect(p.locator('#av-personal')).to_be_visible()
    expect(p.locator('#sheet-body h2').first).to_have_text('Notificaciones')
    expect(p.locator('#av-lista')).to_be_hidden()
    p.locator('#av-historial').click()
    expect(p.locator('#sheet-body h2').first).to_have_text('Avisos de hoy')
    expect(p.locator('#av-lista')).to_be_visible()


def comprobar(browser, ancho):
    p, errores = abrir(browser, ancho)
    p.set_default_timeout(5000)
    campana = p.locator('#av-campana')
    lista, banda = p.locator('#av-lista'), p.locator('#av-banda')
    expect(campana).to_be_in_viewport(ratio=1)
    comprobar_campana(p)
    abrir_historial(p)
    filas = lista.locator('.av-fila')
    expect(filas).to_have_count(4)
    expect(filas.first).to_contain_text('Leer <guía>')
    expect(filas.last).to_contain_text('4:00 PM')
    expect(filas.nth(2)).to_contain_text('Terminar la lectura')
    assert lista.evaluate('el => el.scrollWidth <= el.clientWidth + 1')
    p.locator('#av-prueba').click()
    expect(banda).to_contain_text('Aviso de prueba')
    p.locator('#av-cerrar').click()
    p.clock.fast_forward(31000)
    # La actividad en curso reemplaza la copia flotante, sin leer el aviso.
    expect(p.locator('#seg-actividad')).to_have_text('Leer <guía>')
    expect(banda).to_be_hidden()
    comprobar_campana(p, pendientes=True)
    p.reload()
    comprobar_campana(p, pendientes=True)
    expect(banda).to_be_hidden()
    abrir_historial(p)
    expect(lista.locator('[data-nueva]')).to_have_count(1)
    lista.locator('[data-nueva]').click()
    expect(p.locator('#sheet-body h2').first).to_contain_text('Leer <guía>')
    p.keyboard.press('Escape')
    p.reload()
    comprobar_campana(p)
    campana.click()
    p.locator('#av-ajustes').click()
    p.locator('#av-antes').select_option('5')
    p.locator('#av-ok').click()
    p.reload()
    p.clock.fast_forward(5 * 60000)
    expect(banda).to_contain_text('Repasar')
    # Al mover la actividad deja de estar pendiente la alerta anterior.
    p.evaluate("""() => {
      const a=state.enfoque.agendaHoy.items.find(it => it.id==='a1');
      a.h='10:15'; save();
    }""")
    comprobar_campana(p)
    expect(banda).to_be_hidden()
    p.clock.fast_forward(5 * 60000)
    expect(banda).to_contain_text('Repasar')
    expect(banda).to_contain_text('10:15 AM')
    p.locator('#av-ver').click()
    expect(p.locator('#sheet-body h2').first).to_have_text('Repasar')
    p.keyboard.press('Escape')
    # La meta con aviso propio recuerda 15 minutos antes, incluso si la agenda usa 5.
    p.clock.fast_forward(5 * 60000)
    expect(banda).to_contain_text('Terminar la lectura')
    p.locator('#av-cerrar').click()
    abrir_historial(p)
    p.locator('#av-leer').click()
    comprobar_campana(p)
    expect(lista.locator('[data-nueva]')).to_have_count(0)
    p.locator('#av-config').click()
    p.locator('#av-app').uncheck()
    p.locator('#av-ok').click()
    p.evaluate("""() => { state.enfoque.agendaHoy.items[0].h='10:25'; save(); }""")
    p.clock.fast_forward(5 * 60000)
    p.reload()
    comprobar_campana(p)
    expect(banda).to_be_hidden()
    campana.click()
    p.locator('#av-ajustes').click()
    expect(p.locator('#av-app')).not_to_be_checked()
    p.locator('#av-app').check()
    p.locator('#av-ok').click()
    comprobar_campana(p, pendientes=True)
    p.evaluate("""() => {
      const items=state.enfoque.agendaHoy.items;
      items.find(it=>it.id==='a0').hecho=true;
      items.find(it=>it.id==='a1').h='10:30';
      state.enfoque.enfoqueHasta=Date.now()+10*60000; save();
    }""")
    comprobar_campana(p)
    p.clock.fast_forward(5 * 60000)
    comprobar_campana(p, pendientes=True)
    expect(banda).to_be_hidden()
    assert not errores, errores
    print(ancho, 'avisos, edición de hora, metas, lectura, preferencias y silencio', flush=True)
    p.close()


def comprobar_android(browser):
    p, errores = abrir(browser, 390, True)
    p.locator('#av-campana').tap()
    p.locator('#av-ajustes').tap()
    p.locator('#av-test').tap()
    assert p.evaluate("!!avisos['agenda|prueba']")
    p.locator('#av-agenda-nativa').check()
    p.locator('#av-ok').tap()
    assert p.evaluate("Object.values(avisos).some(x => x.body==='Leer <guía>')")
    assert p.evaluate("Object.values(avisos).some(x => x.body==='Terminar la lectura' && x.at===Date.parse('2026-12-10T14:15:00Z'))")
    assert p.evaluate("!Object.values(avisos).some(x => x.body==='Silenciado')")
    p.evaluate("state.habits[2].horas.push('19:00'); save()")
    p.wait_for_function("() => Object.values(avisos).filter(x=>x.body==='Música').length===2")
    p.evaluate("state.enfoque.agendaHoy.items.find(it => it.id==='m').h='19:00'; save()")
    p.wait_for_function("() => Object.values(avisos).filter(x=>x.body==='Música').length===1")
    p.evaluate("state.log.h2 = {[today()]:'full'}; save()")
    p.wait_for_function("() => !Object.values(avisos).some(x=>x.body==='Música')")
    p.clock.fast_forward(31000)
    comprobar_campana(p, pendientes=True)
    expect(p.locator('#av-banda')).to_be_hidden()
    p.evaluate("window.opTempAccion('ver', 'agenda|' + today() + '|a0')")
    comprobar_campana(p)
    assert not errores, errores
    print('Android simulado, prueba del teléfono y aviso sin duplicar', flush=True)
    p.close()


def comprobar_push(browser):
    p, errores = abrir(browser, 390)
    p.evaluate("""() => {
      state.enfoque.agendaHoy.items.find(it => it.id==='a0').hecho = true;
      state.habits[2].horas.push('15:00');
      state.enfoque.agendaHoy.items.find(it => it.id==='m').h = '10:00';
      save();
    }""")
    p.clock.fast_forward(31000)
    expect(p.locator('#seg-actividad')).to_have_text('Música')
    expect(p.locator('#av-banda')).to_be_hidden()
    p.evaluate("window.avAbierto('?n=h-h2&previsto=' + Date.now(), true)")
    comprobar_campana(p)
    expect(p.locator('#av-banda')).to_be_hidden()
    abrir_historial(p)
    horas = p.locator('.av-fila').filter(has_text='Música')
    expect(horas).to_have_count(2)
    expect(horas.first).to_contain_text('3:00 PM')
    expect(horas.last).to_contain_text('10:00 AM')
    p.locator('#av-config').click()
    p.locator('#av-on').click()
    expect(p.locator('#av-err')).not_to_be_empty()
    expect(p.locator('#av-app')).to_be_checked()
    p.locator('#av-probar-app').click()
    expect(p.locator('#av-banda')).to_contain_text('Aviso de prueba')
    p.locator('#av-cerrar').click()
    # La campana puede adelantarse a la apertura del nuevo día, sin aplicar el plan.
    p.evaluate("""() => {
      const e = state.enfoque;
      e.agendaHoy.organizado = 0;
      e.agendaPlan = {fecha:today(), organizado:0, movidos:1, items:[
        {id:'lectura-movida', tipo:'libre', t:'Leer una página', h:'11:15', min:10},
        {id:'otra-musica', tipo:'habito', ref:'h2', t:'Música', h:'12:00', min:10}
      ]};
      window.avActualizarLuego();
    }""")
    p.clock.fast_forward(150)
    abrir_historial(p)
    expect(p.locator('#av-lista .av-fila').filter(has_text='Leer una página')).to_have_count(1)
    expect(p.locator('#av-lista .av-fila').filter(has_text='Música')).to_have_count(2)
    assert p.evaluate("""state.enfoque.agendaPlan?.movidos === 1 &&
      !state.enfoque.agendaHoy.items.some(it => it.id === 'lectura-movida')""")
    assert not errores, errores
    print('Push simulado, lectura de una sola cita y prueba sin cuenta', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which('chromium'))
        try:
            for ancho in [320, 1280]:
                comprobar(browser, ancho)
            comprobar_android(browser)
            comprobar_push(browser)
        finally:
            browser.close()
