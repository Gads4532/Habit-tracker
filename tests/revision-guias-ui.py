"""Prueba de guías completas en dos días. Cuenta, material y red simulados."""
from base64 import b64encode
import json
from pathlib import Path
from shutil import which
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright


ROOT = Path(__file__).resolve().parents[1]
CUENTA = '00000000-0000-4000-8000-000000000002'
DIA1, DIA2 = '2026-09-10', '2026-09-11'
INDICE = {
    'titulo': 'Curso de prueba', 'inicio': 1, 'fin': 3, 'guias': {'D1': 2},
    'archivos': [
        {'archivo': 'a', 'tema': 'Conteo', 'tipo': 'Teoría', 'nombre': 'Apuntes de conteo',
         'start': 1, 'end': 1},
        {'archivo': 'b', 'tema': 'Conteo', 'tipo': 'Guía', 'nombre': 'Práctica de conteo',
         'start': 2, 'end': 3},
    ],
    'grupos': [{'icono': '1', 'nombre': 'Conteo', 'detalle': 'Prácticas', 'ids': ['D1']}],
    'secciones': [{'id': 'D1', 'name': 'Contar fichas', 'start': 2, 'end': 3,
                   'ex': [{'n': 1, 'p': 2, 'x': .10, 'y': .20},
                          {'n': 2, 'p': 3, 'x': .10, 'y': .20}]}],
    'evaluacion': {'titulo': 'Prueba de conteo', 'fecha': '14 de septiembre', 'fuente': 'Plan de prueba',
                   'temas': [{'ids': ['D1'], 'nombre': 'Conteo', 'detalle': 'Fichas de colores'}]},
}


def probar(browser, ancho):
    errores = []
    p = browser.new_page(viewport={'width': ancho, 'height': 820}, has_touch=True, is_mobile=True,
                         timezone_id='America/Caracas', service_workers='block')
    p.on('pageerror', lambda e: errores.append(str(e)))
    datos = p.evaluate("""() => Object.fromEntries(
        ['Apuntes', '1. Cuenta dos fichas.', '2. Cuenta tres fichas.'].map((texto,i) => {
            const c = document.createElement('canvas'), ctx = c.getContext('2d');
            c.width = 301+i; c.height = 440;
            ctx.fillStyle = 'white'; ctx.fillRect(0,0,c.width,c.height);
            ctx.fillStyle = 'black'; ctx.fillText(texto,30,96);
            return ['p'+(i+1), c.toDataURL('image/png').split(',')[1]];
        }))""")
    datos['indice'] = b64encode(json.dumps(INDICE, ensure_ascii=False).encode()).decode()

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
            return r.fulfill(json=[{'contenido': datos[clave]}])
        return r.fulfill(json=[] if '/rest/v1/' in url.path else {})

    p.route('**/*', responder)
    p.clock.set_fixed_time(DIA1 + 'T09:00:00-04:00')
    sesion = json.dumps({'uid': CUENTA, 'access_token': CUENTA, 'expires_at': 4102444800000})
    p.add_init_script('localStorage.setItem("habit-auth",' + json.dumps(sesion) + ')')
    p.goto('https://app.test/?v=estudio')
    ruta = p.evaluate("""() => {
        const r = est.crear({materiaNombre:'Conteo',nombre:'Práctica',fecha:'2026-09-14',
          metaTipo:'ambas',metaEj:1,meta:{min:80},temas:[{t:'Fichas'}],
          config:{horaPref:'10:00',minDia:40,bloqueMin:40,vispera:'normal',repasos:false,
                  unidadEj:'documentos de ejercicios'}});
        state.enfoque.revisionEstudio = {demo:{nombre:'Conteo',ruta:r.id,total:2,
            guias:{D1:2},mod:Date.now(),hechos:{}}};
        save(); renderAll();
        return r.id;
    }""")
    lector = p.locator('revision-privada')
    estudio = p.locator('#view-estudio [data-revisar=demo]')
    hecho = lector.locator('[data-a=hecho]')

    def progreso(fechas, documentos):
        expect(estudio).to_contain_text(f'{documentos} de 1')
        estado = p.evaluate("""id => {
            const m = state.enfoque.revisionEstudio.demo.hechos, real = est.real(id);
            return [[m['D1-1']?.d || '', m['D1-2']?.d || ''],
                    est.ejInfo(id).hechos, real.ej, real.min, real.bloques, real.sesiones];
        }""", ruta)
        assert estado == [fechas, documentos, documentos, 0, 0, 0], estado

    def alternar(n, antes):
        expect(lector.locator('header')).to_contain_text(f'Ejercicio {n} · D1')
        expect(lector.locator('.hoja img')).to_have_js_property('naturalWidth', 301 + n)
        expect(hecho).to_have_attribute('aria-pressed', str(antes).lower())
        hecho.click()
        expect(hecho).to_have_attribute('aria-pressed', str(not antes).lower())
        lector.locator('[data-a=cerrar]').click()
        expect(lector).to_have_count(0)

    progreso(['', ''], 0)
    estudio.click()
    lector.locator('[data-a=archivos]').click()
    archivos = lector.locator('[data-archivo]')
    expect(archivos).to_have_count(2)
    expect(archivos.nth(0)).to_contain_text('Apuntes de conteo')
    expect(archivos.nth(1)).to_contain_text('Práctica de conteo')
    archivos.nth(1).click()
    expect(lector.locator('.hoja img')).to_have_js_property('naturalWidth', 302)
    expect(lector.locator('[data-a=menosPagina]')).to_be_disabled()
    lector.locator('[data-a=masPagina]').click()
    expect(lector.locator('.hoja img')).to_have_js_property('naturalWidth', 303)
    expect(lector.locator('[data-a=masPagina]')).to_be_disabled()
    lector.locator('[data-a=archivos]').click()
    lector.locator('[data-a=inicio]').click()
    lector.locator('[data-a=evaluacion]').click()
    expect(lector.locator('main')).to_contain_text('Prueba de conteo')
    lector.locator('[data-tema="0"]').click()
    lector.locator('[data-n="1"]').click()
    alternar(1, False)
    progreso([DIA1, ''], 0)

    p.clock.set_fixed_time(DIA2 + 'T09:00:00-04:00')
    p.reload()
    progreso([DIA1, ''], 0)
    estudio.click()
    lector.locator('[data-a=seguir]').click()
    alternar(2, False)
    progreso([DIA1, DIA2], 1)
    p.reload()
    progreso([DIA1, DIA2], 1)
    estudio.click()
    expect(lector.locator('.hero')).to_contain_text('1 de 1')
    lector.locator('[data-tema="0"]').click()
    lector.locator('[data-n="1"]').click()
    alternar(1, True)
    progreso(['', DIA2], 0)
    p.reload()
    progreso(['', DIA2], 0)
    assert not errores, errores
    print(ancho, 'Material, evaluación, guía en dos días, persistencia y reversión sin minutos', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw, pw.chromium.launch(executable_path=which('chromium')) as browser:
        for ancho in [320, 390]:
            probar(browser, ancho)
