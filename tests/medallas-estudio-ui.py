"""Medallas con dos condiciones. Cuenta de prueba local, sin acceso a la red."""
from pathlib import Path
from shutil import which
from playwright.sync_api import expect, sync_playwright

HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
APP = 'https://app.test/?v=estudio'


def probar(browser, ancho):
    p = browser.new_page(viewport={'width': ancho, 'height': 850}, timezone_id='America/Caracas',
                         service_workers='block', color_scheme='dark' if ancho == 390 else 'light')
    p.set_default_timeout(20000)
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.on('console', lambda m: errores.append(m.text) if 'oyente' in m.text else None)
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url == APP else r.fulfill(json={}))
    p.clock.set_fixed_time('2026-09-10T12:15:00Z')
    p.goto(APP)
    ruta = p.evaluate("""() => {
      const r=est.crear({materiaNombre:'Álgebra',nombre:'Problemas',fecha:'2026-09-13',
        metaTipo:'ambas',metaEj:7,meta:{min:120},temas:[{t:'Práctica'}],
        config:{horaPref:'08:15',minDia:40,bloqueMin:40,vispera:'normal',repasos:false}});
      est.abrir(r.id);
      return r.id;
    }""")
    p.locator('#eu-medalla').click()
    expect(p.locator('#sheet-body .med-estudio')).to_contain_text('0 de 7')
    assert not p.locator('#mt-f-ya2').count()
    assert p.locator('#sheet-body').evaluate('e=>e.scrollWidth<=e.clientWidth+1')
    p.locator('#med-fin').click()

    def estado():
        return p.evaluate("""() => {
            const m=mt.lista()[0], ref='mc:'+m.id;
            const puntos=Object.values(state.enfoque.xpLog).reduce((s,d)=>s+(d[ref]?.n || 0),0);
            return [m.etapas.map(e=>e.hecho),m.hecho,puntos];
        }""")

    assert estado() == [[False, False], False, 0]
    assert p.evaluate('id=>est.ruta(id).plan.map(b=>est.ejSug(id,b.id))', ruta) == [2, 3, 2]
    p.evaluate("document.querySelector('[data-view=agenda]').click()")
    resumen = p.locator('.ae-plan')
    expect(resumen).to_contain_text('Sesión 1/3')
    expect(resumen).to_contain_text('40 min · 2 ejercicios')
    assert resumen.evaluate('e=>e.scrollWidth<=e.clientWidth+1')
    resumen.locator('.ae-sesion').click()
    expect(p.locator('#eu-medalla')).to_have_text('Ver medalla')
    p.evaluate('id=>est.marcar(est.ruta(id).plan[0].id,true,{min:40,ej:7})', ruta)
    assert estado() == [[False, True], False, 0], estado()
    sid = p.evaluate('id=>est.sesionCrear(id,{min:80,ej:0}).id', ruta)
    assert estado() == [[True, True], True, 150], estado()
    p.reload()
    p.evaluate('renderAll(); renderAll();')
    assert estado() == [[True, True], True, 150]
    p.evaluate('id=>est.sesionEditar(id,{min:79})', sid)
    assert estado() == [[False, True], False, 0], estado()
    p.evaluate('id=>est.sesionEditar(id,{min:80})', sid)
    assert estado() == [[True, True], True, 150]
    p.evaluate('id=>est.marcar(est.ruta(id).plan[0].id,false)', ruta)
    assert estado() == [[False, False], False, 0]
    p.evaluate('id=>est.marcar(est.ruta(id).plan[0].id,true,{min:40,ej:6})', ruta)
    assert estado() == [[True, False], False, 0]
    p.evaluate('id=>est.sesionCrear(id,{min:0,ej:1})', ruta)
    assert estado() == [[True, True], True, 150]
    p.evaluate('id=>est.anotar(est.ruta(id).plan[0].id,{ej:4})', ruta)
    assert estado() == [[True, False], False, 0]
    p.evaluate('id=>est.anotar(est.ruta(id).plan[0].id,{ej:6})', ruta)
    assert estado() == [[True, True], True, 150]
    p.evaluate('id=>est.sesionBorrar(id)', sid)
    assert estado() == [[False, True], False, 0]
    p.evaluate("document.querySelector('[data-view=metas]').click()")
    expect(p.locator('.mt-card .med-estudio')).to_contain_text('7 de 7')
    p.locator('.mt-card').click()
    p.locator('#med-ver').click()
    expect(p.locator('#eu-medalla')).to_have_text('Ver medalla')
    assert not errores, errores
    print(ancho, 'medalla, requisitos, XP, recarga y correcciones verificados', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        with pw.chromium.launch(executable_path=which('chromium')) as browser:
            for ancho in [320, 390, 1280]:
                probar(browser, ancho)
