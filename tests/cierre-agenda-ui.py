"""Verifica el cierre local al cambiar la hora y al abrir de noche."""
from pathlib import Path
from shutil import which
from playwright.sync_api import expect, sync_playwright

HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
URL = 'https://app.test/?v=agenda'

def probar(browser, sabado):
    p=browser.new_page(timezone_id='America/Caracas',viewport={'width':390,'height':844},service_workers='block')
    p.route('**/*',lambda r:r.fulfill(body=HTML,content_type='text/html') if r.request.url==URL else r.fulfill(json={}))
    p.clock.install(time='2026-12-13T02:05:00Z' if sabado else '2026-12-09T01:59:30Z')
    p.goto(URL)
    modal=p.locator('#noche-dialog')
    if not sabado:
        expect(modal).to_be_hidden()
        p.evaluate("""() => {
          const r=est.crear({materiaNombre:'Cálculo II',fecha:dayKey(addDays(new Date(),10)),metaTipo:'ej',minEjSesion:4});
          const b=r.plan.find(x=>x.tipo==='estudio'); b.d=today(); b.h='21:45'; save();
        }""")
        p.reload()
        if not p.locator('#ag-org').is_visible():
            p.locator('.ag-menu summary').click()
        p.locator('#ag-org').click()
        p.locator('#op-ok').click()
        ruta=p.locator('.ag-it.ag-est').filter(has_text='Estudio para Cálculo II').first
        expect(ruta).to_be_visible()
        p.clock.fast_forward(31000)
    expect(modal).to_be_visible()
    modal.get_by_role('button',name='Cancelar').click()
    expect(modal).to_be_hidden()
    if sabado:
        p.locator('#noche-accion').click()
    else:
        ruta.locator('[data-emp], [data-foco="empezar"], .ag-pil').first.click()
        expect(modal).to_be_visible()
    p.locator('#noche-motivo').fill('Terminar el ejercicio que dejé a medias')
    p.locator('#noche-frase').fill('Soy responsable con mi tiempo')
    modal.get_by_role('button',name='Continuar').click()
    expect(modal).to_be_hidden()
    expect(p.locator('#noche-aviso')).to_have_attribute('data-fase','permiso')
    p.clock.fast_forward(61000)
    expect(modal).to_be_hidden()
    expect(p.locator('#noche-aviso')).to_be_hidden()
    p.reload()
    expect(modal).to_be_hidden()
    p.clock.fast_forward(3 * 3600000)
    p.reload()
    expect(modal).to_be_hidden()
    expect(p.locator('#noche-aviso')).to_be_hidden()
    p.clock.fast_forward(21 * 3600000)
    expect(modal).to_be_visible()
    print('Fin de semana' if sabado else 'Cruce de las 22:00','justificación y continuación',flush=True)
    p.close()

if __name__=='__main__':
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=which('chromium'))
        for sabado in [False, True]:
            probar(browser,sabado)
        browser.close()
