"""Edición desde Agenda y Calendario sin cambiar la vista ni duplicar filas."""
from pathlib import Path
from shutil import which
from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
APP = 'https://app.test/?v='


def probar(browser, ancho):
    p = browser.new_page(viewport={'width': ancho, 'height': 820}, service_workers='block',
                         timezone_id='America/Caracas', has_touch=ancho < 600, is_mobile=ancho < 600)
    errores = []
    p.on('pageerror', lambda e: errores.append(e.stack))
    p.add_init_script("localStorage.setItem('habit-solo-local','1')")
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.resource_type == 'document' else r.fulfill(json={}))
    p.set_default_timeout(6000)
    p.clock.set_fixed_time('2026-12-28T13:30:00-04:00')
    p.goto(APP+'agenda')
    js, q = p.evaluate, p.locator
    js("""()=>{
        const e=state.enfoque;
        Object.assign(e.agendaHoy,{organizado:Date.now(),ocultos:['sueno:bajar'],items:[
          {id:'x',t:'Lectura',tipo:'libre',h:'16:00',min:20},
          {id:'z',t:'Hecha',tipo:'libre',h:'15:10',min:45,hecho:true}]});
        e.agendaPlanes['2026-12-29']={fecha:'2026-12-29',organizado:Date.now(),items:[
          {id:'y',t:'Taller',tipo:'libre',h:'14:30',min:20}]};
        save();
    }""")
    p.reload()
    form = q('#sv-editor')
    assert not js("agEdicionRapida('z')")
    assert js("agEdicionRapida('x',today(),()=>{window.masPrueba=true})")
    expect(form.locator('[type=submit]')).to_be_disabled()
    assert form.evaluate("el=>el.scrollWidth<=el.clientWidth+1")
    form.locator('[data-sv-mas]').click()
    assert js('window.masPrueba')
    form.locator('[data-sv-cerrar]').click()
    q('#view-agenda [data-exp=x]').click()
    form.locator('[name=titulo]').fill('Leer en casa')
    lugar = form.locator('[data-lg]')
    lugar.locator('summary').click()
    lugar.locator('input').fill('Patio de prueba')
    lugar.locator('input').press('Enter')
    expect(lugar.locator('summary')).to_contain_text('Patio de prueba')
    expect(form.locator('[name=titulo]')).to_have_value('Leer en casa')
    assert js("state.enfoque.agendaHoy.items.find(x=>x.id==='x').t==='Lectura'")
    form.locator('[name=inicio]').fill('17:00')
    form.locator('[name=minutos]').fill('35')
    form.locator('[type=submit]').click()
    expect(form).not_to_be_visible()
    assert js("[view,state.enfoque.agendaHoy.items.find(it=>it.id==='x').t,state.enfoque.agendaHoy.items.find(it=>it.id==='x').min,state.enfoque.agendaHoy.items.find(it=>it.id==='x').h]") == ['agenda','Leer en casa',35,'17:00']
    q('[data-agc-vista=cal]').click()
    q('#view-agenda .agc-x[data-open=x]').click()
    form.locator('[data-sv-masdia]').click()
    form.locator('[name=titulo]').fill('Taller')
    expect(form.locator('[type=submit]')).to_be_disabled()
    form.locator('[name=titulo]').fill('Leer en casa')
    form.locator('[type=submit]').click()
    expect(form).not_to_be_visible()
    assert js("[view,agCal.vista(),!!state.enfoque.agendaHoy.items.find(it=>it.id==='x')]") == ['agenda','cal',False]
    p.goto(APP+'caldia')
    assert js("""()=>{
       const d='2026-12-29', xs=state.enfoque.agendaPlanes[d].items.filter(x=>x.t==='Leer en casa');
       return xs.length===1 && agEdicionRapida(xs[0].id,d);
    }""")
    form.locator('[name=fecha]').fill('2026-12-28')
    form.locator('[type=submit]').click()
    expect(form).not_to_be_visible()
    assert js('view') == 'caldia'
    expect(q('.cd-nav')).to_be_visible()
    p.goto(APP+'agenda')
    assert js("""[state.enfoque.agendaHoy,state.enfoque.agendaPlanes['2026-12-29']].map(plan=>plan.items.filter(x=>x.t==='Leer en casa').length)""") == [1,0]
    assert not errores, errores
    print(ancho, 'Editar, mover, evitar duplicados, regresar y conservar la vista', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which('chromium'))
        try:
            for ancho in [320, 1280]:
                probar(browser, ancho)
        finally:
            browser.close()
