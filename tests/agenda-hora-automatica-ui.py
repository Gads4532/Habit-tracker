"""Elegir el primer hueco completo y respetar los horarios de otro cliente."""
from pathlib import Path
from shutil import which
from playwright.sync_api import sync_playwright


HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_text()
HTML = HTML.replace('function agDarHoras(', 'window.proyectarAgenda=asFilas; function agDarHoras(', 1)
URL = 'https://app.test/?v=agenda'
with sync_playwright() as pw, pw.chromium.launch(executable_path=which('chromium')) as browser:
    p = browser.new_page(viewport={'width': 390, 'height': 850}, timezone_id='America/Caracas',
                         is_mobile=True, has_touch=True, service_workers='block')
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.add_init_script("localStorage.setItem('habit-solo-local','1')")
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url == URL else r.fulfill(json={}))
    p.clock.set_fixed_time('2026-12-05T08:30:00-04:00')
    p.goto(URL)
    js=p.evaluate
    js("""()=>{
        const e=state.enfoque, d=today(), manana='2026-12-06';
        state.habits=[{id:'padre',nombre:'Rutina',rutina:true,creado:d},
          ...['a','b'].map((id,orden)=>({id,nombre:id,padre:'padre',orden,modo:'check',
              creado:d,dias:[0,1,2,3,4,5,6],min:15,horas:[],meta:1,beneficios:[],contras:[]}))];
        Object.assign(e.agendaHoy,{organizado:Date.now(),ocultos:['sueno:bajar'],items:[
          {id:'cita',tipo:'libre',t:'Cita',h:'10:20',min:40},
          ...['a','b'].map(ref=>({id:ref,t:ref,tipo:'habito',h:'',ref,min:15})),
          {id:'c',tipo:'libre',t:'Suelta',min:10,h:''},
          {id:'fin',tipo:'libre',t:'Hecha',min:15,hecho:true,h:''}]});
        e.agendaPlanes[manana]={fecha:manana,organizado:Date.now(),items:[
          {id:'cita2',tipo:'libre',t:'Cita de mañana',h:'10:00',min:40},
          {id:'suelta2',tipo:'libre',t:'Suelta de mañana',h:'',min:10}]};
        save();
    }""")
    horas="Object.fromEntries(state.enfoque.agendaHoy.items.map(x=>[x.id,x.h]))"
    assert js(horas)['c']==''
    js("state.enfoque.horaPredeterminada='10:00'; save();renderAll()")
    for vuelta in range(2):
        valores=js(horas)
        assert [valores[k] for k in ['a','b','cita','c','fin']]==['11:00','11:15','10:20','10:00',''], valores
        assert js("state.enfoque.agendaPlanes['2026-12-06'].items[1].h")=='10:40'
        assert js("""()=>{
          const antes=JSON.stringify(state.enfoque.agendaPlanes);
          const filas=proyectarAgenda('2026-12-06');
          return filas.every(x=>!!x.h) && antes===JSON.stringify(state.enfoque.agendaPlanes);
        }""")
        p.reload()
    p.clock.set_fixed_time('2026-12-05T13:16:00-04:00')
    js("""()=>{
        const a=state.enfoque.agendaHoy;
        Object.assign(a.items.find(x=>x.id==='c'),{horaHoy:1,h:'15:45',minMan:1,min:25});
        a.items.push({id:'extra',t:'Nueva',tipo:'libre',min:30,h:''});save();renderAll();
    }""")
    p.reload()
    assert js(horas)['c']=='15:45' and js(horas)['extra']=='13:20', js(horas)
    assert not errores, errores
    print('Hora automática, rutina indivisible, fechas, edición externa, recarga y primer hueco libre.')
