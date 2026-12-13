"""Migración de datos del dispositivo y cierre de avisos entre cuentas. Todo el tráfico se simula."""
from pathlib import Path
from shutil import which
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
APP = 'https://app.test/?v=ia'


def comprobar(browser):
    errores, bajas = [], []

    def responder(r):
        req, url = r.request, urlsplit(r.request.url)
        if req.url == APP:
            return r.fulfill(body=HTML, content_type='text/html')
        if req.method == 'OPTIONS':
            return r.fulfill(status=204, headers={'access-control-allow-origin': '*',
                             'access-control-allow-headers': '*', 'access-control-allow-methods': '*'})
        if url.path == '/rest/v1/op_push_devices' and req.method == 'DELETE':
            bajas.append((req.headers['authorization'], parse_qs(url.query)))
        if url.path == '/rest/v1/estados' and 'privado-' in (req.post_data or ''):
            errores.append('Una copia de la cuenta incluyó datos auxiliares del dispositivo')
        return r.fulfill(json=[] if url.path.startswith('/rest/v1/') else {})

    ctx = browser.new_context(timezone_id='America/Caracas', service_workers='block')
    ctx.route('**/*', responder)
    p = ctx.new_page()
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.clock.set_fixed_time('2026-12-15T15:00:00Z')
    p.add_init_script("""{
      if (!sessionStorage.preparado) {
        sessionStorage.preparado = '1';
        const poner = (k,v) => localStorage.setItem(k, JSON.stringify(v));
        poner('habit-auth', {uid:'ana', access_token:'a', expires_at:4102444800000});
        poner('habit-gtasks', {token:'privado-google', exp:1});
        poner('rumbo-claude', {key:'privado-clave'});
        poner('rumbo-chat', {dia:'2026-12-15', msgs:[{role:'user', content:'privado-mensaje'}]});
        poner('rumbo-cx-hist', [{s:'google', k:'ren', txt:'privado-historial'}]);
        poner('rumbo-notion', {token:'privado-notion'});
        poner('rumbo-avisos', {uid:'ana', on:true, modo:'push', antesApp:15});
        poner('tz-run', {fase:'accion', espera:true, sid:'privado-temporizador'});
      }
    }""")
    p.goto(APP)
    expect(p.locator('#ia-chat')).to_contain_text('privado-mensaje')
    assert p.evaluate("""() => {
      const claves = ['habit-gtasks','rumbo-claude','rumbo-chat','rumbo-cx-hist','rumbo-notion','rumbo-avisos','tz-run'];
      return claves.every(k => !localStorage.getItem(k)) && gCfg().token === 'privado-google'
        && tzApi.run()?.sid === 'privado-temporizador'
        && ntaOpc.hist().some(x => x.txt === 'privado-historial')
        && JSON.parse(localStorage.getItem('rumbo-notion-local:ana')).token === 'privado-notion';
    }""")
    p.evaluate("""() => {
      const sub = {endpoint:'https://push.test/a', unsubscribe:async () => {sessionStorage.baja='1'; return true}};
      const reg = {scope:'https://app.test/',pushManager:{getSubscription:async () => sub},
        getNotifications:async () => [{close:() => sessionStorage.cerrado='1'}]};
      Object.defineProperty(navigator,'serviceWorker',{value:{getRegistration:async () => reg}});
    }""")
    with p.expect_event('domcontentloaded', timeout=30000):
        p.evaluate('void signOut()')
    assert bajas == [('Bearer a', {'user_id':['eq.ana'], 'endpoint':['eq.https://push.test/a']})], bajas
    assert p.evaluate("!auth && sessionStorage.baja==='1' && sessionStorage.cerrado==='1'")
    assert p.evaluate("""() => {
      saveAuth({uid:'leo',access_token:'b',expires_at:4102444800000});
      return auth.uid==='leo' && !gCfg().token && !tzApi.run() && !ntaOpc.hist().length
        && !localStorage.getItem('rumbo-notion-local:leo') && !localStorage.getItem('rumbo-claude:leo')
        && !localStorage.getItem('rumbo-chat:leo') && !localStorage.getItem('rumbo-avisos:leo');
    }""")
    p.reload()
    expect(p.locator('#ia-k')).to_be_visible()
    expect(p.locator('#ia-chat')).to_have_count(0)
    assert not errores, errores
    ctx.close()
    print('Claves, chat, temporizador, conexiones y baja de avisos aislados por cuenta.', flush=True)


if __name__ == '__main__':
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=which('chromium'))
        try:
            comprobar(b)
        finally:
            b.close()
