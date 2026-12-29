"""Compensación de sesiones de ruta desde Agenda y Estudio, con datos locales."""
from pathlib import Path
from shutil import which
from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
APP = 'https://app.test/?v='


def comprobar(browser, ancho, preparada):
    p = browser.new_page(viewport={'width': ancho, 'height': 820}, service_workers='block',
                         timezone_id='America/Caracas', color_scheme='dark' if preparada else 'light',
                         is_mobile=ancho < 600, has_touch=ancho < 600)
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url.startswith(APP) else r.fulfill(json={}))
    p.set_default_timeout(7000)
    p.add_init_script("localStorage.setItem('habit-solo-local','1')")
    p.clock.set_fixed_time('2026-09-10T07:00:00-04:00')
    p.goto(APP+'estudio')
    ids = p.evaluate("""preparada => {
        const {id} = est.crear({materiaNombre:'Álgebra',nombre:'Problemas',fecha:'2026-09-14',
            metaTipo:'ambas',metaEj:20,meta:{min:160},temas:[{t:'Práctica'}],
            config:{horaPref:'08:15',minDia:40,bloqueMin:40,vispera:'normal',repasos:false,ejDia:5}});
        const r = est.ruta(id);
        if (preparada) r.plan.forEach((b,i)=>{
            b.preparada={titulo:'Ecuaciones de primer grado',mod:Date.now(),curso:'algebra',
                claves:Array.from({length:5}, (_,j) => '7.1-'+(5*i+j+1)),min:40,cantidad:5};
        });
        save();
        return r.plan.map(b=>b.id);
    }""", preparada)
    assert len(set(ids)) == len(ids) == 4, ids
    p.clock.set_fixed_time('2026-09-12T10:35:12-04:00')
    p.reload()
    id0 = ids[0]
    hoja = p.locator('#sheet-body')
    acumulados = p.locator('#eu-acumulados')

    def ver_estudio():
        expect(acumulados).to_be_visible()
        if not acumulados.evaluate('e=>e.open'):
            acumulados.locator('summary').click()
        return acumulados.locator(f'[data-compensar="{id0}"]')

    if ancho == 320:
        p.locator('[data-term]').first.click()
        expect(hoja).to_contain_text('Queda estudio pendiente')
        expect(hoja.locator('#eu-t-si')).to_have_count(0)
        hoja.locator('#eu-t-ver').click()
        expect(hoja.locator(f'[data-compensar="{id0}"]')).to_be_visible()
        p.keyboard.press('Escape')
    assert not p.evaluate('id=>est.marcar(id,true)',id0)
    assert not p.evaluate('id=>est.marcar(id,true,{min:39,ej:5,cantidad:5})',id0)
    assert not p.evaluate('id=>est.marcar(id,true,{min:40,ej:4,cantidad:4})',id0)
    expect(ver_estudio()).to_be_visible()
    acumulados.locator(f'[data-eu-recuperar="{id0}"]').click()
    quitar = hoja.locator('#eu-b-quitar')
    assert not quitar.is_visible() or quitar.is_disabled()
    if preparada:
        hoja.locator('[data-sp-registrar]').click()
        p.locator('#sp-min').fill('15')
        p.locator('#sp-ej').fill('2')
        p.locator('#sp-anotar').click()
        p.reload()
        ver_estudio().click()
    else:
        p.keyboard.press('Escape')
        p.goto(APP+'agenda')
        p.locator('#view-agenda [data-acum-abrir]').click()
        compensar = hoja.locator(f'[data-compensar="{id0}"]')
        fila = hoja.locator('[data-acum-fila]').filter(has=p.locator(f'[data-compensar="{id0}"]'))
        expect(fila).to_have_count(1)
        expect(fila.locator('[data-acum-quitar],[data-acum-hecho]')).to_have_count(0)
        compensar.click()
        hoja.locator('#comp-atras').click()
        expect(compensar).to_be_visible()
        assert p.evaluate("id=>est.bloque(id).d",id0) == '2026-09-10'
        compensar.click()

    dia, hora = hoja.locator('#comp-dia'), hoja.locator('#comp-hora')
    expect(dia).to_be_visible()
    expect(hoja.locator('#comp-carga')).to_contain_text('40 min · 5 ejercicios')
    if preparada:
        expect(hoja).to_contain_text('25 min · 3 ejercicios')
    expect(dia).to_have_value('2026-09-13')
    # Otra sesión ocupa las 08:15. Se sugiere un inicio libre con diez minutos de margen.
    expect(hora).to_have_value('09:05')
    propuesta = p.evaluate("id=>estCompensacionInfo(id)",id0)
    assert [propuesta[k] for k in ('desde','min','cantidad','minHechos','cantidadHecha')] == [
        '2026-09-10', 40, 5, 15 if preparada else 0, 2 if preparada else 0], propuesta
    assert hoja.evaluate('e=>e.scrollWidth<=e.clientWidth+1')
    assert not p.evaluate("id=>estCompensar(id,'2026-09-11','13:25').ok",id0)
    assert p.evaluate("id=>est.bloque(id).d",id0) == '2026-09-10'
    destino = '2026-09-15' if preparada else '2026-09-13'
    dia.fill(destino)
    hoja.locator('#comp-hora-h').select_option('3')
    hoja.locator('#comp-hora-m').select_option('25')
    hoja.locator('#comp-hora-ap').select_option('PM')
    expect(hora).to_have_value('15:25')
    expect(hoja.locator('#comp-franja')).to_contain_text('3:25 PM')
    expect(hoja.locator('#comp-franja')).to_contain_text('4:05 PM')
    p.evaluate('window.planPrevio=structuredClone(est.rutas()[0].plan)')
    hoja.locator('#comp-ok').click()
    expect(dia).to_be_hidden()

    def estado():
        return p.evaluate("""id => {
            const r = est.rutas()[0], b = r.plan.find(x=>x.id===id), c=b?.compensacion;
            return {
                veces:r.plan.filter(x=>x.id===id).length, desde:c?.desde, fecha:b?.d, hora:b?.h,
                min:b?.min, cantidad:b?.preparada?.cantidad ?? b?.ej, objetivo:[c?.min,c?.cantidad],
                hecho:!!r.hechos[id], acumulado:estAcumulados().some(x=>x.id===id),
                tandas:(r.sesiones||[]).filter(x=>x.preparadaId===id).map(x=>[x.d,x.min,x.cantidad]),
                claves:b?.preparada?.claves||[]
            };
        }""", id0)

    esperado = {'veces': 1, 'desde': '2026-09-10', 'fecha': destino, 'hora': '15:25',
                'min': 40, 'cantidad': 5, 'objetivo': [40,5], 'hecho': False, 'acumulado': False,
                'tandas': [['2026-09-12',15,2]] if preparada else [],
                'claves': [f'7.1-{n}' for n in range(1,6)] if preparada else []}
    assert estado() == esperado, estado()
    # La sincronización con otra copia que aún tiene el día anterior conserva una sola sesión.
    assert p.evaluate('''id => {
        const plan = est.rutas()[0].plan, nuevo = plan.find(b=>b.id===id);
        return [[plan,planPrevio],[planPrevio,plan]].every(([a,b])=>{
            const filas = estFusionPlan(a,b,{},today()).filter(x=>x.id===id);
            return filas.length===1 && filas[0].d===nuevo.d && filas[0].h===nuevo.h &&
                filas[0].compensacion?.desde==='2026-09-10';
        });
    }''',id0)
    p.reload()
    assert estado() == esperado, estado()
    if not preparada:
        p.goto(APP+'agenda')
        p.evaluate('agDiaIr("2026-09-13")')
        filas = p.locator('.agd-fut .agm-it')
        comp = filas.filter(has_text='Compensación')
        expect(comp.locator('.actividad-nombre')).to_have_text('Álgebra')
        expect(comp).to_have_count(1)
        expect(comp.locator('[data-agm-quitar]')).to_have_count(0)
        expect(comp.locator('[data-ac-inicio]')).to_have_value('15:25')
        expect(comp.locator('[data-ac-fin]')).to_have_value('16:05')
        expect(filas.locator('.actividad-nombre').filter(has_text='Álgebra')).to_have_count(2)
        p.locator('.agd-fut [data-ag-confirmar]').click()
        p.reload()
        p.evaluate('agDiaIr("2026-09-13")')
        expect(comp).to_contain_text('3:25 PM–4:05 PM')
        expect(comp).to_contain_text('5 ejercicios')
        assert estado() == esperado, estado()
    p.evaluate('est.replanificar(est.rutas()[0].id)')
    p.evaluate('est.reacomodar(est.rutas()[0].id)')
    p.reload()
    assert estado() == esperado, estado()
    assert not p.evaluate("id=>est.marcar(id,true)",id0)
    assert not p.evaluate("id=>est.marcar(id,true,{min:24,ej:5,cantidad:3})",id0)
    assert not p.evaluate("id=>est.marcar(id,true,{min:40,ej:2,cantidad:2})",id0)
    assert estado() == esperado, estado()
    # Si vence otra vez, reaparece con el mismo identificador y objetivo.
    p.clock.set_fixed_time('2026-09-16T10:35:12-04:00')
    p.reload()
    esperado['acumulado'] = True
    assert estado() == esperado, estado()
    assert p.evaluate('id=>estCompensacionInfo(id).desde',id0)=='2026-09-10'
    # El trabajo real sí permite cerrar el bloque. Las tandas previas cuentan una vez.
    datos = {'min':25, 'ej':3, 'cantidad':3} if preparada else {'min':40, 'ej':5}
    if preparada:
        assert p.evaluate('args=>!!est.marcar(args.id,true,args.datos)',{'id':id0,'datos':datos})
    else:
        p.goto(APP+'estudio')
        expect(ver_estudio()).to_be_visible()
        acumulados.locator(f'[data-eu-recuperar="{id0}"]').click()
        hoja.locator('[data-comp]').first.click()
        hoja.locator('[data-exq="min"]').fill('39')
        hoja.locator('[data-exq="ej"]').fill('5')
        hoja.locator('#exc-ok').click()
        expect(hoja.locator('#exc-objetivo')).to_contain_text('al menos 40 min')
        assert estado() == esperado, estado()
        hoja.locator('[data-exq="min"]').fill('40')
        hoja.locator('#exc-ok').click()
    p.reload()
    esperado.update({'acumulado':False,'hecho':True})
    assert estado() == esperado, estado()
    assert p.evaluate('''() => {
        const real=est.real(est.rutas()[0].id);
        return [real.min,real.ej];
    }''')==[40,5]
    assert not errores, errores
    print(ancho, 'Ruta preparada con avance' if preparada else 'Ruta normal',
          'compensación, objetivos, bloqueo de cierre parcial y recálculo verificados', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        with pw.chromium.launch(executable_path=which('chromium')) as browser:
            comprobar(browser, 320, False)
            comprobar(browser, 390, True)
            comprobar(browser, 1280, False)
