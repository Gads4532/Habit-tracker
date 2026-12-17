"""Rutinas desplegables, horarios y categorías en la agenda."""
from pathlib import Path
from shutil import which
from playwright.sync_api import expect, sync_playwright

URL = 'https://app.test/?v=agenda'
HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()

def probar(browser, ancho):
    p = browser.new_page(viewport={'width':ancho,'height':844},timezone_id='America/Caracas',service_workers='block')
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.route('**/*',lambda r:r.fulfill(body=HTML,content_type='text/html') if r.request.url==URL else r.fulfill(json={}))
    p.clock.set_fixed_time('2026-12-08T13:00:00Z')
    p.goto(URL)
    p.evaluate("""() => {
      const todos=[0,1,2,3,4,5,6];
      state.habits=[{id:'r',rutina:true,nombre:'Mi mañana'}, ...['Preparar la mesa','Leer el informe','Pasear','Domingo'].map((nombre,i)=>({
        id:'h'+i,nombre,padre:i<2?'r':'',orden:i,modo:'check',meta:1,dias:i===3?[0]:todos,horas:i===0?['08:00']:[],duracionesHora:{'08:00':20},creado:'2026-11-01',beneficios:[],contras:[]
      }))];
      const a=state.enfoque.agendaHoy;
      a.vistos=['habito:h0','habito:h1']; a.organizado=0;
      state.tareas.items.push({id:'recurrente',titulo:'Entregar informe',repite:'diaria',cat:'laboral',hecha:false,lista:'inbox'});
      a.items=[{id:'t',ref:'recurrente',t:'Entregar informe',tipo:'tarea',h:'12:00',min:20}];
      nocheGuardarLocal(false);
    }""")
    p.reload()
    p.locator('#ag-detalles').click()
    rutina=p.locator('.ag-lista [data-rut="r"]')
    expect(rutina).to_have_count(1)
    expect(rutina.locator('.ag-sub')).to_have_count(0)
    expect(p.locator('.ag-lista')).not_to_contain_text('Domingo')
    expect(p.locator('.ag-lista')).to_contain_text('Pasear')
    expect(p.locator('.ag-lista [data-id=t]')).to_contain_text('Tarea recurrente · Trabajo')
    abrir=rutina.locator('.t[data-exp]').first
    abrir.click()
    pasos=rutina.locator('.ag-sub')
    assert pasos.evaluate_all('xs=>xs.map(x=>x.dataset.ref)')==['h0','h1']
    expect(pasos.first).to_contain_text('8:00 AM–8:20 AM')
    expect(pasos.last).to_contain_text('8:20 AM')
    pasos.last.locator('[data-ag-categoria]').click()
    p.locator('#ag-cat-nueva').click()
    p.locator('[data-cat-nombre]').fill('Laboratorio')
    p.locator('[data-cat-guardar]').click()
    expect(pasos.last).to_contain_text('Hábito · Laboratorio')
    p.get_by_role('button',name='Editar horas',exact=True).click()
    panel=p.locator('#ag-panel-horas')
    panel.get_by_label('Fin de Preparar la mesa',exact=True).fill('08:30')
    panel.get_by_role('button',name='Guardar horas').click()
    expect(pasos.last).to_contain_text('8:30 AM')
    pasos.first.locator('[data-chk]').click()
    expect(rutina).to_contain_text('1 de 2')
    p.reload()
    rutina.locator('.t[data-exp]').first.click()
    expect(pasos.last).to_contain_text('Hábito · Laboratorio')
    assert p.evaluate("state.log.h0['2026-12-08']") in ('full','min')
    assert p.evaluate("state.enfoque.agendaHoy.items.filter(x=>x.ref==='h0').length")==1
    p.locator('[data-agd="1"]').first.click()
    grupo=p.locator('.ag-rut-dia').filter(has_text='Mi mañana')
    grupo.locator('summary').click()
    expect(grupo.locator('li')).to_have_count(2)
    expect(grupo.locator('summary .ag-rut-horas')).to_contain_text('8:00 AM')
    expect(grupo.locator('[data-ac-inicio]').last).to_have_value('08:20')
    p.get_by_role('button',name='Editar hora de hábitos').click()
    selector = p.locator('#ag-hab-elegir')
    selector.select_option('h3')
    editor = p.locator('#ag-hab-hora')
    expect(editor.get_by_label('Día de la agenda')).to_have_value('2026-12-09')
    editor.get_by_label('Inicio',exact=True).fill('16:40')
    editor.get_by_label('Fin',exact=True).fill('17:10')
    editor.get_by_role('button',name='Guardar para este día').click()
    expect(p.locator('.agd-fut')).to_contain_text('Domingo')
    p.reload()
    p.locator('[aria-controls="ag-util-opciones"]').click()
    p.get_by_role('button',name='Editar hora de hábitos').click()
    editor.get_by_label('Día de la agenda').fill('2026-12-09')
    selector.select_option('h3')
    expect(editor.get_by_label('Inicio',exact=True)).to_have_value('16:40')
    expect(editor.get_by_label('Fin',exact=True)).to_have_value('17:10')
    editor.get_by_label('Día de la agenda').fill('2026-12-10')
    expect(editor.get_by_label('Inicio',exact=True)).to_have_value('')
    assert p.evaluate("state.habits.find(h=>h.id==='h3').dias")==[0]
    assert not errores, errores
    print(ancho,'rutina, progreso, horarios, categorías y día siguiente',flush=True)
    p.close()

if __name__=='__main__':
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=which('chromium'))
        for ancho in [320,390,1280]:
            probar(browser,ancho)
        browser.close()
