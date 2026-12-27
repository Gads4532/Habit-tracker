"""Una misión usa las acciones de hoy, sus comprobaciones, temporizador y XP reales."""
from pathlib import Path
from shutil import which

from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
APP = 'https://app.test/?v=prioridades'


def probar(browser, ancho):
    page = browser.new_page(viewport={'width': ancho, 'height': 844},
                            is_mobile=ancho < 600, has_touch=ancho < 600,
                            timezone_id='America/Caracas', service_workers='block')
    errores = []
    page.on('pageerror', lambda e: errores.append(e.stack))
    page.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
               if r.request.url == APP else r.fulfill(json={}))
    page.set_default_timeout(10000)
    page.add_init_script("localStorage.setItem('habit-solo-local','1')")
    page.clock.set_fixed_time('2026-12-27T15:00:00-04:00')
    page.goto(APP)
    q = page.locator
    expect(q('#pr-progreso .pr-empezar')).to_be_visible()
    page.evaluate("""() => {
      const creado='2026-12-01', base={creado,modo:'check',meta:1,dias:[0,1,2,3,4,5,6],horas:['16:30'],min:10};
      state.habits=[
        {...base,id:'a',nombre:'Caminar <una vuelta>',cat:'salud'},
        {...base,id:'b',nombre:'Repasar',cat:'estudio'},
        {...base,id:'c',nombre:'Llamar a casa'},
        {...base,id:'d',nombre:'Mañana',dias:[1]},
        {...base,id:'e',nombre:'Antiguo',archivado:creado}
      ];
      state.log={a:{'2026-12-26':'full'},b:{},c:{},d:{},e:{}};
      state.enfoque.metas=mtNorm([{id:'meta',t:'Caminar',inicio:creado,fecha:'2026-12-31',modo:'numero',meta:10,unidad:'km'}]);
      Object.assign(state.enfoque.agendaHoy,{organizado:Date.now(),fecha:today(),
        quit:{'tarea:q':Date.now()},items:[{id:'p',tipo:'tarea',t:'Sin fecha',h:'16:00',ref:'nf',min:10}]});
      state.tareas.items.push({id:'q',titulo:'Quitada',fecha:today(),lista:'inbox'},
        {id:'nf',titulo:'Sin fecha',lista:'inbox'});
      state.tareas.items.push({id:'s',titulo:'Comprar pan',lista:'inbox',fecha:today(),min:15},
        {id:'f',titulo:'El martes',lista:'inbox',fecha:'2026-12-29',min:15});
      save();
    }""")
    page.reload()
    boton=q('[data-pr-mision]')
    def abrir():
        boton.click()
        expect(q('.pr-juego')).to_be_visible()
        assert q('.pr-juego').evaluate('el=>el.scrollWidth<=el.clientWidth+1')
    def xp():
        return page.evaluate('state.enfoque.xp?.total || 0')
    puntos=xp()
    abrir()
    expect(q('[data-j-logro]')).to_have_count(3)
    expect(q('[data-j-xp]')).to_contain_text('Racha')
    q('.pr-metrica summary').click()
    q('[data-j-modo=xp]').click()
    expect(q('[data-j-xp]')).to_contain_text('Nivel')
    expect(boton).to_contain_text('XP')
    q('[data-j-logro="1"]').click()
    expect(q('.pr-juego [role=status]')).to_contain_text('tres días')
    q('[data-j-cambiar]').click()
    opciones=q('[data-j-elegir]')
    expect(opciones).to_have_count(5)
    expect(opciones.filter(has_text='Quitada')).to_have_count(0)
    expect(opciones.filter(has_text='Sin fecha')).to_have_count(1)
    q('[data-j-n="3"]').click()
    expect(q('[data-j-elegir][aria-pressed=true]')).to_have_count(3)
    opciones.nth(3).click()
    expect(q('.pr-juego [role=status]')).to_contain_text('Quita una')
    q('[data-j-n="1"]').click()
    if opciones.filter(has_text='Caminar').get_attribute('aria-pressed')!='true':
        q('[data-j-elegir][aria-pressed=true]').click()
        opciones.filter(has_text='Caminar').click()
    opciones.filter(has_text='Comprar pan').click()
    expect(q('[data-j-n="2"]')).to_have_attribute('aria-pressed','true')
    q('[data-j-iniciar]').click()
    expect(q('[data-j-abrir]')).to_have_count(2)
    assert xp()==puntos
    page.reload()
    expect(boton).to_contain_text('0/2')
    abrir()
    q('[data-j-abrir="0"]').click()
    expect(q('#actividad-reloj')).to_be_visible()
    q('[data-ph-volver]').click()
    q('[data-j-abrir="0"]').click()
    q('#actividad-hecha').click()
    expect(boton).to_contain_text('1/2')
    assert page.evaluate("isDone(state.habits[0],today())")
    abrir()
    q('[data-j-abrir="1"]').click()
    q('#actividad-hecha').click()
    expect(boton).to_contain_text('Misión cumplida')
    assert page.evaluate("state.tareas.items.find(t=>t.id==='s').hecha")
    # Los bonos por práctica están programados 1,4 s después de la marca.
    # Tomar la referencia una vez contabilizados para aislar el efecto de recargar.
    page.wait_for_function("""() => {
        const d=today(), e=state.enfoque, registro=e.xpLog[d] || {};
        return Object.keys(registro).filter(k=>k.startsWith('sor:')).length === (e.dias[d]?.sorpresas || 0);
    }""",polling=80)
    fin=xp()
    expect(boton).to_contain_text(str(fin)+' XP')
    abrir()
    expect(q('.pr-juego h2')).to_contain_text('Misión cumplida')
    expect(q('[data-j-logro="0"]')).to_contain_text('Lograda')
    expect(q('[data-j-cambiar]')).to_have_count(0)
    page.reload()
    abrir()
    assert xp()==fin and fin>puntos, (puntos, fin, xp())
    q('.pr-metrica summary').click()
    q('[data-j-modo=racha]').click()
    expect(q('[data-j-xp]')).to_contain_text('Racha')
    page.evaluate("""()=>{delete state.log.a[today()];save();}""")
    page.reload()
    expect(boton).to_contain_text('1/2')
    abrir()
    q('[data-j-abrir="0"]').click()
    q('#actividad-reloj').click()
    page.wait_for_function("()=>temp.estado()?.ref==='a'",polling=80)
    page.evaluate('temp.dejar()')
    page.clock.set_fixed_time('2026-12-28T15:00:00-04:00')
    page.reload()
    expect(boton).to_contain_text('Mi misión')
    abrir()
    expect(q('[data-j-abrir]')).to_have_count(0)
    assert not errores,errores
    print(ancho, 'selección, límite, XP, recarga, hábito, tarea, corrección, temporizador y día nuevo')
    page.close()


with sync_playwright() as pw, pw.chromium.launch(executable_path=which('chromium')) as browser:
    for ancho in [390,320,1280]:
        probar(browser,ancho)
