"""Emociones en dos dispositivos y cambio de cuenta con la nube simulada."""
import json
from pathlib import Path
from shutil import which
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
APP = 'https://app.test/?v=emociones'
ANA = '00000000-0000-4000-8000-000000000001'
LEO = '00000000-0000-4000-8000-000000000002'


def probar(browser):
    filas, errores = {}, []
    revision = 0

    def api(r):
        nonlocal revision
        req, url = r.request, urlsplit(r.request.url)
        if req.url == APP:
            return r.fulfill(body=HTML, content_type='text/html')
        if url.path != '/rest/v1/estados':
            return r.fulfill(json=[] if '/rest/v1/' in url.path else {})
        uid = req.headers['authorization'].removeprefix('Bearer ')
        assert uid in (ANA, LEO)
        if req.method == 'POST':
            assert req.post_data_json['user_id'] == uid
            assert uid == ANA or not any(req.post_data_json['data'].get(k)
                                         for k in ('emociones', 'pizarrasEmociones'))
            revision += 1
            filas[uid] = dict(req.post_data_json, updated_at=f'2026-12-15T15:00:00.{revision:03}Z')
        else:
            assert parse_qs(url.query)['user_id'] == ['eq.' + uid]
        return r.fulfill(json=[filas[uid]] if uid in filas else [])

    def sincronizada(p):
        p.wait_for_function('nubeLista && !writing && !dirty && !pending')
        expect(p.get_by_role('heading', name='Emociones', level=1)).to_be_visible()

    def abrir(ancho):
        p = browser.new_page(viewport={'width': ancho, 'height': 850}, has_touch=ancho < 600,
                             timezone_id='America/Caracas', service_workers='block')
        p.on('pageerror', lambda e: errores.append(str(e)))
        p.route('**/*', api)
        p.clock.set_fixed_time('2026-12-15T15:00:00Z')
        sesion = json.dumps(dict(uid=ANA, access_token=ANA, expires_at=4102444800000))
        p.add_init_script('localStorage["habit-auth"] ??= ' + json.dumps(sesion))
        p.goto(APP)
        sincronizada(p)
        return p

    movil = abrir(390)
    registro, pizarra = movil.evaluate("""() => {
        const inicio = Date.now()-5000;
        const b = {id:crypto.randomUUID(), creado:inicio, cambiado:inicio, nombre:'Reflexión',
            privadaEmociones:true, els:[{id:'n1', t:'nota', x:0, y:0, w:170, h:110, c:0, txt:'Idea'}]};
        const r = {id:crypto.randomUUID(), creado:inicio, mod:inicio, pizarraId:b.id,
            tipos:['Tristeza'], sentimiento:'Zafiro', motivo:'Cambio', accion:'Hablar', solucion:''};
        state.pizarrasEmociones.push(b);
        state.emociones.push(r);
        save();
        return [r,b];
    }""")
    sincronizada(movil)
    assert filas[ANA]['data']['emociones'] == [registro]
    assert filas[ANA]['data']['pizarrasEmociones'] == [pizarra]
    assert movil.evaluate("""uid => Object.keys(localStorage).filter(k =>
        localStorage[k].includes('Zafiro')).every(k => k.endsWith(':' + uid)) &&
        JSON.parse(localStorage['habit-tracker-v1:' + uid]).emociones.length === 1""", ANA)
    laptop = abrir(1366)
    assert laptop.evaluate('state.emociones') == [registro]
    assert laptop.evaluate('state.pizarrasEmociones') == [pizarra]

    # La edición local es más reciente aunque el otro dispositivo guardó el documento después.
    cambio, lienzo = laptop.evaluate("""() => {
        Object.assign(state.emociones[0], {solucion:'Acuerdo', mod:Date.now()-1000});
        state.pizarrasEmociones[0].els[0].txt = 'Nueva idea';
        state.pizarrasEmociones[0].cambiado = Date.now()-1000;
        state.cambiado = Date.now()-1000;
        nocheGuardarLocal(true);
        return [state.emociones[0], state.pizarrasEmociones[0]];
    }""")
    segundo = movil.evaluate("""() => {
        const r = {id:crypto.randomUUID(), tipos:['Alegría'], sentimiento:'Jade', motivo:'',
                   accion:'', solucion:'', creado:Date.now(), mod:Date.now()};
        state.emociones.push(r);
        save();
        return r;
    }""")
    sincronizada(movil)
    laptop.evaluate('window.nubePull()')
    sincronizada(laptop)
    combinados = laptop.evaluate('state.emociones')
    assert len(combinados) == 2 and segundo in combinados and cambio in combinados
    assert filas[ANA]['data']['emociones'] == combinados
    assert filas[ANA]['data']['pizarrasEmociones'] == [lienzo]
    assert not laptop.evaluate('state.enfoque.pizarras.some(b => b.privadaEmociones)')

    # Una copia anterior en la laptop no puede recuperar un registro ya borrado.
    movil.evaluate('window.nubePull()')
    sincronizada(movil)
    assert movil.evaluate('state.pizarrasEmociones') == [lienzo]
    movil.evaluate("""id => {
        state.emociones = state.emociones.filter(r => r.id !== id);
        forget(id);
        save();
    }""", segundo['id'])
    sincronizada(movil)
    laptop.evaluate('window.nubePull()')
    sincronizada(laptop)
    assert laptop.evaluate('state.emociones') == filas[ANA]['data']['emociones'] == [cambio]

    # El cambio de cuenta sin recargar tiene que limpiar también lo escrito sin guardar.
    campo = laptop.locator('#emo-sentimiento')
    campo.fill('Texto de la primera cuenta')
    assert laptop.evaluate('uid => saveAuth({uid, access_token:uid, expires_at:4102444800000})', LEO)
    assert laptop.evaluate('auth.uid') == LEO
    assert laptop.evaluate('state.emociones') == []
    assert laptop.evaluate('state.pizarrasEmociones') == []
    expect(campo).to_have_value('')
    expect(laptop.locator('#view-emociones')).not_to_contain_text('Zafiro')
    laptop.reload()
    sincronizada(laptop)
    assert laptop.evaluate('!state.emociones.length && !state.pizarrasEmociones.length')
    assert not errores, errores
    print('Emociones guardadas, combinadas, borradas y aisladas por cuenta', flush=True)


if __name__ == '__main__':
    with sync_playwright() as pw:
        with pw.chromium.launch(executable_path=which('chromium')) as browser:
            probar(browser)
