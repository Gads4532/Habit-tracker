"""Permiso, prueba, reactivación, baja, modo sin cuenta y selección directa en Añadir."""
import json
from pathlib import Path
from shutil import which
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
APP = "https://app.test/?v=inicio"
UID = "00000000-0000-4000-8000-000000000001"
HTML = (ROOT / 'index.html').read_bytes()
PLAN = (ROOT / 'plan-avisos.mjs').read_bytes()

def crear_personal(p, dispositivos):
    estado = p.locator('#av-personal-estado')
    texto = p.locator('#av-texto')
    guardar = p.locator('#av-programar')
    fila = p.locator('[data-av-editar]')
    assert p.evaluate('pedir') == 0
    expect(p.locator('#av-lista')).to_have_count(0)
    texto.fill('Llevar <cuaderno> & guía')
    p.locator('#av-alarma-h').select_option('12')
    p.locator('#av-alarma-m').select_option('05')
    p.locator('#av-alarma-ap').select_option('AM')
    guardar.click()
    expect(estado).to_contain_text('futuras')
    assert not dispositivos
    p.locator('#av-fecha').fill('2026-12-14')
    p.locator('#av-repetir').select_option('dias')
    guardar.click()
    expect(estado).to_contain_text('al menos un día')
    assert p.evaluate('pedir') == 0
    p.locator('[data-av-dia="0"]').click()
    p.locator('[data-av-dia="4"]').click()
    assert p.locator('#av-personal').evaluate('e=>e.scrollWidth<=e.clientWidth+1')
    guardar.click()
    expect(estado).to_contain_text('programado')
    expect(fila).to_contain_text('12:05 AM')
    expect(fila).to_contain_text('Llevar <cuaderno> & guía')
    assert p.evaluate('pedir') == 1
    cfg = dispositivos[-1]
    assert cfg['user_id'] == UID and cfg['tz'] == 'America/Caracas'
    assert cfg['prefs']['manana'] is False
    a, = cfg['prefs']['personales']
    assert a['hora'] == '00:05' and a['fecha'] == '2026-12-14' and a['dias'] == [0,4]
    p.reload()
    p.locator('#av-campana').click()
    fila.click()
    expect(p.locator('#av-alarma-ap')).to_have_value('AM')
    expect(p.locator('[data-av-dia="4"]')).to_have_attribute('aria-pressed','true')
    p.locator('#av-alarma-ap').select_option('PM')
    p.locator('#av-repetir').select_option('una')
    texto.fill('Repasar los apuntes')
    p.context.set_offline(True)
    guardar.click()
    expect(estado).to_contain_text('Conéctate')
    expect(texto).to_have_value('Repasar los apuntes')
    p.context.set_offline(False)
    guardar.click()
    expect(estado).to_contain_text('actualizado')
    expect(fila).to_have_count(1)
    expect(fila).to_contain_text('12:05 PM')
    editado, = dispositivos[-1]['prefs']['personales']
    assert editado['id'] == a['id'] and editado['hora'] == '12:05' and not editado['dias']
    p.locator('#av-probar-tel').click()
    expect(estado).to_contain_text('enviada')
    assert p.evaluate('[pedir,pruebas]') == [0,1]
    fila.click()
    p.locator('#av-eliminar').click()
    p.locator('#av-eliminar').click()
    expect(estado).to_contain_text('eliminada')
    assert dispositivos[-1]['prefs']['personales'] == []
    p.reload()
    p.locator('#av-campana').click()
    expect(fila).to_have_count(0)


def activar_agenda_web(p, dispositivos):
    activar = p.locator('#av-web-on')
    prueba = p.locator('#av-probar-tel')
    expect(activar).to_be_in_viewport()
    expect(prueba).to_be_hidden()
    assert p.evaluate('pedir') == 0
    p.locator('#av-texto').fill('Conservar este borrador')
    activar.click()
    expect(p.locator('#av-web-estado')).to_contain_text('Activos en este dispositivo')
    expect(p.locator('#av-texto')).to_have_value('Conservar este borrador')
    expect(activar).to_be_hidden()
    prueba.click()
    expect(p.locator('#av-personal-estado')).to_contain_text('enviada')
    assert p.evaluate('[pedir,pruebas]') == [1,1]
    assert dispositivos[-1]['prefs']['agenda'] is True
    assert dispositivos[-1]['prefs']['manana'] is False
    p.locator('#av-ajustes').click()
    p.locator('#av-max').select_option('7')
    p.locator('[data-k=agenda]').uncheck()
    p.locator('[data-k=habitos]').check()
    p.locator('#av-ok').click()
    p.locator('#av-campana').click()
    activar.click()
    expect(activar).to_be_hidden()
    prefs = dispositivos[-1]['prefs']
    assert prefs['agenda'] and prefs['habitos'] and prefs['max'] == 7
    assert p.evaluate('pedir') == 1


def verificar(browser, ancho, modo):
    errores, dispositivos = [], []
    def responder(r):
        ruta = urlparse(r.request.url).path
        if r.request.url == APP:
            return r.fulfill(body=HTML, content_type='text/html')
        if ruta == '/plan-avisos.mjs':
            return r.fulfill(body=PLAN, content_type='text/javascript')
        if ruta == '/rest/v1/op_push_config':
            return r.fulfill(json=[{'public_key':'A' * 87}])
        if ruta == '/rest/v1/op_push_devices':
            if r.request.method == 'POST':
                dispositivos.append(r.request.post_data_json)
            else:
                assert r.request.method == 'DELETE'
                dispositivos.clear()
            return r.fulfill(json={})
        return r.fulfill(json=[] if '/rest/v1/' in ruta else {})

    ctx = browser.new_context(viewport={'width':ancho,'height':844}, service_workers='block',
                              timezone_id="America/Caracas",color_scheme='dark')
    p = ctx.new_page()
    p.set_default_timeout(12000)
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.route('**/*', responder)
    p.clock.set_fixed_time('2026-12-12T11:29:55Z')
    if modo in ('push', 'bloqueado', 'personal', 'agenda', 'ios'):
        sesion = json.dumps({'uid':UID, 'access_token':UID, 'expires_at':4102444800000})
        p.add_init_script('localStorage.setItem("habit-auth", '+json.dumps(sesion)+')')
        p.add_init_script("""window.pedir=0;window.pruebas=0;window.bajas=0;
        window.PushManager = class {};
        window.Notification = {permission:sessionStorage.permiso||'default', requestPermission:async()=>{
          ++pedir;return sessionStorage.permiso=Notification.permission='granted'}};
        const sub={toJSON:()=>({endpoint:'https://fcm.googleapis.com/fake', keys:{p256dh:'a'.repeat(87),auth:'b'.repeat(22)}}),
          unsubscribe:async()=>{bajas++;return true}};
        const reg={pushManager:{getSubscription:async()=>sessionStorage.sub?sub:null,subscribe:async()=>{sessionStorage.sub=1;return sub}},
          showNotification:async()=>{pruebas++},addEventListener:()=>{}};
        Object.defineProperty(navigator,'serviceWorker',{value:{ready:Promise.resolve(reg),register:async()=>reg,
          addEventListener:()=>{},getRegistration:async()=>reg}})""")
        if modo == 'bloqueado':
            p.add_init_script("Notification.permission='denied'")
        if modo == 'agenda':
            p.add_init_script("Object.defineProperty(navigator,'userAgent',{value:'Android Chrome'})")
        if modo == 'ios':
            p.add_init_script("Object.defineProperty(navigator,'userAgent',{value:'iPhone Safari'})")
    if modo == 'android':
        p.add_init_script('''Object.defineProperty(navigator,'userAgent',{value:'Android OrgPersonalAndroid/1.0'});
        window.alarmas = new Map();
        window.OrgAndroid = {avisosPermitidos:()=>true,programarAviso:(id,t)=>alarmas.set(id,t),
          cancelarAviso:id=>alarmas.delete(id),avisoDado:()=>false};''')
    if modo == 'app':
        p.add_init_script("window.Notification = {permission:'default'}")
    p.goto(APP)
    p.locator('[data-tdn=prioridades]').click()
    expect(p.locator('#av-campana')).to_be_in_viewport(ratio=1)
    assert p.locator('#av-campana').evaluate("""b => {
        const area = id => document.getElementById(id).getBoundingClientRect();
        return area('abrir-finanzas').right <= b.getBoundingClientRect().left &&
               b.getBoundingClientRect().right <= area('open-ajustes').left;
    }""")
    p.locator('[data-tdn=inicio]').click()
    p.locator('#av-campana').click()
    expect(p.locator('#av-personal')).to_be_visible()
    if modo in ('personal', 'agenda', 'ios'):
        if modo == 'personal':
            crear_personal(p, dispositivos)
        else:
            if modo == 'ios':
                expect(p.locator('#av-web-estado')).to_contain_text('Añadir a pantalla de inicio')
                expect(p.locator('#av-web-on')).to_be_hidden()
                p.locator('#av-vuelve').click()
                p.evaluate("Object.defineProperty(navigator,'standalone',{value:true})")
                p.locator('#av-campana').click()
            activar_agenda_web(p, dispositivos)
        assert not errores, errores
        print(ancho, modo, 'OK', flush=True)
        ctx.close()
        return
    if modo == 'bloqueado':
        expect(p.locator('#av-programar')).to_be_disabled()
        expect(p.locator('#av-personal')).to_contain_text('bloqueadas')
        expect(p.locator('#av-web-on')).to_be_hidden()
    if modo == 'android':
        expect(p.locator('#av-web-agenda')).to_have_count(0)
    if modo == 'app':
        expect(p.locator('#av-web-agenda #av-iniciar')).to_be_visible()
    p.locator('#av-ajustes').click()
    expect(p.locator('#av-on')).to_be_visible()
    assert p.locator('.av-panel').evaluate('e=>e.scrollWidth<=e.clientWidth+1')
    if modo in ('push', 'bloqueado'):
        assert p.evaluate('pedir') == 0
    p.locator('#av-max').select_option('5')
    p.locator('.av-panel [data-k=habitos]').uncheck()
    if modo == 'push':
        p.locator('#av-hora-h').select_option('12')
        p.locator('#av-hora-m').select_option('07')
        expect(p.locator('#av-hora')).to_have_value('00:07')
        p.locator('#av-hora-ap').select_option('PM')
        expect(p.locator('#av-hora')).to_have_value('12:07')
    if modo == 'android':
        p.locator('#av-agenda-nativa').check()
    p.locator('#av-on').click()
    expect(p.locator('#av-test')).to_be_visible()
    p.locator('#av-test').click()
    expect(p.locator('#av-err')).to_contain_text('aviso' if modo!='push' else 'Prueba')
    if modo == 'android':
        p.wait_for_function("[...alarmas.keys()].some(k=>k.startsWith('su|op|') && k.endsWith('resumen'))")
        # La agenda exacta no programa el sueño. El plan de avisos debe mantenerlo.
        assert p.evaluate("[...alarmas.keys()].filter(k=>k.endsWith('|dormir')).length === 1")
        assert p.evaluate("alarmas.has('agenda|prueba')")
        p.locator('#av-off').click()
        expect(p.locator('#av-on')).to_be_visible()
        assert p.evaluate("![...alarmas.keys()].some(k=>k.endsWith('resumen'))")
        assert not errores, errores
        print(ancho, modo, 'OK', flush=True)
        ctx.close()
        return
    if modo == 'push':
        assert p.evaluate('[pedir,pruebas]') == [1,1]
        assert dispositivos[-1]['user_id'] == UID and dispositivos[-1]['tz'] == 'America/Caracas'
        assert dispositivos[-1]['prefs']['max'] == 5 and not dispositivos[-1]['prefs']['habitos']
        assert dispositivos[-1]['prefs']['hora'] == '12:07'
        p.locator('#av-ok').click()
        expect(p.locator('#sheet')).to_be_hidden()
        p.reload()
        p.locator('#av-campana').click()
        p.locator('#av-ajustes').click()
        expect(p.locator('#av-max')).to_have_value('5')
        expect(p.locator('#av-hora-h')).to_have_value('12')
        expect(p.locator('#av-hora-m')).to_have_value('07')
        expect(p.locator('#av-hora-ap')).to_have_value('PM')
        expect(p.locator('.av-panel [data-k=habitos]')).not_to_be_checked()
        p.locator('#av-off').click()
        expect(p.locator('#av-on')).to_be_visible()
        assert p.evaluate('bajas') == 1 and not dispositivos
    elif modo == 'bloqueado':
        assert p.evaluate('pedir') == 0 and not dispositivos
    else:
        p.locator('#av-x').click()
        p.clock.set_fixed_time('2026-12-12T11:30:01Z')
        p.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
        expect(p.locator('#av-local')).to_be_visible()
        p.locator('#av-cerrar-local').click()
        p.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
        expect(p.locator('#av-local')).to_be_hidden()
        p.locator('#ini-foco [data-foco=add]').click()
        p.locator('#qa-in').fill('Revisar el cuaderno hoy')
        p.locator('[data-qc=tipo]').click()
        p.locator('[data-qa-elegir=tarea]').click()
        p.locator('[data-qc=dia]').click()
        p.locator('[data-qa-dia="1"]').click()
        expect(p.locator('[data-qc=dia]')).to_contain_text('Mañana')
        p.locator('[data-qc=min]').click()
        p.locator('[data-qm="25"]').click()
        expect(p.locator('[data-qc=min]')).to_contain_text('25')
    assert not errores, errores
    print(ancho, modo, 'OK', flush=True)
    ctx.close()

if __name__ == '__main__':
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=which('chromium'))
        for tipo, w in [('agenda',320),('ios',390),('personal',320),('android',390),('app',320),('push',390),('bloqueado',1280)]:
            verificar(b, w, tipo)
        b.close()
