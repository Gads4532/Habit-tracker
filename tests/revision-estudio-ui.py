"""Lector de ejercicios con cuenta, índice y páginas ficticios. Todo el tráfico se simula."""
from base64 import b64encode
import json
from pathlib import Path
from shutil import which
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright


ROOT = Path(__file__).resolve().parents[1]
APP = 'https://app.test/?v=estudio'
CUENTA = '00000000-0000-4000-8000-000000000001'
INDICE = {
    'titulo': 'Ejercicios de prueba', 'autor': 'Prueba', 'inicio': 12, 'fin': 13,
    'plan': 'Álgebra', 'capitulos': {'1': 'Rectas'},
    'grupos': [{'icono': '1', 'nombre': 'Álgebra', 'detalle': 'Primer parcial', 'ids': ['1.1']}],
    'secciones': [{'id': '1.1', 'name': 'Pendientes', 'start': 12, 'end': 13,
                   'ex': [{'n': 1, 'p': 12, 'x': .10, 'y': .20},
                          {'n': 2, 'p': 13, 'x': .10, 'y': .20}]}],
}


def probar(browser, ancho):
    errores = []
    p = browser.new_page(viewport={'width': ancho, 'height': 820}, has_touch=True, is_mobile=True,
                         timezone_id='America/Caracas', service_workers='block')
    p.set_default_timeout(20000)
    p.on('pageerror', lambda e: errores.append(str(e)))
    # Dos páginas de distinto ancho para comprobar qué ejercicio se abrió al volver.
    imagenes = p.evaluate("""() => [12,13].map((pagina,i) => {
        const c = document.createElement('canvas'), ctx = c.getContext('2d');
        c.width = 300 + pagina; c.height = 440;
        ctx.fillStyle = 'white'; ctx.fillRect(0,0,c.width,c.height);
        ctx.fillStyle = 'black'; ctx.font = '16px sans-serif';
        ctx.fillText((i+1) + '. Halla la pendiente de y = ' + (i+2) + 'x.',32,100);
        return c.toDataURL('image/png').split(',')[1];
    })""")

    def responder(r):
        url = urlsplit(r.request.url)
        if url.netloc == 'app.test' and url.path == '/':
            return r.fulfill(body=(ROOT / 'index.html').read_bytes(), content_type='text/html')
        if url.netloc == 'app.test' and url.path in ('/revision-estudio.mjs', '/plan-avisos.mjs'):
            return r.fulfill(body=(ROOT / url.path[1:]).read_bytes(), content_type='text/javascript')
        if url.path == '/rest/v1/estudio_material':
            q = parse_qs(url.query)
            assert r.request.headers.get('authorization') == 'Bearer ' + CUENTA
            assert q['user_id'] == ['eq.' + CUENTA] and q['curso'] == ['eq.demo']
            clave = q['clave'][0].removeprefix('eq.')
            if clave == 'indice':
                contenido = b64encode(json.dumps(INDICE, ensure_ascii=False).encode()).decode()
            elif clave in ('p12', 'p13'):
                contenido = imagenes[int(clave[-2:]) - 12]
            else:
                return r.fulfill(json=[])
            return r.fulfill(json=[{'contenido': contenido}])
        return r.fulfill(json=[] if '/rest/v1/' in url.path else {})

    p.route('**/*', responder)
    p.clock.set_fixed_time('2026-09-10T07:00:00-04:00')
    sesion = json.dumps({'uid': CUENTA, 'access_token': CUENTA, 'expires_at': 4102444800000})
    p.add_init_script('localStorage.setItem("habit-auth",' + json.dumps(sesion) + ')')
    p.goto(APP)
    ruta = p.evaluate("""() => {
        const r = est.crear({materiaNombre:'Álgebra',nombre:'Rectas',fecha:'2026-09-12',
          metaTipo:'ambas',metaEj:2,meta:{min:80},temas:[{t:'Pendientes'}],
          config:{horaPref:'09:00',minDia:40,bloqueMin:40,vispera:'normal',repasos:false}});
        state.enfoque.revisionEstudio = {demo:{nombre:'Álgebra',ruta:r.id,total:2,mod:Date.now(),hechos:{}}};
        save(); renderAll(); est.abrir(r.id);
        return r.id;
    }""")
    p.locator('#eu-medalla').click()
    p.locator('#med-fin').click()

    lector = p.locator('revision-privada')

    def pagina(n):
        expect(lector.locator('header')).to_contain_text(f'Ejercicio {n - 11} · 1.1')
        imagen = lector.locator('.hoja img').first
        expect(imagen).to_be_visible()
        expect(imagen).to_have_js_property('naturalWidth', 300 + n)
        expect(lector.locator('[data-a=hecho]')).to_be_visible()
        assert lector.locator('dialog').evaluate('el => el.scrollWidth <= el.clientWidth + 1')

    estudio = p.locator('#view-estudio [data-revisar=demo]')
    expect(estudio).to_contain_text('0 de 2')
    estudio.click()
    continuar = lector.locator('[data-a=seguir]')
    expect(continuar).to_contain_text('Ej. 1')
    continuar.click()
    pagina(12)
    lector.locator('[data-a=hecho]').click()
    expect(lector.locator('[data-a=hecho]')).to_have_attribute('aria-pressed', 'true')
    lector.locator('[data-a=cerrar]').click()
    expect(lector).to_have_count(0)
    expect(estudio).to_contain_text('1 de 2')
    p.reload()
    p.evaluate("document.querySelector('[data-view=agenda]').click()")
    agenda = p.locator('#view-agenda [data-revisar=demo]')
    expect(agenda).to_contain_text('1 de 2')
    assert p.evaluate("""id => {
        const marcas = state.enfoque.revisionEstudio.demo.hechos;
        const real = est.real(id);
        return [Object.keys(marcas),marcas['1.1-1']?.d,est.ejInfo(id).hechos,real.ej,real.min];
    }""", ruta) == [['1.1-1'], '2026-09-10', 1, 1, 0]
    agenda.click()
    pagina(13)
    lector.locator('[data-a=cerrar]').click()
    expect(lector).to_have_count(0)
    assert not errores, errores
    print(ancho, 'Lectura, marca, recarga y continuación desde Agenda verificadas', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw, pw.chromium.launch(executable_path=which('chromium')) as browser:
        for ancho in [320, 390]:
            probar(browser, ancho)
