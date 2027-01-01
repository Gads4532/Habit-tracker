"""Propósito como apartado, con acceso directo y regreso desde Metas."""
from pathlib import Path
from shutil import which

from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_text()
APP = 'https://app.test/'


def comprobar(browser, ancho):
    movil = ancho < 600
    p = browser.new_page(viewport={'width': ancho, 'height': 820}, service_workers='block',
                         timezone_id='America/Caracas', color_scheme='dark' if ancho == 390 else 'light',
                         is_mobile=movil, has_touch=movil,
                         user_agent='Android OrgPersonalAndroid/1.0' if ancho == 320 else None)
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.add_init_script("localStorage.setItem('habit-solo-local','1')")
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url.startswith(APP) and r.request.is_navigation_request()
            else r.fulfill(json={}))
    p.set_default_timeout(10000)
    p.clock.set_fixed_time('2026-12-24T15:00:00Z')
    p.goto(APP + '?v=proposito', timeout=30000)
    el = p.locator
    vista = el('#view-proposito')
    volver = el('#ir-inicio')

    def ver_proposito():
        expect(el('#title')).to_have_text('Propósito')
        expect(vista).to_be_visible()
        expect(el('#view-metas')).to_be_hidden()
        expect(el('#sheet')).to_be_hidden()
        assert vista.evaluate("v => v.scrollWidth <= v.clientWidth + 1")
        assert p.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")

    def orden(panel):
        flujo = el(panel).locator('[data-ir=proposito], [data-ir=metas]')
        assert flujo.evaluate_all('bs => bs.map(b=>b.dataset.ir)') == ['proposito', 'metas']

    ver_proposito()
    el('#pp-metas').click()
    expect(el('#view-metas')).to_be_visible()
    expect(volver).to_have_text('‹ Propósito')
    volver.click()
    ver_proposito()
    area = vista.locator('[data-pp-area="2"]')
    area.click()
    el('#pp-metas').click()
    volver.click()
    expect(vista.locator('#pp-atras')).to_be_visible()
    expect(volver).to_have_text('‹ Propósito')
    if ancho == 320:
        assert p.evaluate('window.opAtras()')
    else:
        volver.click()
    expect(vista.locator('[data-pp-area="2"]')).to_be_visible()
    volver.click()
    expect(el('#view-prioridades')).to_be_visible()
    el('[data-tdn=apartados]').click()
    orden('#ap-lista')
    el('#ap-buscar').fill('proposito')
    expect(el('#ap-lista .ap-t')).to_have_count(1)
    el('#ap-buscar').press('Enter')
    ver_proposito()
    expect(volver).to_have_text('‹ Apartados')
    el('#pp-metas').click()
    if ancho == 320:
        assert p.evaluate('window.opAtras()')
    else:
        volver.click()
    ver_proposito()
    volver.click()
    expect(el('#view-apartados')).to_be_visible()
    el('[data-tdn=inicio]').click()
    el('#ini-directorio > summary').click()
    orden('#ini-directorio')
    el('#ini-directorio [data-ir=proposito]').click()
    ver_proposito()
    volver.click()
    el('[data-tdn=rapido]').click()
    el('#rp-mas > summary').click()
    orden('#rp-mas')
    el('#rp-mas [data-ir=proposito]').click()
    ver_proposito()
    volver.click()
    el('#buscar-opciones').click()
    el('#buscar-opciones-campo').fill('propósito')
    expect(el('#buscar-opciones-lista').get_by_text('Propósito', exact=True)).to_have_count(1)
    el('#buscar-opciones-campo').press('Enter')
    ver_proposito()
    # Una nueva visita sí debe empezar por el resumen, incluso tras abrir un área.
    area.click()
    el('#buscar-opciones').click()
    el('#buscar-opciones-campo').fill('apartados')
    el('#buscar-opciones-campo').press('Enter')
    el('#ap-lista').get_by_text('Propósito y metas', exact=True).click()
    el('#ap-lista [data-ir=proposito]').click()
    expect(area).to_be_visible()
    el('#open-ajustes').click()
    el('#s-inicio').select_option('proposito')
    expect(el('#s-inicio')).to_have_value('proposito')
    el('#sheet-body .hecho-btn').click()
    p.goto(APP, timeout=30000)
    ver_proposito()
    # La sesión preparada tiene prioridad y las metas futuras se despliegan a petición.
    p.evaluate("""() => {
      const {id} = est.crear({materiaNombre:'Álgebra de prueba',nombre:'Problemas',fecha:'2026-12-27',
          metaTipo:'ambas',metaEj:15,meta:{min:120},temas:[{t:'Práctica'}],
          config:{horaPref:'11:30',minDia:40,bloqueMin:40,vispera:'normal',repasos:false,ejDia:5}});
      const r=est.ruta(id);
      r.plan.forEach((b,i) => {
          b.ej=5;
          b.preparada={titulo:'Ecuaciones de primer grado',mod:Date.now(),curso:'algebra',
              claves:Array.from({length:5}, (_,j) => '7.1-'+(5*i+j+1)),min:40,cantidad:5};
      });
      state.enfoque.revisionEstudio={algebra:{ruta:r.id,nombre:'Álgebra',hechos:{}}};
      state.enfoque.proposito.global={frase:'Quiero aprender para enseñar a otras personas y compartir lo que sé.',sentido:'Aprender',paso:'Leer 10 minutos un tema difícil y explicar lo aprendido.'};
      state.enfoque.metas=mtNorm(Array.from({length:45}, (_,i)=>({
          id:'m'+i,t:'Meta '+i,modo:'etapas',
          proposito:{area:1+i%15,horizonte:['corto','medio','largo'][Math.floor(i/15)]},
          inicio:'2027-01-05',fecha:'2027-03-20',
          etapas:[{id:'uno'+i,fecha:'2027-02-01',t:'Primera etapa de prueba'},
                  {id:'dos'+i,fecha:'2027-03-20',t:'Última etapa de prueba'}]
      })));
      save();renderAll();
    }""")
    expect(el('#pp-accion [data-sp-ver]')).to_be_visible()
    expect(el('#pp-accion small')).to_contain_text('0/40 min · 0/5 ejercicios')
    assert el('#pp-accion small').inner_text().count('ejercicios') == 1
    el('#pp-accion [data-sp-registrar]').click()
    expect(el('#sp-resta')).to_be_visible()
    el('#sheet-body [data-sp-cerrar]').click()
    el('#pp-metas').click()
    expect(el('#mt-programadas summary')).to_contain_text('45')
    expect(el('.mt-card:visible')).to_have_count(0)
    el('#mt-programadas summary').click()
    expect(el('.mt-card:visible')).to_have_count(45)
    assert not errores, errores
    print(ancho, 'propósito, jerarquía, atajos y elección al abrir verificados', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which('chromium'))
        try:
            for ancho in [320, 390, 1280]:
                comprobar(browser, ancho)
        finally:
            browser.close()
