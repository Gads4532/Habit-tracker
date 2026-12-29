"""Cierre opcional por cuenta y una única justificación por jornada."""
from pathlib import Path
from shutil import which
from playwright.sync_api import expect, sync_playwright

HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
URL = 'https://app.test/?v=agenda'
LEGADO = """if (!localStorage.getItem('habit-tracker-v1')) {
    localStorage.setItem('habit-tracker-v1', JSON.stringify({
      altasNocturnas: {original:{dia:'2026-12-01', motivo:'Terminar una lectura'}}
    }));
}"""

def probar(browser, sabado):
    p=browser.new_page(timezone_id='America/Caracas',viewport={'width':390,'height':844},service_workers='block')
    p.route('**/*',lambda r:r.fulfill(body=HTML,content_type='text/html') if r.request.url==URL else r.fulfill(json={}))
    p.add_init_script(LEGADO)
    p.clock.install(time='2026-12-13T02:05:00Z' if sabado else '2026-12-09T01:59:30Z')
    p.goto(URL)
    modal=p.locator('#noche-dialog')
    if not sabado:
        expect(modal).to_be_hidden()
        p.evaluate("""() => {
          const r=est.crear({materiaNombre:'Cálculo II',fecha:dayKey(addDays(new Date(),10)),metaTipo:'ej',minEjSesion:4});
          const b=r.plan.find(x=>x.tipo==='estudio'); b.d=today(); b.h='21:45'; save();
        }""")
        p.reload()
        p.locator('#ag-detalles').click()
        if not p.locator('#ag-org').is_visible():
            p.locator('.ag-menu summary').click()
        p.locator('#ag-org:visible, #ag-reorganizar:visible').click()
        p.locator('#op-ok').click()
        ruta=p.locator('.ag-it.ag-est').filter(has_text='Cálculo II').first
        expect(ruta).to_be_visible()
        p.clock.fast_forward(31000)
    expect(modal).to_be_visible()
    modal.get_by_role('button',name='Cancelar').click()
    expect(modal).to_be_hidden()
    if sabado:
        p.reload()
        expect(modal).to_be_hidden()
        p.locator('#noche-accion').click()
    else:
        ruta.locator('[data-emp], [data-foco="empezar"], .ag-pil').first.click()
        expect(modal).to_be_visible()
    p.locator('#noche-motivo').fill('Terminar el ejercicio que dejé a medias')
    modal.get_by_role('button',name='Continuar').click()
    expect(p.locator('#noche-error')).to_be_visible()
    p.locator('#noche-frase').fill('Soy responsable con mi tiempo' if sabado else '«Soy  responsable con mi tiempo»')
    modal.get_by_role('button',name='Continuar').click()
    expect(modal).to_be_hidden()
    expect(p.locator('#noche-aviso')).to_have_attribute('data-fase','permiso')
    p.clock.fast_forward(61000)
    expect(modal).to_be_hidden()
    expect(p.locator('#noche-aviso')).to_be_hidden()
    p.reload()
    expect(modal).to_be_hidden()
    assert p.evaluate("state.permisoNocturno.dia === nocheActual().dia")
    p.clock.fast_forward(3 * 3600000)
    p.reload()
    expect(modal).to_be_hidden()
    expect(p.locator('#noche-aviso')).to_be_hidden()
    p.clock.fast_forward(21 * 3600000)
    expect(modal).to_be_visible()
    p.clock.fast_forward(9 * 3600000)
    expect(modal).to_be_hidden()
    print('Fin de semana' if sabado else 'Cruce de las 22:00','justificación y continuación',flush=True)
    p.close()

def probar_personalizacion(browser):
    """Un perfil nuevo permite elegir una jornada propia y después quitarla."""
    ctx = browser.new_context(timezone_id='America/Caracas',viewport={'width':320,'height':750},service_workers='block')
    url = 'https://app.test/?v=sueno'
    ctx.route('**/*',lambda r:r.fulfill(body=HTML,content_type='text/html') if r.request.url==url else r.fulfill(json={}))
    p = ctx.new_page()
    p.clock.install(time='2026-12-13T02:05:00Z')
    p.goto(url)
    expect(p.locator('#noche-aviso')).to_be_hidden()
    expect(p.locator('#noche-dialog')).to_be_hidden()
    assert p.evaluate('nocheActual() === null')
    editar = p.locator('#view-sueno [data-su-acc="horas"]')
    editar.click()
    interruptor = p.locator('#su-h-cierre')
    expect(interruptor).not_to_be_checked()
    interruptor.check()
    expect(p.locator('#su-h-fin-h')).to_have_value('10')
    expect(p.locator('#su-h-fin-ap')).to_have_value('PM')
    p.locator('#su-h-fin-h').select_option('7')
    p.locator('#su-h-fin-ap').select_option('AM')
    expect(p.locator('#su-h-ok')).to_be_disabled()
    p.locator('#su-h-fin-h').select_option('12')
    p.locator('#su-h-fin-m').select_option('15')
    p.locator('#su-h-ok').click()
    p.reload()
    expect(p.locator('#noche-dialog')).to_be_hidden()
    expect(p.locator('#noche-aviso')).to_have_attribute('data-fase','aviso')
    p.clock.fast_forward(131 * 60000)
    expect(p.locator('#noche-dialog')).to_be_visible()
    assert p.evaluate('nocheActual().dia') == '2026-12-13'
    p.locator('#noche-ajustes').click()
    expect(interruptor).to_be_checked()
    expect(p.locator('#su-h-fin')).to_have_value('00:15')
    expect(p.locator('#su-h-fin-h')).to_have_value('12')
    expect(p.locator('#su-h-fin-ap')).to_have_value('AM')
    interruptor.uncheck()
    p.locator('#su-h-ok').click()
    p.reload()
    expect(p.locator('#noche-aviso')).to_be_hidden()
    assert p.evaluate('nocheActual() === null')
    print('Perfil sin cierre, horario después de medianoche y desactivación',flush=True)
    ctx.close()

def probar_pestanas(browser):
    ctx = browser.new_context(timezone_id='America/Caracas',service_workers='block')
    ctx.route('**/*',lambda r:r.fulfill(body=HTML,content_type='text/html') if r.request.url==URL else r.fulfill(json={}))
    ctx.add_init_script(LEGADO)
    a, b = ctx.new_page(), ctx.new_page()
    for p in (a,b):
        p.clock.install(time='2026-12-13T02:05:00Z')
        p.goto(URL)
        expect(p.locator('#noche-dialog')).to_be_visible()
    a.locator('#noche-motivo').fill('Terminar lectura')
    a.locator('#noche-frase').fill('Soy responsable con mi tiempo')
    a.locator('#noche-dialog .primary').click()
    expect(b.locator('#noche-dialog')).to_be_hidden()
    expect(b.locator('#noche-aviso')).to_be_hidden()
    assert b.evaluate("() => { save(); return state.permisoNocturno.dia === nocheActual().dia; }")
    a.reload()
    expect(a.locator('#noche-dialog')).to_be_hidden()
    print('Una justificación en dos pestañas',flush=True)
    ctx.close()

def probar_nube(browser):
    """Espera la primera lectura. Otra cuenta en el mismo equipo no hereda el cierre."""
    ctx = browser.new_context(timezone_id='America/Caracas',service_workers='block')
    pendientes, errores = [], []
    def simular(r):
        if r.request.url == URL:
            return r.fulfill(body=HTML,content_type='text/html')
        if '/rest/v1/estados?' in r.request.url and r.request.method=='GET' and 'eq.uno' in r.request.url:
            pendientes.append(r)
            return
        if '/rest/v1/estados?' in r.request.url and r.request.method=='PATCH' and 'eq.uno' in r.request.url:
            # Confirmar la versión guardada. Una respuesta vacía simularía un conflicto.
            return r.fulfill(json=[{'updated_at':r.request.post_data_json['updated_at']}])
        r.fulfill(json=[] if '/rest/' in r.request.url else {})
    ctx.route('**/*',simular)
    p = ctx.new_page()
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.add_init_script("""if (!localStorage.getItem('habit-auth')) {
        localStorage.setItem('habit-auth',JSON.stringify({uid:'uno',access_token:'uno',expires_at:4102444800000}));
        localStorage.setItem('habit-tracker-v1:uno',JSON.stringify({
          despertoEl:'2026-12-12', permisoNocturno:{dia:'2026-12-10',motivo:'Otro día'},
          enfoque:{sueno:{cierreOn:true,finJornada:'22:00',mod:15}}
        }));
    }""")
    p.clock.install(time='2026-12-13T02:05:00Z')
    p.goto(URL)
    p.wait_for_function("() => typeof window.nubePull === 'function'")
    expect(p.locator('#noche-dialog')).to_be_hidden()
    assert pendientes, "Falta la lectura inicial"
    pendientes.pop().fulfill(json=[{'updated_at':'2026-12-13T02:04:00Z','data':{
        'despertoEl':'2026-12-12',
        'permisoNocturno':{'dia':'2026-12-10','motivo':'Otro día'},
        'altasNocturnas':{'id':{'dia':'2026-12-12','motivo':'Lectura'}},
    }}])
    p.wait_for_function("nubeLista && state.permisoNocturno.dia === '2026-12-12'")
    expect(p.locator('#noche-dialog')).to_be_hidden()
    expect(p.locator('#noche-aviso')).to_be_hidden()
    p.wait_for_function("!writing && !dirty")
    assert p.evaluate("state.despertoEl === '2026-12-12'")
    # El cambio de cuenta ya recarga la página. Evitar dos navegaciones simultáneas.
    with p.expect_event('framenavigated', predicate=lambda frame: frame == p.main_frame):
        p.evaluate("""() => {
            localStorage.setItem('habit-auth',JSON.stringify({uid:'dos',access_token:'dos',expires_at:4102444800000}));
            comprobarPerfil();
        }""")
    # Al cambiar de cuenta la navegación empieza antes de cargar el script de la app.
    p.wait_for_load_state("domcontentloaded")
    p.wait_for_function("nubeLista")
    assert p.evaluate("auth.uid==='dos' && !state.enfoque.sueno.cierreOn && !state.permisoNocturno && !state.despertoEl")
    assert not errores, errores
    print('Lectura diferida de la nube, migración y aislamiento de dos cuentas',flush=True)
    ctx.close()

if __name__=='__main__':
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=which('chromium'))
        for sabado in [False, True]:
            probar(browser,sabado)
        probar_personalizacion(browser)
        probar_pestanas(browser)
        probar_nube(browser)
        browser.close()
