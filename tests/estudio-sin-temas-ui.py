"""Crea y usa una ruta por ejercicios sin temario ni meta de tiempo."""
from pathlib import Path
from shutil import which
from playwright.sync_api import expect, sync_playwright

APP = 'https://app.test/?v=estudio'
HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()

def probar(browser, ancho):
    p = browser.new_page(viewport={'width': ancho, 'height': 820}, timezone_id='America/Caracas', service_workers='block')
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html') if r.request.url == APP else r.fulfill(json={}))
    p.clock.set_fixed_time('2026-12-08T13:00:00Z')
    p.goto(APP)
    p.get_by_role('button', name='Nueva ruta', exact=True).first.click()
    p.locator('#eu-mat-n').fill('Cálculo II')
    p.locator('#eu-fecha').fill('2026-12-19')
    p.locator('#eu-hora').fill('16:00')
    p.locator('#eu-fin').fill('17:35')
    expect(p.locator('#eu-temas')).to_be_hidden()
    p.locator('#eu-next').click()
    expect(p.locator('#eu-min')).to_be_hidden()
    p.locator('#eu-minses').fill('6')
    p.locator('#eu-next').click()
    expect(p.locator('#sheet-body')).to_contain_text('6 ejercicios')
    p.locator('#eu-save').click()
    expect(p.locator('#eu-save')).to_be_hidden()
    p.reload()
    datos = p.evaluate("""() => { const r=est.rutas()[0], b=r.plan.find(x=>x.tipo==='estudio');
      return [r.temas.length, r.metaTipo, r.minEjSesion, r.metaEj, r.meta?.min || 0,
        !!b, b.tema, est.ejSug(r,b), est.jornadaInfo(b.id).tema]; }""")
    assert datos == [0,'ej',6,0,0,True,'',6,''], datos
    assert p.evaluate("est.rutas()[0].examenMin===95")
    tarjeta = p.locator('.eu-card[data-id]').first
    expect(tarjeta.locator('.tag strong')).to_have_text('Cálculo II')
    expect(tarjeta.locator('p strong').filter(has_text='6 ejercicios').first).to_have_css('font-weight','700')
    p.locator('[data-anotar]').first.click()
    expect(p.locator('#ea-tema')).to_be_hidden()
    expect(p.locator('#sheet-body [data-exq="min"]')).to_have_count(0)
    ejercicios = p.locator('#sheet-body [data-exq="ej"]')
    ejercicios.fill('4')
    cifras = p.locator('#sheet-body [data-ej-progreso] strong')
    expect(cifras).to_have_text(['4 de 6','2'])
    ejercicios.fill('6')
    expect(p.locator('#sheet-body [data-ej-progreso]')).to_contain_text('mínimo cumplido')
    p.locator('#ea-ok').click()
    p.reload()
    registro = p.evaluate("""() => {const r=est.rutas()[0], x=est.sesiones(r.id)[0];
        return [x.ej, x.min, x.tema || ''];}""")
    assert registro == [6, 0, ''], registro
    anterior = p.evaluate("""() => {
      const r=est.crear({materiaNombre:'Física', temas:['Ondas'], fecha:'2026-12-20', meta:{min:120}});
      const datos=[r.metaTipo,r.meta.min,r.temas[0].t];
      est.editar(r.id,{temas:[]}); return [...datos,r.temas.length,r.plan.some(b=>b.tipo==='estudio')];
    }""")
    assert anterior == ['horas',120,'Ondas',0,True], anterior
    assert not errores, errores
    print(ancho, 'ruta sin temas, mínimo por sesión y recarga',flush=True)
    p.close()

if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which('chromium'))
        for ancho in [320,390,1280]:
            probar(browser, ancho)
        browser.close()
