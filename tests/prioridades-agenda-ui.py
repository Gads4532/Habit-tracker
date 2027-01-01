"""Agenda y metas de consistencia desde Prioridades con datos locales ficticios."""
from pathlib import Path
from shutil import which

from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
APP = 'https://app.test/?v=prioridades'


def comprobar_agenda_primero(p):
    agenda = p.locator('#pr-agenda')
    expect(agenda).to_have_count(1)
    expect(agenda.locator('#pd-ag-t')).to_be_in_viewport(ratio=1)
    caja = agenda.bounding_box()
    # Medir el orden visual en ambas columnas, independientemente del orden del DOM.
    for selector in ('#pr-progreso', '#ag-plan', '#pr-diarias', '.pr-directos'):
        abajo = p.locator(selector)
        expect(abajo).to_be_visible()
        assert abajo.bounding_box()['y'] >= caja['y'] + caja['height'] - 1, selector


def comprobar_rutina_y_estudio(p):
    js, q = p.evaluate, p.locator
    js("""()=>{
        // El segundo paso depende del primero y el tercero tiene hora propia.
        // El orden de almacenamiento difiere del orden visual.
        const horas=['13:45','','14:45','14:15',''];
        state.habits=[{id:'pa',rutina:true,nombre:'Preparar la tarde'},...[2,0,3,1,4].map(i=>({
          id:'paso'+i,nombre:['Ordenar el escritorio','Leer un capítulo','Planificar la sesión','Domingo','Oculto'][i],
          padre:'pa',orden:i,modo:'check',meta:1,dias:i===3?[6]:[0,1,2,3,4,5,6],horas:horas[i]?[horas[i]]:[],
          despues:i===2?'0':'',duracionesHora:{[horas[i]]:10},creado:'2026-11-01',beneficios:[],contras:[]
        }))];
        state.enfoque.agendaHoy={fecha:today(),organizado:Date.now(),ocultos:['sueno:bajar','habito:paso4'],items:[]};
        const {id}=est.crear({materiaNombre:'Álgebra',nombre:'Problemas',fecha:'2027-01-03',
          metaTipo:'ambas',metaEj:20,meta:{min:240},temas:[{t:'Ecuaciones de primer grado'}],
          config:{horaPref:'16:00',minDia:40,bloqueMin:40,vispera:'normal',repasos:false,ejDia:5}});
        est.ruta(id).plan[0].d='2026-12-28';
        save();renderAll();
    }""")
    panel = q('#pr-agenda')
    rutina = panel.locator('[data-pd-rutina="pa"]')
    titulo = rutina.locator('summary')
    pasos = rutina.locator('[data-pd-fila]')
    estudio = panel.locator('[data-pd-fila^="estudio:"]')
    expect(titulo).to_contain_text('Preparar la tarde')
    assert panel.inner_text().count('Preparar la tarde') == 1
    expect(pasos.first).to_be_hidden()
    expect(estudio.locator('.pd-titulo')).to_have_text('Álgebra')
    assert js("estAcumulados().length") == 1
    antes = js('JSON.stringify(state.enfoque.agendaHoy)')
    titulo.click()
    expect(pasos.last).to_be_visible()
    expect(pasos.locator('.pd-num')).to_have_text(['1.', '2.', '3.'])
    expect(pasos.locator('.pd-titulo')).to_have_text(['Ordenar el escritorio', 'Leer un capítulo', 'Planificar la sesión'])
    expect(pasos.nth(1)).to_contain_text('1:55 PM')
    assert panel.evaluate("e=>e.scrollWidth<=e.clientWidth+1")
    assert rutina.evaluate("e=>[...e.querySelectorAll('summary,button')].every(b=>b.getBoundingClientRect().height>=44)")
    assert js('JSON.stringify(state.enfoque.agendaHoy)') == antes
    assert js("()=>{const copia=JSON.stringify(state);prPintarAgenda();return JSON.stringify(state)===copia}")
    pasos.nth(1).click()
    editor = q('#sv-editor')
    expect(editor.locator('h2')).to_have_text('Leer un capítulo')
    editor.locator('[name=minutos]').fill('14')
    editor.locator('[type=submit]').click()
    expect(editor).to_be_hidden()
    assert js("state.enfoque.agendaHoy.items.find(x=>x.ref==='paso1').min") == 14
    js("""()=>{
        state.log.paso0={[today()]:'full'};
        localStorage.setItem('ag-horas-ocultas','1');
        prPintarAgenda();
    }""")
    expect(pasos.first).to_be_visible()
    expect(pasos.first).to_contain_text('Hecho')
    expect(pasos.nth(1).locator('.pd-num')).to_have_text('2.')
    expect(rutina).not_to_contain_text('PM')
    expect(q('#pr-consistencia')).not_to_have_attribute('open', '')
    titulo.click()
    expect(pasos.first).to_be_hidden()
    js("""()=>{
        state.log.paso1=state.log.paso2={[today()]:'full'};
        localStorage.removeItem('ag-horas-ocultas');
        prPintarAgenda();
    }""")
    expect(rutina).to_have_count(0)
    expect(estudio.locator('b')).to_have_text('Álgebra')
    estudio.click()
    expect(q('#sheet-body h2').first).to_contain_text('Ecuaciones de primer grado')


def probar(browser, ancho):
    p = browser.new_page(viewport={'width': ancho, 'height': 850}, service_workers='block',
                         timezone_id='America/Caracas', color_scheme='dark' if ancho > 320 else 'light',
                         is_mobile=ancho < 600, has_touch=ancho < 600)
    errores = []
    p.on('pageerror', lambda e: errores.append(e.stack))
    p.add_init_script("localStorage.setItem('habit-solo-local','1')")
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url == APP else r.fulfill(json={}))
    p.set_default_timeout(10000)
    p.clock.set_fixed_time('2026-12-28T13:30:00-04:00')
    p.goto(APP, timeout=30000)
    js, q = p.evaluate, p.locator
    assert not errores, errores
    comprobar_agenda_primero(p)
    # Ni el orden de guardado ni el destacado deben desplazar una cita.
    js("""()=>{
        state.enfoque.agendaHoy={fecha:today(),organizado:Date.now(),ocultos:['sueno:bajar'],items:[
          {id:'x',t:'Lectura',tipo:'libre',h:'16:00',min:20},
          {id:'a',t:'Llamar a casa',tipo:'libre',h:'',min:10},
          {id:'o',t:'Estadística básica',tipo:'libre',h:'13:10',min:45},
          {id:'y',t:'Revisar el informe',tipo:'libre',h:'09:15',min:10},
          {id:'b',t:'Cálculo II',tipo:'libre',h:'14:30',min:40},
          {id:'z',t:'Actividad completada',tipo:'libre',h:'12:00',min:45,hecho:true}]};
        prPintarAgenda();
    }""")
    comprobar_agenda_primero(p)
    expect(q('#pr-agenda .pd-panel > [data-pd-fila] .pd-titulo')).to_have_text([
        'Revisar el informe', 'Estadística básica', 'Cálculo II', 'Lectura', 'Llamar a casa'])
    expect(q('#pr-agenda [data-pr-hoy] .pd-fin')).to_have_text('Ahora')
    q('#buscar-opciones').click()
    q('#buscar-opciones-campo').fill('Revisar el informe')
    expect(q('#buscar-opciones-lista button').filter(has_text='Revisar el informe')).to_have_count(1)
    p.keyboard.press('Escape')
    js("""()=>{
        localStorage.setItem('accesos-prioritarios',JSON.stringify(['agenda','journal','hoy','estudio']));
        const e=state.enfoque;
        e.consistencias=consNorm([
          {id:'agua',t:'Un vaso de agua',tipo:'min',n:1,unidad:'vasos',creado:'2026-11-02'},
          {id:'clase',t:'Participar en clase',tipo:'min',n:3,creado:'2026-11-02',dias:[0,1,2,3,4]},
          {id:'leer',t:'Leer con calma',tipo:'si',creado:'2026-11-02'}]);
        e.consLog={[today()]:{clase:{ok:true,v:3,en:Date.now()}}};
        state.consDesde={agua:today(),clase:'2027-01-11',leer:today()};
        e.agendaHoy={fecha:today(),organizado:Date.now(),ocultos:['sueno:bajar'],items:[
          {id:'x',t:'Llamada de prueba',tipo:'libre',h:'16:00',min:20},
          {id:'z',t:'Actividad completada',tipo:'libre',h:'13:10',min:45,hecho:true}]};
        save();renderAll();
    }""")
    assert not errores, errores
    assert js("()=>{const copia=JSON.stringify(state);prPintarAgenda();return JSON.stringify(state)===copia}")
    comprobar_agenda_primero(p)
    resumen = q('#pr-consistencia summary')
    agua = q('[data-pd-meta=agua]')
    expect(q('#pr-agenda [data-pr-hoy]')).to_be_in_viewport(ratio=1)
    expect(q('#pr-agenda [data-pd-fila]').filter(has_text='Llamada de prueba')).to_have_count(1)
    expect(q('#pr-agenda')).to_contain_text('Llamada de prueba')
    expect(q('#pr-agenda')).not_to_contain_text('Actividad completada')
    expect(resumen).to_be_in_viewport()
    expect(resumen).to_contain_text('0 de 2')
    expect(agua).to_be_hidden()
    resumen.click()
    expect(agua).to_be_visible()
    expect(q('[data-pd-meta=clase]')).to_have_count(0)
    p.wait_for_function("""()=>{const e=document.getElementById('pr-agenda');
        return e?.clientWidth && e.scrollWidth<=e.clientWidth+1 &&
          [...e.querySelectorAll('button,summary')].every(b=>b.getBoundingClientRect().height>=44)}""")
    assert js('document.documentElement.scrollWidth <= innerWidth+1')
    resumen.click()
    expect(agua).to_be_hidden()
    q('[data-pd-actividad]').click()
    q('#al-n').fill('Revisar el informe')
    q('#al-h').fill('14:20')
    expect(q('#al-ex')).to_be_hidden()
    q('#sheet-body .aa-opts summary').filter(has_text='Más opciones').click()
    q('#al-ex').fill('Informe corregido')
    q('#aa-ok').click()
    assert not errores, errores
    expect(q('#pr-agenda')).to_contain_text('Revisar el informe')
    assert js("state.enfoque.agendaHoy.items.filter(x=>x.t==='Revisar el informe').length") == 1
    q('[data-pd-fila]').filter(has_text='Revisar el informe').click()
    editor = q('#sv-editor')
    expect(editor.locator('[name=titulo]')).to_have_value('Revisar el informe')
    expect(editor.locator('[name=inicio]')).to_have_value('14:20')
    editor.locator('[name=titulo]').fill('Corregir el informe')
    editor.locator('[type=submit]').click()
    expect(editor).to_be_hidden()
    expect(q('[data-pd-fila]').filter(has_text='Corregir el informe')).to_have_count(1)
    expect(q('#pr-agenda')).not_to_contain_text('Revisar el informe')
    assert js("view === 'prioridades' && state.enfoque.agendaHoy.items.filter(x=>x.t.includes('el informe')).length===1")
    q('[data-pd-bloque]').click()
    expect(q('#bt-e-f')).to_have_value('2026-12-28')
    q('#bt-e-t').fill('Lectura en casa')
    q('#bt-e-ok').click()
    expect(q('#sheet')).not_to_be_visible()
    assert js("bt.hoy().filter(b=>b.t==='Lectura en casa').length") == 1
    resumen.click()
    agua.click()
    q('#cd-mas').click()
    q('#cd-ok').click()
    expect(resumen).to_contain_text('1 de 2')
    q('#toast .qa-toast-b').click()
    expect(resumen).to_contain_text('0 de 2')
    agua.click()
    q('#cd-mas').click()
    q('#cd-ok').click()
    expect(resumen).to_contain_text('1 de 2')
    q('[data-pd-dia]').click()
    expect(q('#pr-agenda')).to_be_hidden()
    acceso = q('.ag-ver-metas')
    expect(acceso).to_have_attribute('aria-expanded', 'false')
    expect(acceso).to_contain_text('1/2')
    expect(q('#ag-cs-hoy')).to_be_hidden()
    acceso.click()
    expect(q('#ag-cs-hoy')).to_be_visible()
    expect(q('#ag-cs-hoy strong')).to_have_text('1/2')
    expect(q('#ag-cs-hoy [data-cs-hoy-anotar]')).to_have_count(2)
    expect(q('#ag-cs-hoy')).not_to_contain_text('Participar en clase')
    q('#ag-cs-hoy [data-cs-todas]').click()
    expect(q('#view-consistencia [data-cs-card=clase]')).to_contain_text('Se retoma el 11 de enero')
    p.reload()
    comprobar_agenda_primero(p)
    expect(resumen).to_contain_text('1 de 2')
    expect(agua).to_be_hidden()
    resumen.click()
    q('#pr-consistencia [data-pd-todas]').click()
    expect(q('#view-consistencia')).to_be_visible()
    p.clock.set_fixed_time('2026-12-29T13:30:00-04:00')
    p.reload()
    comprobar_rutina_y_estudio(p)
    assert not errores, errores
    p.close()
    print(ancho, 'Agenda, rutinas, estudio, altas, consistencia y navegación verificadas', flush=True)


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which('chromium'))
        try:
            for ancho in [320, 390, 1280]:
                probar(browser, ancho)
        finally:
            browser.close()
