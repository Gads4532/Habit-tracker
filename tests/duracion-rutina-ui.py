"""Editar los minutos del paso habitual conserva la meta y las excepciones."""
from pathlib import Path
from shutil import which

from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
APP = 'https://app.test/?v=agenda'


def probar(browser, ancho):
    movil = ancho < 600
    p = browser.new_page(viewport={'width': ancho, 'height': 820}, timezone_id='America/Caracas',
                         is_mobile=movil, has_touch=movil, service_workers='block')
    errores = []
    p.set_default_timeout(6000)
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.add_init_script("localStorage.setItem('habit-solo-local','1')")
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.resource_type == 'document' else r.fulfill(json={}))
    p.clock.set_fixed_time('2026-12-10T06:00:00-04:00')
    p.goto(APP)
    q, js = p.locator, p.evaluate
    js("""() => {
      state.habits = [
        {id:'r',rutina:true,nombre:'Rutina de prueba',intervaloHabitual:{h:'07:00',min:10}},
        {id:'a',nombre:'Practicar',padre:'r',orden:0,min:10,modo:'veces',meta:1,dias:[0,1,2,3,4,5,6],
         horas:['07:00','16:00'],duracionesHora:{'07:00':10,'16:00':7},creado:today(),beneficios:[],contras:[]}
      ];
      const e=state.enfoque;
      Object.assign(e.agendaHoy,{organizado:Date.now(),items:[],ocultos:['sueno:bajar']});
      e.agendaPlanes['2026-12-11']={fecha:'2026-12-11',organizado:Date.now(),items:[
          {id:'x',tipo:'habito',ref:'a',t:'Practicar',h:'09:00',hf:'07:00',horaHoy:1,min:25,minMan:1}]};
      save();
    }""")
    p.reload()

    def pulsar(el):
        el.tap() if movil else el.click()

    def abrir():
        assert js("agEdicionRapida(state.enfoque.agendaHoy.items.find(it=>it.ref==='a').id,today(),()=>{})")

    def comprobar(n):
        actual = js("""() => {
          const e=state.enfoque,h=state.habits.find(h=>h.id==='a');
          const it=e.agendaHoy.items.find(it=>it.ref==='a');
          const otro=e.agendaPlanes['2026-12-11'].items.find(it=>it.ref==='a');
          return [it.h,it.min,h.min,h.meta,h.horas,h.duracionesHora,
            state.habits.find(h=>h.id==='r').intervaloHabitual,otro.h,otro.min,!!state.log.a?.[today()]];
        }""")
        assert actual == ['07:00',n,n,1,['07:00','16:00'],{'07:00':n,'16:00':7},
                          {'h':'07:00','min':n},'09:00',25,False], actual

    editor=q('#rut-dia-form')
    minutos=q('#rut-dia-min-0')
    rapido=q('#sv-editor')
    abrir()
    rapido.locator('[name=minutos]').fill('8')
    boton=rapido.locator('[data-sv-habitual]')
    expect(boton).to_contain_text('10 min')
    pulsar(boton)
    expect(editor.locator('[data-rut-ambito=general]')).to_have_attribute('aria-pressed','true')
    expect(minutos).to_be_visible()
    pulsar(q('#rut-dia-cancelar'))
    expect(rapido.locator('[name=minutos]')).to_have_value('8')
    comprobar(10)
    pulsar(boton)
    minutos.fill('15')
    expect(editor.locator('#rut-dia-fin')).to_have_value('07:15')
    assert editor.evaluate('e=>e.scrollWidth<=e.clientWidth+1')
    pulsar(q('#rut-dia-guardar'))
    expect(editor).to_be_hidden()
    p.reload()
    comprobar(15)
    abrir()
    expect(boton).to_contain_text('15 min')
    p.goto('https://app.test/?v=hoy')
    pulsar(q('#list .title[data-act=toggle][data-id=r]'))
    empezar = q('#list .hb-rut-go')
    expect(empezar).to_be_visible()
    assert empezar.evaluate("""b => {
      const estilo = getComputedStyle(b), contenedor = getComputedStyle(b.parentElement);
      return parseFloat(estilo.paddingBlockStart)>=12 && parseFloat(estilo.gap)>=8 &&
        parseFloat(contenedor.marginBlockEnd)>=12 && b.scrollWidth<=b.clientWidth && b.scrollHeight<=b.clientHeight;
    }""")
    pulsar(q('[data-hb-rut-duracion=r]'))
    expect(minutos).to_have_value('15')
    minutos.fill('5')
    expect(editor.locator('#rut-dia-fin')).to_have_value('07:05')
    pulsar(q('#rut-dia-guardar'))
    expect(editor).to_be_hidden()
    p.goto(APP)
    comprobar(5)
    assert not errores, errores
    print(ancho, 'Duración habitual, borrador, recarga y excepción por fecha', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw, pw.chromium.launch(executable_path=which('chromium')) as browser:
        for ancho in [320,1280]:
            probar(browser,ancho)
