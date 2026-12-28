"""Las sesiones sin hacer se recuperan por ID, con sus objetivos y su fecha original."""
from pathlib import Path
from shutil import which
from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
APP = 'https://app.test/?v=estudio'


def comprobar(browser, ancho):
    p = browser.new_page(viewport={'width': ancho, 'height': 820}, service_workers='block',
                         timezone_id='America/Caracas', color_scheme='dark' if ancho == 390 else 'light',
                         is_mobile=ancho < 600, has_touch=ancho < 600)
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url == APP else r.fulfill(json={}))
    p.set_default_timeout(10000)
    p.add_init_script("localStorage.setItem('habit-solo-local','1')")
    p.clock.set_fixed_time('2026-09-10T07:00:00-04:00')
    p.goto(APP)
    ids = p.evaluate("""() => {
        const {id} = est.crear({materiaNombre:'Álgebra',nombre:'Problemas',fecha:'2026-09-14',
            metaTipo:'ambas',metaEj:20,meta:{min:160},temas:[{t:'Práctica'}],
            config:{horaPref:'08:15',minDia:40,bloqueMin:40,vispera:'normal',repasos:false,ejDia:5}});
        const r = est.ruta(id);
        save();
        return r.plan.map(b=>b.id);
    }""")
    assert len(set(ids)) == len(ids) == 4, ids
    p.clock.set_fixed_time('2026-09-12T10:35:12-04:00')
    p.reload()
    p.evaluate('est.replanificar(est.rutas()[0].id)')
    assert p.evaluate('est.resumen(est.rutas()[0].id).sinHacer') == 2
    p.evaluate('est.reacomodar(est.rutas()[0].id)')
    p.reload()
    assert p.evaluate("""() => {
        const r=est.rutas()[0];
        return [r.plan.length, est.meta(r).deuda, est.sesInfo(r).S, estAcumulados().map(b=>b.id)];
    }""") == [4, 0, 4, ids[:2]]
    assert p.evaluate("estAcumulados().map(b=>b.d)") == ['2026-09-10', '2026-09-11']
    assert p.evaluate("estAcumulados().map(b=>b.titulo)") == ['Álgebra', 'Álgebra']
    expect(p.locator('#eu-hoy-b .eu-b')).to_have_attribute('data-b',ids[2])
    assert p.evaluate("""() => {
        const e=state.enfoque, v=e.vacaciones, q=e.agQuitHist;
        e.vacaciones={hist:[{desde:'2026-09-10',hasta:'2026-09-10',vuelta:'2026-09-11'}]};
        const retorno=estAcumulados().map(x=>x.d);
        e.agQuitHist={'2026-09-11':{['estudio:'+estAcumulados()[0].id]:Date.now()}};
        const quitados=estAcumulados().length;
        e.vacaciones=v; e.agQuitHist=q;
        return [retorno,quitados];
    }""") == [['2026-09-11'],0]
    p.evaluate("""() => {
        const r=est.rutas()[0];
        r.plan.forEach((b,i)=>{
            b.preparada={titulo:'Ecuaciones de primer grado',mod:Date.now(),curso:'algebra',
                claves:Array.from({length:5}, (_,j) => '7.1-'+(5*i+j+1)),min:40,cantidad:5};
        });
        save();renderAll();
    }""")
    acumulados=p.locator('#eu-acumulados')
    expect(acumulados.locator('summary')).to_contain_text('2')
    acumulados.locator('summary').click()
    filas = acumulados.locator('[data-eu-recuperar]')
    expect(filas).to_have_count(2)
    for fila in filas.all():
        expect(fila).to_contain_text('Álgebra')
        expect(fila).not_to_contain_text('Ecuaciones de primer grado')
        expect(fila.locator('small')).to_contain_text('0/40 min')
    assert acumulados.evaluate('e=>e.scrollWidth<=e.clientWidth+1')
    filas.first.click()
    expect(p.locator('#sheet-body h2').first).to_contain_text('Ecuaciones de primer grado')
    p.locator('#sheet-body [data-sp-registrar]').click()
    p.locator('#sp-min').fill('15')
    p.locator('#sp-ej').fill('2')
    p.locator('#sp-anotar').click()
    p.reload()
    assert p.evaluate('estAcumulados().map(b=>b.id)') == ids[:2]
    assert '15/40 min' in p.evaluate('estAcumulados()[0].detalle')
    p.evaluate('estAcumulados()[0].abrir()')
    p.locator('#sheet-body [data-sp-registrar]').click()
    p.locator('#sp-min').fill('25')
    p.locator('#sp-ej').fill('3')
    p.locator('#sp-anotar').click()
    p.reload()
    assert p.evaluate('estAcumulados().map(b=>b.id)') == ids[1:2]
    assert p.evaluate("""id => {
        const r=est.rutas()[0];
        return [r.plan[0].d, r.hechos[id].en===Date.now(), est.real(r.id).min, est.real(r.id).ej];
    }""", ids[0]) == ['2026-09-10', True, 40, 5]
    p.locator('#eu-historial').click()
    filas_hist = p.locator('#sheet-body [data-eu-hist]')
    expect(filas_hist).to_have_count(2)
    for fila in filas_hist.all():
        expect(fila).to_contain_text('Prevista para el 2026-09-10')
        expect(fila).to_contain_text('Anotada · 2026-09-12 · 10:35:12 UTC-04:00')
    p.keyboard.press('Escape')
    p.clock.set_fixed_time('2026-09-12T10:36:49-04:00')
    p.evaluate("""() => {
        const r=est.rutas()[0], x=est.sesionCrear(r.id,{min:15,d:'2026-09-08'});
        est.sesionEditar(x.id,{min:20});
    }""")
    p.reload()
    p.locator('#eu-historial').click()
    expect(filas_hist.last).to_contain_text('Anotada · 2026-09-12 · 10:36:49 UTC-04:00')
    expect(filas_hist.last).to_contain_text('Corregida · 2026-09-12 · 10:36:49 UTC-04:00')
    p.keyboard.press('Escape')
    p.evaluate("id=>est.marcar(id,false)", ids[0])
    assert p.evaluate('estAcumulados().map(b=>b.id)') == ids[:2]
    p.evaluate("id=>est.moverBloque(id,'2026-09-13','10:30')", ids[0])
    assert p.evaluate('estAcumulados().map(b=>b.id)') == ids[1:2]
    p.clock.set_fixed_time('2026-09-15T10:00:00-04:00')
    p.reload()
    assert sorted(p.evaluate('estAcumulados().map(b=>b.id)')) == sorted(ids)
    # Terminar no permite descartar los acumulados. Archivar sí permite pausar y volver.
    assert not p.evaluate('est.terminar(est.rutas()[0].id)')
    assert sorted(p.evaluate('estAcumulados().map(b=>b.id)')) == sorted(ids)
    ruta = p.evaluate('est.rutas()[0].id')
    p.evaluate('id=>est.archivar(id,true)', ruta)
    assert p.evaluate('estAcumulados().length') == 0
    p.evaluate('id=>est.archivar(id,false)', ruta)
    assert sorted(p.evaluate('estAcumulados().map(b=>b.id)')) == sorted(ids)
    assert p.evaluate('''() => {
        const r = est.rutas()[0];
        for (const b of r.plan) est.marcar(b.id,true,{min:40,ej:5,cantidad:5});
        return !!est.terminar(r.id)?.terminada;
    }''')
    assert p.evaluate('estAcumulados().length') == 0
    assert not errores, errores
    print(ancho, 'Acumulación, recálculo, parciales, deshacer, mover y cierre verificados.', flush=True)
    p.close()


def registro_agenda(browser):
    """El acumulado de Agenda y su historial de Estudio abren el mismo bloque."""
    p = browser.new_page(viewport={'width': 390, 'height': 820}, service_workers='block',
                         timezone_id='America/Caracas', color_scheme='dark', is_mobile=True, has_touch=True)
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url.startswith('https://app.test/?v=') else r.fulfill(json={}))
    p.set_default_timeout(10000)
    p.add_init_script("localStorage.setItem('habit-solo-local','1')")
    p.clock.set_fixed_time('2026-09-10T07:00:00-04:00')
    p.goto(APP)
    ids = p.evaluate("""() => {
        const {id} = est.crear({materiaNombre:'Álgebra',nombre:'Problemas',fecha:'2026-09-14',
            metaTipo:'ambas',metaEj:20,meta:{min:160},temas:[{t:'Práctica'}],
            config:{horaPref:'08:15',minDia:40,bloqueMin:40,vispera:'normal',repasos:false,ejDia:5}});
        const r = est.ruta(id);
        save();return r.plan.map(b=>b.id);
    }""")
    p.clock.set_fixed_time('2026-09-12T10:35:12-04:00')
    p.goto('https://app.test/?v=agenda')
    p.locator('[data-acum-abrir]').first.click()
    p.locator(f'[data-acum-ver="estudio|{ids[1]}"]').click()
    expect(p.locator('#eu-b-go')).to_be_visible()
    p.keyboard.press('Escape')
    p.evaluate("""id => {window.exCuantoNo=true;
      est.marcar(id,true,{min:40,ej:5,en:Date.parse('2026-09-11T13:00:00Z')});
      window.exCuantoNo=false;
    }""", ids[1])
    p.goto(APP)
    p.locator('#eu-historial').click()
    expect(p.locator('[data-eu-hist]').first).to_contain_text('Anotada · 2026-09-12 · 10:35:12 UTC-04:00')
    p.locator('#eu-hist-reg').click()
    expect(p.locator('#reg-buscar')).to_have_value('Estudio')
    expect(p.locator('#reg-lista')).to_contain_text('10:35:12 UTC-04:00')
    expect(p.locator('#reg-lista')).to_contain_text('2026-09-11')
    assert not errores, errores
    print('Agenda, ficha de sesión, registro y fecha del temporizador verificados', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        with pw.chromium.launch(executable_path=which('chromium')) as browser:
            registro_agenda(browser)
            for ancho in [320, 390, 1280]:
                comprobar(browser, ancho)
