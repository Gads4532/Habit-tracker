"""Horarios de desconexión y aviso fijo. Todo el tráfico y ambos teléfonos son simulados."""
import json
from pathlib import Path
from shutil import which
from urllib.parse import urlparse

from playwright.sync_api import expect, sync_playwright


ROOT = Path(__file__).resolve().parents[1]
HTML = (ROOT / 'index.html').read_bytes()
PLAN = (ROOT / 'plan-avisos.mjs').read_bytes()
APP = 'https://app.test/?v=inicio'
AGENDA = 'https://app.test/?v=agenda'
ENLACE = AGENDA + '&avisos=desconexion'
UID = '00000000-0000-4000-8000-000000000001'


def probar(browser, ancho, android):
    envios, errores = [], []

    def responder(r):
        ruta = urlparse(r.request.url).path
        if r.request.url in (APP, AGENDA, ENLACE):
            return r.fulfill(body=HTML, content_type='text/html')
        if ruta == '/plan-avisos.mjs':
            return r.fulfill(body=PLAN, content_type='text/javascript')
        if ruta == '/rest/v1/op_push_config':
            return r.fulfill(json=[{'public_key': 'A' * 87}])
        if ruta == '/rest/v1/op_push_devices':
            if r.request.method == 'POST':
                envios.append(r.request.post_data_json)
            return r.fulfill(json={})
        return r.fulfill(json=[] if '/rest/v1/' in ruta else {})

    movil = ancho < 600
    p = browser.new_page(viewport={'width': ancho, 'height': 820}, has_touch=movil,
                         is_mobile=movil, timezone_id='America/Caracas', service_workers='block',
                         color_scheme='dark' if android else 'light')
    p.set_default_timeout(8000)
    p.route('**/*', responder)
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.clock.set_fixed_time('2026-12-11T21:00:00-04:00')  # Viernes.
    if android:
        p.add_init_script("""Object.defineProperty(navigator,'userAgent',{value:'Android OrgPersonalAndroid/1.0'});
        window.OrgAndroid = {
          avisosPermitidos:()=>true, canalDesconexionPermitido:()=>true, avisoExacto:()=>true,
          programarAviso:()=>{}, cancelarAviso:()=>{}, avisoDado:()=>false,
          configurarDesconexion:json=>{
            if(json) sessionStorage.altas=Number(sessionStorage.altas||0)+1;
            sessionStorage.nativa=json; return true;
          }
        }""")
    else:
        sesion = json.dumps({'uid': UID, 'access_token': UID, 'expires_at': 4102444800000})
        p.add_init_script('localStorage.setItem("habit-auth",' + json.dumps(sesion) + ')')
        p.add_init_script("""window.PushManager = class {};
        window.Notification = {permission:sessionStorage.permiso||'default',requestPermission:async()=>{
          sessionStorage.pedidos=Number(sessionStorage.pedidos||0)+1;
          return sessionStorage.permiso=Notification.permission='granted';
        }};
        const sub={toJSON:()=>({endpoint:'https://fcm.googleapis.com/fake',
          keys:{p256dh:'a'.repeat(87),auth:'b'.repeat(22)}}),
          unsubscribe:async()=>{sessionStorage.removeItem('sub');return true}};
        const reg={pushManager:{getSubscription:async()=>sessionStorage.sub?sub:null,
          subscribe:async()=>{sessionStorage.sub=1;return sub}},showNotification:async(titulo,op)=>{
            sessionStorage.aviso=JSON.stringify({titulo,...op});
            sessionStorage.entregas=1+Number(sessionStorage.entregas||0);
          },
          getNotifications:async()=>[],active:{postMessage:()=>{}},addEventListener:()=>{}};
        Object.defineProperty(navigator,'serviceWorker',{value:{ready:Promise.resolve(reg),
          register:async()=>reg,addEventListener:()=>{},getRegistration:async()=>reg}})""")

    def pulsar(selector):
        el = p.locator(selector)
        el.tap() if movil else el.click()

    def hora(fila, inicio, fin):
        pulsar(f'[data-dc-hora="{fila}"]')
        for campo, valor in [('inicio', inicio), ('fin', fin)]:
            h, m = valor.split(':')
            p.locator(f'#dc-{campo}-h').select_option(str(int(h) % 12 or 12))
            p.locator(f'#dc-{campo}-m').select_option(m)
            p.locator(f'#dc-{campo}-ap').select_option('PM' if int(h) >= 12 else 'AM')
        assert p.locator('#dc-panel').evaluate('e=>e.scrollWidth<=e.clientWidth+1')

    def momento(dia, hora):
        p.clock.set_fixed_time(f'2026-12-{dia}T{hora}:00-04:00')
        p.evaluate("document.dispatchEvent(new Event('visibilitychange'))")

    def verificar(dias):
        prefs = p.evaluate("JSON.parse(localStorage.getItem(claveCuenta('rumbo-avisos'))).prefs")
        assert prefs['max'] == 3
        if android:
            assert not envios
            config = p.evaluate("JSON.parse(sessionStorage.nativa)")
        else:
            assert envios[-1]['user_id'] == UID and envios[-1]['tz'] == 'America/Caracas'
            assert envios[-1]['prefs']['max'] == 3
            config = envios[-1]['prefs']['desconexion']
            assert config['desde'] == p.evaluate('Date.now()')
            assert p.evaluate("Number(sessionStorage.pedidos)") == 1
        for registro in [prefs['desconexion'], config]:
            assert registro['dias'] == dias and registro['antes'] == 30, registro

    p.goto(APP)
    p.evaluate("""localStorage.setItem(claveCuenta('rumbo-avisos'),
        JSON.stringify({uid:auth?.uid||'',prefs:{max:3}}))""")
    fijo = p.locator('#dc-fijo')
    if movil:
        pulsar('#av-campana')
        p.locator('#av-texto').fill('Llevar el cuaderno')
        p.locator('#av-repetir').select_option('dias')
        pulsar('[data-av-dia="4"]')
        pulsar('#dc-abrir')
    else:
        p.goto(ENLACE)
        expect(p.locator('#dc-panel')).to_be_visible()
        expect(p).to_have_url(AGENDA)
    expect(p.locator('#dc-panel [data-dc-hora]')).to_have_count(2)
    hora(0, '22:35', '06:20')
    hora(1, '23:40', '08:00')
    p.locator('#dc-antes').select_option('30')
    if ancho == 320:
        for fila in (0, 1):
            pulsar(f'input[data-dc-dia="{fila}"]')
        pulsar('#dc-guardar')
        expect(p.locator('#dc-estado')).to_contain_text('al menos un día')
        for fila in (0, 1):
            pulsar(f'input[data-dc-dia="{fila}"]')
    assert not envios and not p.evaluate('sessionStorage.pedidos || sessionStorage.nativa')
    pulsar('#dc-guardar')
    expect(p.locator('#av-personal')).to_be_visible()
    expect(p.locator('#av-probar-tel')).to_be_visible()
    if movil:
        expect(p.locator('#av-texto')).to_have_value('Llevar el cuaderno')
        expect(p.locator('[data-av-dia="4"]')).to_have_attribute('aria-pressed', 'true')
    dias = [{'inicio': '22:35', 'fin': '06:20'}] * 5 + [{'inicio': '23:40', 'fin': '08:00'}] * 2
    verificar(dias)
    altas = p.evaluate('Number(sessionStorage.altas)') if android else len(envios)
    assert altas == 1
    p.reload()
    expect(fijo).to_be_hidden()
    momento(11, '22:05')
    expect(fijo).to_be_visible()
    expect(fijo).to_contain_text('30 min')
    expect(fijo).to_contain_text('10:35 PM')
    momento(11, '22:35')
    expect(fijo).to_contain_text('Deja el teléfono')
    expect(fijo).to_contain_text('6:20 AM')
    expect(fijo.locator('button')).to_have_count(0)
    momento(12, '00:01')
    p.reload()
    expect(fijo).to_be_visible()
    expect(fijo).to_contain_text('Deja el teléfono')
    expect(fijo).to_contain_text('6:20 AM')
    assert fijo.evaluate('e=>e.scrollWidth<=e.clientWidth+1')
    momento(12, '06:20')
    expect(fijo).to_be_hidden()

    pulsar('#av-campana')
    pulsar('#dc-abrir')
    expect(p.locator('#dc-antes')).to_have_value('30')
    pulsar('#dc-dias')
    expect(p.locator('#dc-panel [data-dc-hora]')).to_have_count(7)
    if ancho == 1280:
        hora(6, '22:30', '22:20')
        pulsar('#dc-guardar')
        expect(p.locator('#dc-estado')).to_contain_text('se cruza')
    pulsar('input[data-dc-dia="6"]')
    hora(5, '21:10', '07:15')
    pulsar('#dc-guardar')
    expect(p.locator('#av-personal')).to_be_visible()
    dias[5:] = [{'inicio': '21:10', 'fin': '07:15'}, None]
    verificar(dias)
    p.reload()
    momento(12, '21:11')
    expect(fijo).to_be_visible()
    expect(fijo).to_contain_text('7:15 AM')
    pulsar('#av-campana')
    pulsar('#dc-abrir')
    expect(p.locator('input[data-dc-dia="6"]')).not_to_be_checked()
    if not android:
        # Editar a mitad de una franja. El cron ya no enviará ese inicio.
        hora(5, '21:10', '07:25')
        pulsar('#dc-guardar')
        expect(fijo).to_contain_text('7:25 AM')
        aviso = p.evaluate('JSON.parse(sessionStorage.aviso)')
        assert aviso['requireInteraction'] and aviso['data']['desconexion'] == 'inicio'
        p.reload()
        expect(fijo).to_contain_text('7:25 AM')
        pulsar('#av-campana')
        pulsar('#dc-abrir')
        assert p.evaluate('Number(sessionStorage.entregas)') == 1
    pulsar('#dc-quitar')
    expect(p.locator('#av-personal')).to_be_visible()
    expect(fijo).to_be_hidden()
    if android:
        assert not p.evaluate("sessionStorage.nativa")
    else:
        assert not envios[-1]['prefs'].get('desconexion')
        assert p.evaluate('Number(sessionStorage.pedidos)') == 1
    assert not errores, errores
    p.close()
    print(ancho, 'Android' if android else 'Web Push', 'desconexión, recarga y baja', flush=True)


if __name__ == '__main__':
    with sync_playwright() as pw, pw.chromium.launch(executable_path=which('chromium')) as browser:
        for ancho, android in [(320, False), (390, True), (1280, False)]:
            probar(browser, ancho, android)
