"""Racha optativa de estudio por materia. Se usa una cuenta local sintética."""
from pathlib import Path
from shutil import which

from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
APP = 'https://app.test/?v=estudio'


def probar(browser, ancho):
    p = browser.new_page(viewport={'width': ancho, 'height': 820}, timezone_id='America/Caracas',
                         service_workers='block')
    p.set_default_timeout(15000)
    p.set_default_navigation_timeout(90000)
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url == APP else r.fulfill(json={}))
    p.clock.set_fixed_time('2026-10-28T18:15:00Z')
    p.goto(APP)
    assert p.evaluate('!state.enfoque.soloEstudio')
    p.evaluate("""() => {
      const e = state.enfoque, desde = '2026-10-28';
      e.vacaciones = {hist:[{desde:'2026-10-27', hasta:'2026-10-27', vuelta:desde,
          t:Date.parse('2026-10-27T13:00Z'), f:Date.parse(desde+'T04:00Z'), auto:1}]};
      const materias = [{id:'a', nombre:'Álgebra'}, {id:'b', nombre:'Física'}];
      const dias = Array.from({length:13}, (_,i)=>agpDia(desde,i));
      e.estudio = estNorm({materias, rutas:materias.map(({id, nombre}, i) => ({
        id, nombre, materia:id, inicio:{d:desde}, fecha:'2026-11-10', metaTipo:'ambas',
        metaEj:300, meta:{min:440,base:Object.fromEntries(dias.map(d=>[d,40]))},
        fechas:{'2026-10-30':{min:0,mod:1}}, turnos:{'2026-11-06':{horas:[],mod:1}},
        plan:dias.map(d=>({d,id:id+d,h:i?'10:00':'09:00',min:40})),
        hechos:{[id+desde]:{en:Date.now(),min:i?39:85,ej:0}},
        sesiones:[{id:id+'-otro',d:'2026-10-27',min:100,en:Date.now()}]
      }))});
      e.rachaCierre = {d0:'2026-10-25',s:'oov'};
      localStorage.setItem(claveCuenta('vac-bienv'), String(e.vacaciones.hist[0].t));
      save(); renderAll();
    }""")
    general = p.evaluate('raOpc.cierre()')
    p.locator('#ra-g').click()
    expect(p.locator('#ra-reglas')).to_contain_text('80%')
    p.locator('#ra-modo').click()
    expect(p.locator('#ra-partes')).to_contain_text('Álgebra')
    expect(p.locator('#ra-partes')).to_contain_text('39 / 40 min')
    expect(p.locator('#ra-reglas')).not_to_contain_text('80%')
    assert p.locator('#ra-sheet').evaluate('el => el.scrollWidth <= el.clientWidth + 1')
    p.locator('#ra-ok').click()
    assert p.evaluate('raOpc.cierre()') == general
    assert p.evaluate('raOpc.dia("2026-10-27").k') == 'antes'
    assert p.evaluate('raOpc.racha()') == 0
    assert p.evaluate('raOpc.falta()') == 'falta 1 min'
    expect(p.locator('#xp-chip')).to_be_visible()
    expect(p.locator('#xp-chip')).to_contain_text('79/80 min')
    p.locator('#xp-chip').click()
    expect(p.locator('#ra-tit')).to_contain_text('0 días')
    p.locator('#ra-ok').click()
    p.evaluate("est.sesionCrear('b',{min:1,ej:0})")
    expect(p.locator('#xp-chip')).to_contain_text('80/80 min')
    assert p.evaluate('raOpc.racha()') == 1
    p.reload()
    assert p.evaluate('raOpc.racha()') == 1
    p.clock.set_fixed_time('2026-11-09T18:15:00Z')
    p.evaluate("""() => {
      const e = state.enfoque;
      for (const r of e.estudio.rutas) {
        for (const b of r.plan.slice(1)) {
          if (b.d==='2026-11-03' && r.id==='a') continue;
          r.hechos[b.id]={en:Date.parse(b.d+'T15:00Z'),min:40,ej:0};
        }
      }
      e.vacaciones.hist.push({desde:'2026-11-02',hasta:'2026-11-02',vuelta:'2026-11-03'});
      save(); renderAll();
    }""")
    c = p.evaluate('raOpc.calc()')
    assert c['dias']['2026-10-30'] == c['dias']['2026-11-06'] == 'descanso', c
    assert c['dias']['2026-11-02'] == 'vac'
    assert c['dias']['2026-11-03'] == 'roto'
    assert c['racha'] == c['mejor'] == 5, c
    assert c['cons'] == {'met': 9, 'ele': 10, 'pct': 90}
    p.evaluate("""() => {
      // Registrar hoy la sesión del día 3 recupera ese día. Las demás sesiones no cambian.
      est.sesionCrear('a',{d:'2026-11-03',min:40,ej:0});
    }""")
    assert p.evaluate('raOpc.racha()') == 10
    assert '80%' not in p.evaluate('raOpc.sistemaIa()')
    p.locator('#open-ajustes').click()
    p.locator('#s-ra-modo').click()
    expect(p.locator('#ra-tit')).to_contain_text('10 días')
    p.locator('#ra-modo').click()
    expect(p.locator('#ra-reglas')).to_contain_text('80%')
    p.locator('#ra-ok').click()
    p.reload()
    assert p.evaluate('state.enfoque.soloEstudio.desde') == ''
    assert p.evaluate("""() => {
      const otra = structuredClone(state);
      otra.enfoque.soloEstudio = {desde:'2026-10-28',mod:1};
      otra.cambiado = state.cambiado + 10;
      return mergeStates(otra,structuredClone(state)).enfoque.soloEstudio.desde === '';
    }""")
    assert not errores, errores
    p.close()
    print(ancho, 'Racha de estudio y vuelta a la general verificadas.', flush=True)


if __name__ == '__main__':
    with sync_playwright() as pw:
        with pw.chromium.launch(executable_path=which('chromium')) as browser:
            for ancho in [320, 390, 1280]:
                probar(browser, ancho)
