"""Recomendaciones y energía con datos de prueba. Todo el tráfico se simula."""
from pathlib import Path
from shutil import which

from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
APP = 'https://app.test/'
ERRORES = []


def pagina(browser, ancho, cuenta=False, enlace='?v=quehacer'):
    def responder(r):
        if r.request.url.startswith(APP) and r.request.is_navigation_request():
            return r.fulfill(body=HTML, content_type='text/html')
        if '/rest/v1/estados?' in r.request.url:
            return r.fulfill(json=[{'data': {'inicioCuenta': {'vista': 'quehacer', 'mod': 500}},
                                    'updated_at': '2026-12-11T13:00:00Z'}])
        return r.fulfill(json=[] if '/rest/v1/' in r.request.url else {})

    p = browser.new_page(viewport={'width': ancho, 'height': 820}, service_workers='block',
                         timezone_id='America/Caracas', color_scheme='dark' if ancho == 390 else 'light',
                         is_mobile=ancho < 600, has_touch=ancho < 600)
    p.on('pageerror', lambda e: ERRORES.append(e.stack))
    p.route('**/*', responder)
    p.set_default_timeout(10000)
    p.clock.set_fixed_time('2026-12-11T14:15:07.345Z')
    if cuenta:
        p.add_init_script("""localStorage.setItem('habit-auth',JSON.stringify({
          uid:'00000000-0000-4000-8000-000000000001',access_token:'ficticio',expires_at:4102444800000}))""")
    else:
        p.add_init_script("localStorage.setItem('habit-solo-local','1')")
    p.goto(APP + enlace, timeout=30000)
    return p


def niveles(browser):
    p = pagina(browser, 320)
    el = p.locator
    expect(el('#qh-aviso')).to_contain_text('Sugerencia')
    assert not p.evaluate('state.enfoque.energiaActual')
    animo = p.evaluate('state.enfoque.estado')
    p.evaluate("""() => {
      const t=state.tareas.items;
      for (let i=1;i<=5;i++) t.push({id:'c'+i,titulo:'Actividad '+i,lista:'inbox',
          creado:Date.now(),min:[5,15,30,60,100][i-1],hecha:false});
      t.push({id:'f',titulo:'De mañana',fecha:'2026-12-12',min:5},
        {id:'h',titulo:'Terminé',min:5,hecha:true});
      save(); renderAll();
    }""")
    el('.qh-tipos [data-qh-tipo=tareas]').click()
    for i, nombre in enumerate(['Muy baja', 'Baja', 'Media', 'Alta', 'Muy alta'], start=1):
        nivel = el(f'[data-qh-nivel="{i}"]')
        nivel.click()
        expect(nivel).to_have_attribute('aria-pressed', 'true')
        expect(el('#view-quehacer .qh-linea').first).to_contain_text(f'{i}/5 · {nombre}')
        assert p.evaluate('state.enfoque.energiaActual.valor') == i
        expect(el('[data-qh-abrir]')).to_have_count(i)
        assert p.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert p.evaluate('state.enfoque.estado') == animo
    registros = p.evaluate("state.registroActividad.filter(x=>x.tipo==='Energía')")
    assert [x['t'] for x in registros] == [f'Energía · {i}/5' for i in range(1, 6)]
    assert all(x['en'] == 1796998507345 and x['z'] == 240 for x in registros)
    el('[data-qh-min="15"]').click()
    expect(el('[data-qh-abrir]')).to_have_count(2)
    el('[data-qh-otra]').click()
    expect(el('.qh-idea h2')).to_have_text('Actividad 2')
    el('.qh-acciones .primary').click()
    expect(el('#sheet')).to_be_visible()
    el('#sheet').evaluate('d => d.close()')
    el('.qh-premio').click()
    incentivo = el('.qh-idea h2').inner_text()
    el('.qh-acciones .primary').click()
    expect(el('.qh-premio')).to_contain_text(incentivo)
    expect(el('.qh-idea h2')).to_have_text('Actividad 2')
    assert p.evaluate("state.tareas.items.filter(x=>x.hecha).length") == 1
    p.reload()
    expect(el('[data-qh-nivel="5"]')).to_have_attribute('aria-pressed','true')
    p.clock.set_fixed_time('2026-12-11T16:15:07.345Z')
    p.evaluate('renderQueHacer()')
    expect(el('[data-qh-nivel][aria-pressed=true]')).to_have_count(0)
    p.clock.set_fixed_time('2026-12-12T03:59:30Z')
    el('[data-qh-nivel="1"]').click()
    p.clock.set_fixed_time('2026-12-12T04:00:10Z')
    p.evaluate('renderQueHacer()')
    expect(el('#qh-aviso')).to_contain_text('Sugerencia')
    assert p.evaluate("state.registroActividad.filter(x=>x.tipo==='Energía').length") == 6
    p.close()
    print('Cinco niveles, tiempo, tareas, incentivos, registro y caducidad verificados', flush=True)


def estudio(browser):
    p = pagina(browser, 390)
    el = p.locator
    p.evaluate("""()=>{
      const {id}=est.crear({materiaNombre:'Álgebra',nombre:'Problemas',fecha:'2026-12-14',
        metaTipo:'ambas',metaEj:15,meta:{min:120},temas:[{t:'Práctica'}],config:{
        horaPref:'11:30',minDia:40,bloqueMin:40,vispera:'normal',repasos:false,ejDia:5}});
      const r=est.ruta(id), d=today(), e=state.enfoque;
      const prep={titulo:'Ecuaciones',mod:Date.now(),curso:'algebra',
        claves:Array.from({length:5}, (_,j) => '7.1-'+(j+1)),min:40,cantidad:5};
      r.plan[0].preparada=prep;
      r.plan[0].h='10:00';
      r.sesiones=[{preparadaId:r.plan[0].id,min:15,ej:2,d,en:Date.now()}];
      r.plan[1].preparada={...prep,titulo:'Acumulado de ayer'};
      r.plan[1].d='2026-12-10';
      e.proyectos=[{id:'p1',nombre:'Proyecto',cuando:'2026-12-12',paso:'Proyecto futuro',pasos:[],prioridad:1}];
      e.proposito.global.paso='Terminar exámenes';
      e.agendaHoy={fecha:d,organizado:Date.now(),ocultos:['dos'],items:[
        {id:'uno',tipo:'libre',t:'Almuerzo',h:'09:00',min:30},
        {id:'dos',tipo:'libre',t:'Oculto',min:5,oc:true}]};
      save(); renderAll();
    }""")
    assert p.evaluate('()=>{const antes=JSON.stringify(state);renderQueHacer();return antes===JSON.stringify(state)}')
    expect(el('.qh-idea')).to_contain_text('25 min')
    expect(el('.qh-idea')).to_contain_text('2/5 ejercicios')
    assert all(t not in el('#view-quehacer').text_content() for t in ['Oculto', 'Proyecto futuro'])
    el('[data-qh-min="15"]').click()
    expect(el('.qh-idea')).to_contain_text('Primer paso')
    expect(el('.qh-idea')).to_contain_text('Álgebra')
    expect(el('.qh-idea')).not_to_contain_text('Ecuaciones')
    el('.qh-acciones .primary').click()
    expect(el('#sheet')).to_contain_text('Ecuaciones')
    el('#sheet').evaluate('d => d.close()')
    el('[data-qh-min="45"]').click()
    el('[data-qh-nivel="2"]').click()
    expect(el('.qh-idea')).to_contain_text('Primer paso')
    el('[data-qh-nivel="1"]').click()
    assert 'Ecuaciones' not in el('#view-quehacer').text_content()
    el('.qh-tipos [data-qh-tipo=estudio]').click()
    expect(el('.qh-idea')).to_contain_text('Nada encaja')
    el('[data-qh-nivel="3"]').click()
    expect(el('.qh-idea')).to_contain_text('15/40 min')
    expect(el('.qh-idea')).to_contain_text('2/5 ejercicios')
    el('.qh-acciones .primary').click()
    el('#eu-b-go').click()
    el('#ex-limite').fill('8')
    el('#ex-config button[type=submit]').click()
    expect(el('#ex-reloj')).to_have_text('8:00')
    el('#sheet').evaluate('d => d.close()')
    el('[data-qh-nivel="1"]').click()
    expect(el('.qh-idea')).to_contain_text('Retomar examen')
    el('.qh-acciones .primary').click()
    expect(el('#ex-reloj')).to_have_text('8:00')
    el('#sheet').evaluate('d => d.close()')
    p.evaluate("()=>{state.enfoque.vacaciones={act:{desde:today()}}; renderAll()}")
    expect(el('.qh-vac')).to_contain_text('Vacaciones')
    expect(el('.qh-tipos button')).to_have_count(4)
    assert all(t not in el('#view-quehacer').text_content() for t in ['Ecuaciones', 'Terminar exámenes'])
    el('.qh-tipos [data-qh-tipo=ocio]').click()
    el('.qh-acciones .primary').click()
    expect(el('#sheet')).to_contain_text('Tus rutinas siguen en pausa')
    p.close()
    print('Estudio en curso, metas intactas y vacaciones verificados', flush=True)


def cuenta(browser):
    p = pagina(browser, 1280, True, '')
    expect(p.locator('#view-quehacer')).to_be_visible()
    p.locator('[data-qh-nivel="4"]').click()
    assert p.evaluate("""()=>{
      const a=structuredClone(state), b=structuredClone(state);
      b.cambiado=a.cambiado+1; b.inicioCuenta={vista:'inicio',mod:20};
      b.enfoque.energiaActual.valor=1; b.enfoque.energiaActual.mod-=1;
      const m=mergeStates(a,b);
      return m.inicioCuenta.vista==='quehacer' && m.enfoque.energiaActual.valor===4;
    }""")
    p.evaluate("document.querySelector('.tabs [data-view=prioridades]').click()")
    expect(p.locator('#pr-quehacer')).to_be_visible()
    p.evaluate("saveAuth({uid:'otra',access_token:'otra',expires_at:4102444800000})")
    assert p.evaluate("!state.enfoque.energiaActual && !state.inicioCuenta")
    p.close()
    p = pagina(browser, 390, True, '?interfaz=2.58.0')
    expect(p.locator('#view-quehacer')).to_be_visible()
    p.close()
    p = pagina(browser, 390, True, '?v=tareas')
    p.wait_for_function('nubeLista && state.inicioCuenta?.vista==="quehacer"')
    expect(p.locator('#view-tareas')).to_be_visible()
    p.close()
    print('Inicio de cuenta, combinación, separación de perfiles y enlaces directos verificados', flush=True)


with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=which('chromium'))
    for prueba in [niveles, estudio, cuenta]:
        prueba(browser)
        assert not ERRORES, ERRORES
    browser.close()
