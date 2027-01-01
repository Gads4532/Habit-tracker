"""Completar una sección y deshacer solo sus altas. Cuenta y material ficticios."""
from base64 import b64encode
import json
from pathlib import Path
from shutil import which
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
UID = '00000000-0000-4000-8000-000000000004'
HOY = '2026-09-11'
TEMA = 'Media aritmética'
INDICE = {
    'titulo': 'Estadística básica', 'inicio': 1, 'fin': 2, 'guias': {'D1': 10, 'D2': 1},
    'archivos': [{'archivo': 'guia', 'tema': TEMA, 'tipo': 'Guía', 'nombre': TEMA,
                  'start': 1, 'end': 2}],
    'grupos': [{'icono': '1', 'nombre': 'Medias', 'ids': ['D1', 'D2']}],
    'secciones': [
        {'id': 'D1', 'name': TEMA, 'start': 1, 'end': 2,
         'ex': [{'n': i, 'p': 1 if i < 10 else 2, 'x': .1, 'y': .35} for i in range(1, 11)]},
        {'id': 'D2', 'name': 'Media geométrica', 'start': 2, 'end': 2,
         'ex': [{'n': 1, 'p': 2, 'x': .1, 'y': .4}]},
    ]
}


def probar(browser, ancho):
    movil = ancho < 600
    p = browser.new_page(viewport={'width': ancho, 'height': 820}, has_touch=movil,
                         is_mobile=movil, timezone_id='America/Caracas',
                         service_workers='block', color_scheme='dark' if movil else 'light')
    p.set_default_timeout(6000)
    errores = []
    p.on('pageerror', lambda e: errores.append(e.stack))
    indice = b64encode(json.dumps(INDICE).encode()).decode()
    imagen = p.evaluate("document.createElement('canvas').toDataURL().split(',')[1]")

    def responder(r):
        url = urlsplit(r.request.url)
        if url.netloc == 'app.test' and url.path == '/':
            return r.fulfill(body=(ROOT / 'index.html').read_bytes(), content_type='text/html')
        if url.netloc == 'app.test' and url.path in ('/revision-estudio.mjs', '/plan-avisos.mjs'):
            return r.fulfill(body=(ROOT / url.path[1:]).read_bytes(), content_type='text/javascript')
        if url.path == '/rest/v1/estudio_material':
            q = parse_qs(url.query)
            assert q['user_id'] == ['eq.'+UID] and q['curso'] == ['eq.demo']
            return r.fulfill(json=[{'contenido': indice if q['clave'] == ['eq.indice'] else imagen}])
        return r.fulfill(json=[] if '/rest/v1/' in url.path else {})

    p.route('**/*', responder)
    sesion = json.dumps({'uid': UID, 'access_token': UID, 'expires_at': 4102444800000})
    p.add_init_script('localStorage.setItem("habit-auth",' + json.dumps(sesion) + ')')
    p.clock.set_fixed_time(HOY+'T23:05:02.123-04:00')
    p.goto('https://app.test/?v=estudio')
    ruta = p.evaluate("""() => {
        const r=est.crear({materiaNombre:'Estadística básica',nombre:'Práctica',fecha:'2026-09-14',
          metaTipo:'ambas',metaEj:2,meta:{min:80},temas:[{t:'Medias'}],
          config:{horaPref:'10:00',minDia:40,bloqueMin:40,vispera:'normal',repasos:false,
                  unidadEj:'documentos de ejercicios'}});
        state.enfoque.revisionEstudio={demo:{nombre:'Estadística básica',ruta:r.id,total:11,
          guias:{D1:10,D2:1},mod:Date.now(),hechos:{'D1-1':{d:'2026-09-07',mod:1788782400000}}}};
        save(); renderAll();
        return r.id;
    }""")
    lector = p.locator('revision-privada')
    todos = lector.get_by_role('button', name='Marcar todos como hechos', exact=True)
    deshacer = lector.get_by_role('button', name='Deshacer', exact=True)
    marcas = 'state.enfoque.revisionEstudio.demo.hechos'

    def tocar(b):
        b.tap() if movil else b.click()

    def cuenta(n):
        expect(lector.locator('.cab')).to_contain_text(f'{n} de 10 hechos')
        assert lector.locator('dialog').evaluate("""el=>el.scrollWidth<=el.clientWidth+1 &&
            [...el.querySelectorAll('main, footer')].every(x=>x.scrollWidth<=x.clientWidth+1)""")

    def progreso(n):
        assert p.evaluate("""id=>{
            const a=est.real(id);
            return [a.ej, est.ejInfo(id).hechos, a.min, a.bloques, a.sesiones];
        }""", ruta) == [n, n, 0, 0, 0]

    def cerrar():
        tocar(lector.locator('[data-a=cerrar]'))
        expect(lector).to_have_count(0)

    tocar(p.locator('#view-estudio [data-revisar=demo]').first)
    tocar(lector.locator('[data-tema="0"]').first)
    cuenta(1)
    anterior = p.evaluate(marcas)
    expect(todos).to_be_visible()
    assert todos.bounding_box()['height'] >= 44
    p.evaluate("""()=>{
      const set=Storage.prototype.setItem;
      window.escrituras=0; window.fallar=true;
      Storage.prototype.setItem=function(k,v){
        if(k===KEY){
          if(window.fallar)throw Error('Sin espacio');
          window.escrituras++;
        }
        return set.call(this,k,v);
      };
    }""")
    tocar(todos)
    expect(lector.get_by_role('alert')).to_be_visible()
    cuenta(1)
    assert p.evaluate(marcas) == anterior
    p.evaluate('window.fallar=false')
    tocar(lector.locator('[data-filtro=Pendientes]'))
    tocar(todos)
    cuenta(10)
    expect(todos).to_have_count(0)
    expect(deshacer).to_be_visible()
    assert p.evaluate('window.escrituras') == 1
    altas = p.evaluate(marcas)
    assert altas['D1-1'] == anterior['D1-1'] and 'D2-1' not in altas
    assert len(altas) == 10
    ids = set()
    for i in range(2, 11):
        it, = altas[f'D1-{i}']['intentos']
        assert it['d'] == HOY and it['anotadoEn'] == p.evaluate('Date.now()') and it['desfase'] == 240
        ids.add(it['id'])
    assert len(ids) == 9
    progreso(1)
    p.evaluate('window.fallar=true')
    tocar(deshacer)
    expect(lector.get_by_role('alert')).to_be_visible()
    assert p.evaluate(marcas) == altas
    p.evaluate('window.fallar=false')
    tocar(deshacer)
    cuenta(1)
    progreso(0)
    assert p.evaluate(marcas)['D1-1'] == anterior['D1-1']
    assert p.evaluate('window.escrituras') == 2
    tocar(lector.locator('[data-filtro=Todos]'))
    tocar(todos)
    tocar(lector.locator('[data-n="2"]'))
    tocar(lector.locator('[data-a=repetir]'))
    tocar(lector.locator('[data-a=atras]'))
    tocar(deshacer)
    cuenta(2)
    despues = p.evaluate(marcas)
    assert despues['D1-1'] == anterior['D1-1']
    assert [bool(despues[f'D1-{i}']['d']) for i in range(2,11)] == [True]+[False]*8
    assert [bool(it['d']) for it in despues['D1-2']['intentos']].count(True) == 1
    cerrar()
    progreso(0)
    p.goto('https://app.test/?v=agenda')
    tocar(p.locator('#view-agenda [data-revisar=demo]:visible').first)
    tocar(lector.locator('[data-a=inicio]'))
    tocar(lector.locator('[data-tema="0"]').first)
    cuenta(2)
    tocar(todos)
    cuenta(10)
    cerrar()
    p.goto('https://app.test/?v=estudio')
    progreso(1)
    final = p.evaluate(marcas)
    assert final['D1-1']['d'] == '2026-09-07' and 'D2-1' not in final
    assert all(sum(bool(i['d']) for i in final[f'D1-{j}']['intentos']) == 1 for j in range(2,11))
    # Una baja anterior al lote ya no puede restaurarse desde el historial
    # por encima del intento recién creado.
    tocar(p.locator('#view-estudio [data-revisar=demo]').first)
    tocar(lector.locator('[data-tema="0"]').first)
    tocar(lector.locator('[data-n="3"]'))
    tocar(lector.locator('[data-a=hecho]'))
    expect(lector.locator('[data-a=deshacer]')).to_be_visible()
    tocar(lector.locator('[data-a=atras]'))
    cuenta(9)
    tocar(todos)
    cuenta(10)
    tocar(lector.locator('[data-n="3"]'))
    tocar(lector.locator('[data-a=intentos]'))
    expect(lector.locator('[data-registro]')).to_have_count(1)
    expect(lector.locator('[data-a=deshacer]')).to_have_count(0)
    assert not errores, errores
    print(ancho, 'Estudio y Agenda, 1→10, filtro, guardado atómico, Deshacer, repetición y recarga')
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw, pw.chromium.launch(executable_path=which('chromium')) as browser:
        for ancho in [320, 390, 1280]:
            probar(browser, ancho)
