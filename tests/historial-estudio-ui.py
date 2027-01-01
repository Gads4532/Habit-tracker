"""El historial corrige los registros originales sin duplicar tiempos ni actividades."""
from pathlib import Path
from shutil import which

from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
APP = 'https://app.test/?v=estudio'


def probar(browser, ancho):
    p = browser.new_page(viewport={'width': ancho, 'height': 820}, timezone_id='America/Caracas',
                         service_workers='block', color_scheme='dark' if ancho == 390 else 'light')
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url == APP else r.fulfill(json={}))
    p.clock.set_fixed_time('2026-09-10T12:15:00Z')
    p.goto(APP)
    hoja = p.locator('#sheet-body')
    acceso = p.get_by_role('button', name='Historial de sesiones')
    filas = hoja.locator('[data-eu-hist]')
    minutos = hoja.locator('[data-exq="min"]')
    cantidad = hoja.locator('[data-exq="ej"]')
    filtro = hoja.get_by_label('Filtrar por ruta')

    def cabe():
        assert hoja.evaluate('e => e.scrollWidth <= e.clientWidth+1')

    expect(acceso).to_be_in_viewport()
    acceso.click()
    expect(hoja).to_contain_text('Aquí aparecerán')
    p.keyboard.press('Escape')
    ruta, bloque, sesion, libre, terminada = p.evaluate("""() => {
        window.exCuantoNo = true;
        const config={horaPref:'08:15',minDia:40,bloqueMin:40,vispera:'normal',repasos:false,unidadEj:'guías'};
        const r = est.crear({materiaNombre:'Álgebra',nombre:'Problemas',fecha:'2026-09-13',
          metaTipo:'ambas',metaEj:20,meta:{min:120},temas:[{t:'Rectas'}],config});
        const id = r.plan[0].id;
        est.marcar(id,true,{min:40,ej:3,nota:'Revísame'});
        const s = est.sesionCrear(r.id,{min:0,ej:5,d:'2026-09-09'});
        const a = est.crear({materiaNombre:'Cálculo',nombre:'Parcial',fecha:'2026-09-16',config});
        est.marcar(a.plan[0].id,true,{min:25,ej:2,nota:'Antes',en:Date.parse('2025-09-08T12:00:00Z')});
        est.terminar(a.id);
        const l = eaOpc.libre('Repaso libre',20,'08:30');
        l.hecho = true;
        eaOpc.libre('Todavía pendiente',10,'09:15');
        save(); renderAll(); window.exCuantoNo = false;
        return [r.id,id,s.id,l.id,a.id];
    }""")
    acceso.click()
    expect(filas).to_have_count(4)
    expect(hoja.locator('h3').first).to_have_text('Hoy')
    expect(filas.last).to_contain_text('Antes')
    expect(hoja.locator('h3').last).to_contain_text('8 de septiembre de 2025')
    expect(hoja).not_to_contain_text('Todavía pendiente')
    cabe()
    filtro.select_option(ruta)
    expect(filas).to_have_count(2)
    expect(filas.first).to_contain_text('Revísame')
    filas.first.click()
    expect(minutos).to_have_value('40')
    expect(cantidad).to_have_value('3')
    cabe()
    minutos.fill('0')
    cantidad.fill('0')
    hoja.locator('#exc-ok').click()
    expect(hoja.locator('#exc-ok')).to_be_visible()
    minutos.fill('35')
    cantidad.fill('8')
    hoja.locator('#exc-nota').fill('Corregí el cálculo')
    hoja.locator('#exc-ok').click()
    expect(filtro).to_have_value(ruta)
    expect(filas.first).to_contain_text('Corregí el cálculo')
    expect(filas.first).to_contain_text('35 min')
    expect(filas.first).to_contain_text('8 guías')
    assert p.evaluate("""() => {
        const d = exqT.dia('2026-09-10');
        return [d.estudioMin, d.estudioEj, d.estudioBloques];
    }""") == [35, 8, 1]

    filas.last.click()
    expect(minutos).to_have_value('0')
    cantidad.fill('0')
    hoja.locator('#ea-ok').click()
    expect(hoja.locator('#ea-ok')).to_be_visible()
    cantidad.fill('4')
    minutos.fill('16')
    hoja.locator('#ea-d').fill('2026-09-12')
    hoja.locator('#ea-ok').click()
    expect(hoja.locator('#ea-ok')).to_be_visible()
    hoja.locator('#ea-d').fill('2026-09-07')
    hoja.locator('#ea-tema-op summary').click()
    hoja.locator('#ea-tema').select_option(label='Rectas')
    hoja.locator('#ea-ok').click()
    expect(hoja.locator('h3').last).to_contain_text('7 de septiembre de 2026')
    expect(filas.last).to_contain_text('Rectas')
    expect(filas.last).to_contain_text('16 min')
    filtro.select_option(terminada)
    filas.first.click()
    expect(hoja.locator('.paso')).to_contain_text('8 de septiembre de 2025')
    minutos.fill('1441')
    hoja.locator('#exc-ok').click()
    expect(hoja.locator('#exc-ok')).to_be_visible()
    minutos.fill('1440')
    cantidad.fill('10001')
    hoja.locator('#exc-ok').click()
    expect(hoja.locator('#exc-ok')).to_be_visible()
    cantidad.fill('10000')
    hoja.locator('#exc-ok').click()
    assert p.evaluate('id => [est.real(id).min,est.real(id).ej]', terminada) == [1440, 10000]
    filas.first.click()
    cantidad.fill('2')
    minutos.fill('30')
    hoja.locator('#exc-ok').click()
    expect(filas.first).to_contain_text('30 min')
    assert p.evaluate('id => !!est.ruta(id).terminada', terminada)

    filtro.select_option('libre')
    filas.first.click()
    hoja.locator('#eh-min').fill('42')
    expect(hoja.locator('#eh-hora-ap')).to_have_value('AM')
    hoja.locator('#eh-hora-h').select_option('12')
    hoja.locator('#eh-hora-ap').select_option('PM')
    cabe()
    hoja.locator('#eh-ok').click()
    expect(filas.first).to_contain_text('12:30 PM · 42 min')
    p.reload()
    acceso.click()
    expect(filas).to_have_count(4)
    expect(hoja).to_contain_text('12:30 PM · 42 min')
    assert p.evaluate("""([r,id,s,l]) => {
        const a = est.real(r), x = est.sesiones(r)[0], h = est.ruta(r).hechos[id];
        return [a.min,a.ej,a.bloques,a.sesiones,x.id===s,x.d,h.min,h.ej,h.nota,
                state.enfoque.agendaHoy.items.find(it=>it.id===l).min];
    }""", [ruta, bloque, sesion, libre]) == [51, 12, 1, 1, True, '2026-09-07', 35, 8, 'Corregí el cálculo', 42]

    # El editor abierto no sobrescribe otra modificación ni revive un bloque desmarcado.
    filtro.select_option(ruta)
    filas.last.click()
    minutos.fill('90')
    p.evaluate('id => est.sesionEditar(id,{min:22})', sesion)
    hoja.locator('#ea-ok').click()
    expect(filas.last).to_contain_text('22 min')
    filas.first.click()
    p.evaluate('id => est.marcar(id,false)', bloque)
    hoja.locator('#exc-ok').click()
    expect(filas).to_have_count(1)
    assert not p.evaluate('id=>est.bloque(id).hecho', bloque)
    if ancho == 320:
        # Registros conservados tras rehacer el plan, más allá de la primera página.
        p.keyboard.press('Escape')
        p.evaluate("""id => {
            const r = est.ruta(id);
            r.hechos.aviso = {en:Date.now(),ej:100};
            r.hechos.antes = {en:Date.parse('2025-01-03T11:40:00Z'),min:15,ej:0,nota:'Sin bloque'};
            for (let i=0; i<30; i++) r.sesiones.push({id:'extra'+i,d:'2026-08-01',min:5,ej:0,tema:'',en:Date.now(),mod:Date.now()});
            save();
        }""", ruta)
        acceso.click()
        filtro.select_option(ruta)
        expect(filas).to_have_count(30)
        hoja.locator('#eu-hist-mas').click()
        expect(filas).to_have_count(32)
        expect(filas.last).to_contain_text('Sin bloque')
        filas.last.click()
        minutos.fill('18')
        hoja.locator('#exc-ok').click()
        expect(filas.last).to_contain_text('18 min')
        assert p.evaluate('id => est.ruta(id).hechos.antes.min', ruta) == 18

    assert not errores, errores
    print(ancho, 'historial, corrección, persistencia y ediciones simultáneas', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which('chromium'))
        for ancho in [320, 390, 1280]:
            probar(browser, ancho)
        browser.close()
