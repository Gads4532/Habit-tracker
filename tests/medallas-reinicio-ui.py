"""Reiniciar la medalla conserva la ruta, las sesiones y los intentos del lector."""
import json
from pathlib import Path
from shutil import which
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


ROOT = Path(__file__).resolve().parents[1]
APP = 'https://app.test/?v=estudio'
CUENTA = '00000000-0000-4000-8000-000000000033'
# Solo la copia en memoria permite consultar el cómputo y abrir el lector de prueba.
HTML = (ROOT / 'index.html').read_bytes().replace(
    b'window.medallasRevisar = medallasRevisar;',
    b'window.medallasRevisar = medallasRevisar; window.pruebaMedalla = {medallaInfo,riAbrir};', 1)


def responder(r):
    url = urlsplit(r.request.url)
    if r.request.url == APP:
        return r.fulfill(body=HTML, content_type='text/html')
    if url.netloc == 'app.test' and url.path == '/revision-estudio.mjs':
        return r.fulfill(body='export function abrirRevision(api) { window.lector = api; }',
                         content_type='text/javascript')
    if url.netloc == 'app.test' and url.path == '/plan-avisos.mjs':
        return r.fulfill(body=(ROOT / 'plan-avisos.mjs').read_bytes(), content_type='text/javascript')
    return r.fulfill(json=[] if '/rest/v1/' in url.path else {})


def probar(browser, ancho, documentos):
    p = browser.new_page(viewport={'width': ancho, 'height': 850}, timezone_id='America/Caracas',
                         service_workers='block', is_mobile=ancho<600, has_touch=ancho<600)
    p.set_default_timeout(12000)
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.on('console', lambda m: errores.append(m.text) if 'oyente' in m.text else None)
    p.route('**/*', responder)
    sesion = json.dumps({'uid': CUENTA, 'access_token': CUENTA, 'expires_at': 4102444800000})
    p.add_init_script('localStorage.setItem("habit-auth",' + json.dumps(sesion) + ')')
    p.clock.set_fixed_time('2026-09-10T08:15:00-04:00')
    p.goto(APP)
    js = p.evaluate
    ruta = js("""docs => {
        const r=est.crear({materiaNombre:docs?'Estadística básica':'Cálculo II',nombre:'Práctica',
          fecha:'2026-09-13',metaTipo:'ambas',metaEj:2,meta:{min:120},temas:[{t:'Práctica'}],
          config:{horaPref:'08:15',minDia:40,bloqueMin:40,vispera:'normal',repasos:false,
                  unidadEj:docs?'documentos de ejercicios':'ejercicios'}});
        state.enfoque.revisionEstudio={demo:{ruta:r.id,nombre:'Material de prueba',
          total:docs?3:2,mod:Date.now(),hechos:{},...(docs?{guias:{A:2,B:1}}:{})}};
        save();renderAll();est.abrir(r.id);
        return r.id;
    }""", documentos)
    p.locator('#eu-medalla').click()
    p.locator('#med-fin').click()

    def intento(clave, **datos):
        return js("""async ([k,d]) => {
            if (!await pruebaMedalla.riAbrir('demo')) throw Error('No abrió el lector de prueba');
            const id=lector.anotarIntento(k,false,{d:today(),...d});
            lector.salir();
            return id;
        }""", [clave, datos])

    def comprobar(minutos, cantidad, objetivo=720):
        actual = js("""id => {
            const r=est.ruta(id), m=mt.lista()[0], info=pruebaMedalla.medallaInfo(r);
            const xp=Object.values(state.enfoque.xpLog).reduce((s,d)=>s+(d['mc:'+m.id]?.n || 0),0);
            return [info.min,info.cantidad,info.objetivoMin,info.objetivoCantidad,
                    m.etapas.map(e=>e.hecho),m.hecho,xp,m.fecha];
        }""", ruta)
        metas = [minutos >= objetivo, cantidad >= 2]
        esperado = [minutos,cantidad,objetivo,2,metas,all(metas),150 if all(metas) else 0,
                    '2026-09-13' if objetivo == 720 else '2026-09-12']
        assert actual == esperado, (actual, esperado)

    def historial():
        return js("""id => {
            const r=est.ruta(id);
            return [r.plan,r.meta,r.metaEj,r.hechos,r.sesiones,state.enfoque.revisionEstudio.demo.hechos];
        }""", ruta)

    js('id=>est.marcar(est.ruta(id).plan[0].id,true,{min:40,ej:2})', ruta)
    anterior = js('id=>est.sesionCrear(id,{min:80,ej:0}).id', ruta)
    claves = ['A-1','A-2','B-1'] if documentos else ['A-1','A-2']
    antiguos = {k:intento(k) for k in claves}
    comprobar(120,2,120)
    antes = historial()
    p.clock.set_fixed_time('2026-09-10T09:00:00-04:00')
    ciclo = js("""id => {
        const ES=state.enfoque, r=est.ruta(id);
        ES.ciclosMedallas ??= {};
        ES.ciclosMedallas[r.id]={desde:Date.now(),fecha:'2026-09-13',min:720};
        save();renderAll();
        return ES.ciclosMedallas[r.id];
    }""", ruta)
    comprobar(0,0)
    p.reload()
    comprobar(0,0)
    assert historial() == antes
    js('id=>est.abrir(id)',ruta)
    p.locator('#eu-medalla').click()
    ficha = p.locator('#sheet-body .med-estudio')
    expect(ficha).to_contain_text('0 min de 12 h')
    expect(ficha).to_contain_text('0 de 2')
    assert ficha.evaluate('e=>e.scrollWidth<=e.clientWidth+1')
    p.locator('#med-fin').click()

    # Las correcciones de altas previas al corte no suman en el ciclo nuevo.
    p.clock.set_fixed_time('2026-09-10T09:15:00-04:00')
    js('id=>est.sesionEditar(id,{min:85,ej:1})', anterior)
    intento('A-1',id=antiguos['A-1'],d='2026-09-09')
    comprobar(0,0)
    nuevo = js('id=>est.sesionCrear(id,{min:719,ej:0}).id', ruta)
    intento('A-1')
    intento('A-1')
    comprobar(719,0 if documentos else 1)
    js('id=>est.sesionEditar(id,{ej:1})', nuevo)
    comprobar(719,1)
    if documentos:
        intento('A-2')
        comprobar(719,1)
    ultimo = intento(claves[-1])
    comprobar(719,2)
    js('id=>est.sesionEditar(id,{min:720})', nuevo)
    comprobar(720,2)
    p.reload()
    comprobar(720,2)
    intento(claves[-1],id=ultimo,d='')
    comprobar(720,1)
    p.reload()
    comprobar(720,1)
    intento(claves[-1],id=ultimo)
    comprobar(720,2)
    js('id=>est.sesionBorrar(id)', nuevo)
    comprobar(0,2)
    p.reload()
    comprobar(0,2)
    assert js('id=>state.enfoque.ciclosMedallas[id]', ruta) == ciclo
    final = historial()
    assert final[:4] == antes[:4]
    assert [s['id'] for s in final[4]] == [anterior]
    assert all(any(i['id']==antiguos[k] and i['d'] for i in final[5][k]['intentos']) for k in claves)
    assert not errores, errores
    print(ancho, 'reinicio, historial, plan, recarga, corrección y XP verificados', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw, pw.chromium.launch(executable_path=which('chromium')) as browser:
        probar(browser,390,True)
        probar(browser,1280,False)
