"""Integración entre lector, guía, agenda y medalla con una cuenta ficticia."""
import json
from pathlib import Path
from shutil import which
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


ROOT = Path(__file__).resolve().parents[1]
CUENTA = '00000000-0000-4000-8000-000000000003'
HOY = '2026-09-11'


def probar(browser):
    p = browser.new_page(viewport={'width': 390, 'height': 850}, has_touch=True, is_mobile=True,
                         timezone_id='America/Caracas', service_workers='block')
    p.set_default_timeout(20000)
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.on('console', lambda m: errores.append(m.text) if 'oyente' in m.text else None)

    def responder(r):
        url = urlsplit(r.request.url)
        if url.netloc == 'app.test' and url.path == '/':
            return r.fulfill(body=(ROOT / 'index.html').read_bytes(), content_type='text/html')
        if url.netloc == 'app.test' and url.path == '/plan-avisos.mjs':
            return r.fulfill(body=(ROOT / 'plan-avisos.mjs').read_bytes(), content_type='text/javascript')
        if url.netloc == 'app.test' and url.path == '/revision-estudio.mjs':
            # El lector real tiene sus propias pruebas. Aquí solo capturamos los
            # callbacks que la app le entrega, sin modificar la lógica de Estudio.
            return r.fulfill(body='export function abrirRevision(api) { window.lector = api; }',
                             content_type='text/javascript')
        return r.fulfill(json=[] if '/rest/v1/' in url.path else {})

    p.route('**/*', responder)
    p.clock.set_fixed_time(HOY + 'T09:00:00-04:00')
    sesion = json.dumps({'uid': CUENTA, 'access_token': CUENTA, 'expires_at': 4102444800000})
    p.add_init_script('localStorage.setItem("habit-auth",' + json.dumps(sesion) + ')')
    p.goto('https://app.test/?v=estudio')
    ruta, bloque = p.evaluate("""() => {
        const r = est.crear({materiaNombre:'Estadística',nombre:'Guías',fecha:'2026-09-12',
            metaTipo:'ambas',metaEj:1,meta:{min:40},temas:[{t:'Conteo'}],
            config:{horaPref:'10:00',minDia:40,bloqueMin:40,vispera:'normal',repasos:false,
                    ejDia:1,unidadEj:'documentos de ejercicios'}});
        const b = r.plan[0];
        b.preparada = {titulo:'Guía de conteo',curso:'demo',mod:Date.now(),
                       claves:['D1-1','D1-2'],min:40,cantidad:2,guia:2};
        const antigua = {d:'2026-09-08',mod:Date.parse('2026-09-08T10:00:00-04:00')};
        state.enfoque.revisionEstudio = {demo:{nombre:'Conteo',ruta:r.id,total:2,
            guias:{D1:2},mod:Date.now(),hechos:{'D1-1':antigua}}};
        save(); renderAll(); est.abrir(r.id);
        return [r.id,b.id];
    }""")
    p.locator('#eu-medalla').click()
    p.locator('#med-fin').click()
    acceso = p.locator('#view-estudio [data-revisar=demo]')

    def abrir():
        acceso.click()
        p.wait_for_function('!!window.lector')

    def salir():
        p.evaluate('lector.salir(); delete window.lector')

    def intentos():
        filas = p.evaluate("lector.intentos('D1-1')")
        assert all(x['id'] and x['en'] > 0 and x['d'] for x in filas), filas
        assert len({x['id'] for x in filas}) == len(filas), filas
        return {x['id']: x['d'] for x in filas}

    def guardados():
        filas = p.evaluate("state.enfoque.revisionEstudio.demo.hechos['D1-1'].intentos")
        assert all(x['id'] and x['mod'] > 0 and x['en'] > 0 for x in filas), filas
        assert len({x['id'] for x in filas}) == len(filas), filas
        return {x['id']: x for x in filas}

    def comprobar(documentos, minutos=0, cerrada=False):
        expect(acceso).to_contain_text(f'{documentos} de 1')
        actual = p.evaluate("""([id,bid]) => {
            const r = est.ruta(id), real = est.real(id), m = mt.lista()[0];
            const xp = Object.values(state.enfoque.xpLog).reduce((s,d)=>s+(d['mc:'+m.id]?.n || 0),0);
            return [real.ej,est.ejInfo(id).hechos,real.min,!!r.hechos[bid],m.hecho,xp];
        }""", [ruta, bloque])
        assert actual == [documentos, documentos, minutos, cerrada, cerrada, 150 if cerrada else 0], actual

    p.reload()
    comprobar(0)
    abrir()
    iniciales = intentos()
    assert list(iniciales.values()) == ['2026-09-08'], iniciales
    dias = ['2026-09-09', HOY, HOY]
    ids = [p.evaluate("d => lector.anotarIntento('D1-1',false,{d})", d) for d in dias]
    esperados = {**iniciales, **dict(zip(ids, dias))}
    assert len(esperados) == 4 and intentos() == esperados
    antes = guardados()
    # Tres toques comparten milisegundo. El orden lógico cambia sin adelantar la hora real.
    alta = p.evaluate('Date.now()')
    assert len({antes[k]['mod'] for k in ids}) == 3
    assert all(antes[k]['anotadoEn'] == alta and antes[k]['desfase'] == 240 for k in ids)
    assert 'anotadoEn' not in antes['inicial']
    salir()
    comprobar(0)  # Cuatro intentos de un mismo ejercicio no completan la guía.

    abrir()
    # El primer ejercicio ya tenía cuatro intentos. Una clave duplicada tampoco suma dos veces.
    assert p.evaluate("""()=>{
        const ex=[{n:1},{n:2},{n:2}];
        const lote=lector.completarSeccion('D1',ex);
        return [lote.cantidad,lector.completarSeccion('D1',ex).cantidad,lector.intentos('D1-2').length];
    }""") == [1,0,1]
    salir()
    comprobar(1)
    p.reload()
    abrir()
    assert intentos() == esperados
    p.clock.set_fixed_time(HOY + 'T09:05:42.321-04:00')
    correccion = p.evaluate('Date.now()')
    p.evaluate("id => lector.anotarIntento('D1-1',false,{id,d:'2026-09-10'})", ids[0])
    p.evaluate("id => lector.anotarIntento('D1-1',false,{id,d:''})", ids[1])
    esperados[ids[0]] = '2026-09-10'
    del esperados[ids[1]]
    assert intentos() == esperados
    salir()
    p.reload()
    comprobar(1)
    abrir()
    assert intentos() == esperados
    despues = guardados()
    assert {k: x['d'] for k, x in despues.items()} == {**esperados, ids[1]: ''}
    for k in ids[:2]:
        assert despues[k]['mod'] > antes[k]['mod'] and despues[k]['en'] == antes[k]['en']
        assert despues[k]['anotadoEn'] == alta and despues[k]['editadoEn'] == correccion
        assert despues[k]['desfaseEdicion'] == 240
    assert despues[ids[1]]['diaQuitado'] == HOY
    # Una edición hecha en una versión sin estos campos tampoco borra la hora original.
    assert p.evaluate("""([previo,actual]) => {
        const curso = i=>({demo:{nombre:'Prueba',ruta:'demo',mod:1,hechos:{
            'D1-1':{d:i.d,mod:i.mod,intentos:[i]}, 'D1-2':{d:'2026-09-10'}}}});
        const antiguo = {...actual};
        for(const k of ['anotadoEn','desfase','desfaseEdicion','editadoEn']) delete antiguo[k];
        for (const [a,b] of [[previo,antiguo],[antiguo,previo],[actual,antiguo],[antiguo,actual]]){
            const m = riFusion(curso(a),curso(b)).demo.hechos;
            const v = m['D1-1'].intentos[0], antes = m['D1-2'].intentos[0];
            if (v.d!==actual.d || v.anotadoEn!==previo.anotadoEn || v.desfase!==240) return false;
            if ((a===actual||b===actual) && v.editadoEn!==actual.editadoEn) return false;
            if (antes.d!=='2026-09-10' || antes.anotadoEn || antes.en) return false;
        }
        return true;
    }""", [antes[ids[0]], despues[ids[0]]])
    salir()

    # La revisión ya cubre los dos ejercicios. Solo falta anotar el tiempo real.
    p.evaluate("document.querySelector('[data-view=agenda]').click()")
    agenda = p.locator('#view-agenda .ae-plan')
    registrar = agenda.locator(f'[data-sp-registrar="{bloque}"]')
    registrar.click()
    p.locator('#sp-min').fill('40')
    p.locator('#sp-ej').fill('0')
    expect(p.locator('#sp-anotar')).to_have_text('Completar sesión')
    p.locator('#sp-anotar').click()
    p.reload()
    p.evaluate("document.querySelector('[data-view=estudio]').click()")
    comprobar(1, 40, True)
    abrir()
    assert p.evaluate("lector.completarSeccion('D1',[{n:1},{n:2}]).cantidad") == 0
    salir()
    comprobar(1, 40, True)  # La medalla conserva una sola recompensa de 150 XP.
    abrir()
    p.evaluate("lector.marcar('D1-2',false)")
    salir()
    comprobar(0, 40)
    p.reload()
    comprobar(0, 40)
    p.evaluate("document.querySelector('[data-view=agenda]').click()")
    expect(registrar).to_be_visible()
    expect(agenda).to_contain_text('40/40 min · 1/2 ejercicios')
    parciales = p.evaluate("""([id,bid]) => est.ruta(id).sesiones
        .filter(x=>x.preparadaId===bid).map(x=>[x.d,x.min])""", [ruta, bloque])
    assert parciales == [[HOY, 40]], parciales
    assert not errores, errores
    print('Intentos, reversión de guía y medalla, minutos conservados tras recarga', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw, pw.chromium.launch(executable_path=which('chromium')) as browser:
        probar(browser)
