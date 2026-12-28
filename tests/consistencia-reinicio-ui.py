"""Reinicios por meta, calendario, histórico y fusión con cuentas simuladas."""
from pathlib import Path
from shutil import which

from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
APP = 'https://app.test/?v=consistencia'


def probar(browser, ancho):
    p = browser.new_page(viewport={'width': ancho, 'height': 820}, service_workers='block',
                         timezone_id='America/Caracas', has_touch=ancho < 600, is_mobile=ancho < 600)
    errores = []
    p.on('pageerror', lambda e: errores.append(e.stack))
    p.add_init_script("localStorage.setItem('habit-solo-local','1')")
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url == APP else r.fulfill(json={}))
    p.set_default_timeout(10000)
    p.clock.set_fixed_time('2026-12-28T13:30:00-04:00')
    p.goto(APP, timeout=30000)
    js, el = p.evaluate, p.locator
    inicial = js("""()=>{
        const e=state.enfoque;
        e.consistencias=consNorm([
          {id:'cafe',t:'Un café',tipo:'max',n:1,unidad:'cafés',creado:'2026-11-02',
            comb:{tipo:'antes',hora:'12:00',inclusiva:true}},
          {id:'clase',t:'Llegar a clase',tipo:'si',creado:'2026-11-02',dias:[0,1,2,3,4]},
          {id:'otra',t:'Seguir leyendo',tipo:'si',creado:'2026-11-02'}]);
        const ok={ok:true,en:Date.now()-86400000,v:''};
        const cafe={...ok,v:1,h:true,okc:true};
        e.consLog={
          '2026-12-24':{cafe,clase:ok},
          '2026-12-25':{cafe,clase:ok},
          '2026-12-26':{cafe,otra:ok},
          '2026-12-27':{cafe,otra:ok},
          [today()]:{clase:{...ok,en:Date.now()}}};
        state.consDesde={cafe:today(),clase:'2027-01-11'};
        save();
        return e.consLog;
    }""")
    p.reload()
    cafe = el('[data-cs-card="cafe"]')
    clase = el('[data-cs-card="clase"]')
    expect(cafe.locator('.cs-n7')).to_contain_text('0 de 1')
    expect(clase.locator('.cs-st')).to_have_text('Se retoma el 11 de enero')
    expect(clase.locator('.cs-acc')).to_have_count(0)
    expect(clase.locator('.cs-dot.ok')).to_have_count(0)
    assert js("cs.de('clase').creado") == '2026-11-02'
    assert js("cs.diasOk('clase','2026-11-02',today())") == 0
    assert js("[cs.n7('cafe'),cs.racha('cafe'),cs.n7('clase'),cs.racha('clase'),cs.n7('otra')]") == [0,0,0,0,2]
    assert js("prDatosMetas().filter(m=>m.id==='cons:clase').map(m=>[m.hecha,m.pct,m.detalle])") == [
        [False, None, 'Se retoma el 11 de enero']]
    assert 'Se retoma el 11 de enero' in js('csRevHtml()')
    assert js("csdpOpc.estado('cafe','2026-12-26')").startswith('anterior al reinicio')
    assert js("csdpOpc.noSe('clase',today())")
    assert js("document.documentElement.scrollWidth <= innerWidth + 1")
    cafe.locator('[data-cs-anteriores]').click()
    expect(el('#sheet li')).to_have_count(4)
    expect(el('#sheet')).to_contain_text('27/12/2026')
    expect(el('#sheet')).to_contain_text('1 café, cumplida')
    el('#cs-cerrar-historial').click()
    js("cs.anotar('clase',false,'',today())")
    assert js("state.enfoque.consLog") == inicial
    assert js("""()=>{
        const a=structuredClone(state), b=structuredClone(state);
        b.consDesde={cafe:'2026-12-15',otra:'2026-12-28',mal:'2026-12-32'};
        b.cambiado=a.cambiado+1;
        const fusion=mergeStates(a,b);
        return fusion.consDesde.clase==='2027-01-11' && fusion.consDesde.cafe==='2026-12-28' &&
          fusion.consDesde.otra==='2026-12-28' && !fusion.consDesde.mal &&
          mergeStates(b,a).consDesde.cafe==='2026-12-28';
    }""")
    js("document.querySelector('.tabs [data-view=agenda]').click()")
    expect(el('#ag-cs-hoy')).not_to_contain_text('Llegar a clase')
    expect(el('#ag-cs-hoy')).to_contain_text('Un café')
    p.clock.set_fixed_time('2027-01-11T09:30:00-04:00')
    p.reload()
    expect(clase.locator('.cs-n7')).to_contain_text('0 de 1')
    expect(clase.locator('.cs-acc')).to_be_visible()
    clase.locator('[data-cs-si]').click()
    p.reload()
    assert js("[cs.n7('clase'),cs.racha('clase'),cs.diasOk('clase','2026-11-02',today())]") == [1,1,1]
    assert js("state.enfoque.consLog['2026-12-28']") == inicial['2026-12-28']
    js("document.querySelector('.tabs [data-view=agenda]').click()")
    expect(el('#ag-cs-hoy')).to_contain_text('Llegar a clase')
    assert not errores, errores
    print(ancho, 'reinicio, días de clase, avance, historial y fusión verificados', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which('chromium'))
        try:
            for ancho in [320, 1280]:
                probar(browser, ancho)
        finally:
            browser.close()
