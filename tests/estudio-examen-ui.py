"""Verifica plazos por ejercicio y registro del resultado desde la agenda real."""
from pathlib import Path
from shutil import which
from playwright.sync_api import expect, sync_playwright

APP = 'https://app.test/?v=agenda'
HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()

def probar(browser, ancho):
    p = browser.new_page(viewport={'width':ancho,'height':844}, service_workers='block')
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html') if r.request.url == APP else r.fulfill(json={}))
    p.clock.set_fixed_time('2026-12-03T14:00:00Z')
    p.goto(APP)
    ruta = p.evaluate("""unidad => {
      const r=est.crear({nombre:'Parcial',materiaNombre:'Cálculo II',temas:['Integrales'],fecha:dayKey(addDays(new Date(),12)),metaTipo:'ej',metaEj:40,config:{diasAntes:14,ejDia:4,unidadEj:unidad}});
      const b=r.plan.find(x=>x.tipo==='estudio') || r.plan[0];
      // El examen parcial se guarda en una sesión de hoy. Una sesión vencida
      // exigiría completar toda la carga, cubierta en estudio-compensacion-ui.py.
      r.plan=[0,1,2].map((v,i)=>({...b,id:r.id+':s'+i,d:dayKey(addDays(new Date(),v)),sn:i+1,tipo:'estudio'}));
      save(); return r.id;
    }""", "documentos de ejercicios" if ancho == 390 else "")
    p.reload()
    p.locator('#ag-detalles').click()
    if not p.locator('#ag-org').is_visible():
        p.locator('.ag-menu summary').click()
    p.locator('#ag-org:visible, #ag-reorganizar:visible').click()
    p.locator('[data-turno]').first.fill('2')
    p.locator('[data-turno]').first.press('Tab')
    p.locator('#op-ok').click()
    fila = p.locator('.ag-it.ag-est').filter(has_text='Estudio para Cálculo II').first
    expect(fila.locator('.ag-tema')).to_have_css('font-weight','700')
    expect(fila.locator('.ag-jornada > strong')).to_have_text('1/3')
    expect(fila.locator('.ag-avance strong')).to_have_text(['0/2','0/3'])
    p.get_by_role('button',name='Una a una',exact=True).click()
    abrir = p.get_by_role('button',name='Modo examen',exact=True)
    abrir.click()
    empezar = p.get_by_role('button',name='Empezar examen',exact=True)
    if ancho == 390:
        expect(p.locator('#ex-total')).to_have_accessible_name('Cantidad de documentos de ejercicios')
        expect(p.locator('#ex-limite')).to_have_accessible_name('Minutos máximos por documento de ejercicios')
    limite = p.locator('#ex-limite')
    expect(limite).to_have_value('')
    empezar.click()
    expect(limite).to_be_focused()
    assert limite.evaluate("e => e.validity.valueMissing")
    expect(p.locator('#ex-reloj')).to_have_count(0)
    p.locator('#ex-total').fill('3')
    p.locator('#ex-limite').fill('0')
    empezar.click()
    expect(p.locator('#ex-limite:invalid')).to_be_visible()
    p.locator('#ex-limite').fill('1')
    empezar.click()
    expect(p.locator('#ex-reloj')).to_have_text('1:00')
    p.clock.set_fixed_time('2026-12-03T14:00:30Z')
    p.reload()
    abrir.click()
    expect(p.locator('#ex-reloj')).to_have_text('0:30')
    p.clock.set_fixed_time('2026-12-03T14:00:59Z')
    p.locator('#ex-resuelto').click()
    expect(p.locator('#ex-intento')).to_contain_text('1 de 3 resueltos')
    p.locator('#ex-siguiente').click()
    p.reload()
    p.clock.set_fixed_time('2026-12-03T14:04:00Z')
    abrir.click()
    expect(p.locator('#ex-reloj')).to_have_text('0:00')
    expect(p.locator('#ex-estado')).to_contain_text('Tiempo agotado')
    expect(p.locator('#ex-resuelto')).to_have_count(0)
    expect(p.locator('#ex-intento')).to_contain_text('1 de 3 resueltos')
    p.locator('#ex-siguiente').click()
    expect(p.locator('#ex-reloj')).to_have_text('1:00')
    # Simula un toque que llega en el límite antes del siguiente repintado.
    p.evaluate("""() => {
      const btn=document.querySelector('#view-overlays').shadowRoot.querySelector('#ex-resuelto');
      const now=Date.now; Date.now=()=>now()+60000;
      try {btn.click()} finally {Date.now=now}
    }""")
    expect(p.locator('#ex-intento')).to_contain_text('Resultado del examen')
    expect(p.locator('#ex-intento')).to_contain_text('1 de 3 resueltos')
    assert p.evaluate('id=>est.real(id).ej',ruta) == 0
    p.locator('#ex-guardar').click()
    p.reload()
    assert p.evaluate('id=>[est.real(id).ej,est.real(id).min]',ruta) == [1,0]
    abrir.click()
    p.locator('#ex-total').fill('1')
    expect(limite).to_have_value('')
    limite.fill('7')
    empezar.click()
    expect(p.locator('#ex-reloj')).to_have_text('7:00')
    p.locator('#ex-pasar').click()
    p.locator('#ex-guardar').click()
    assert p.evaluate('id=>[est.real(id).ej,Object.keys(est.ruta(id).hechos).length]',ruta) == [1,1]
    assert not errores, errores
    print(ancho, 'inicio, vencimiento, recarga, siguiente ejercicio y guardado verificados',flush=True)
    p.close()

if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which('chromium'))
        try:
            for ancho in [320,390,1280]:
                probar(browser, ancho)
        finally:
            browser.close()
