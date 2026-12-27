"""Metas medibles por fecha. Cuenta y red simuladas."""
from pathlib import Path
from shutil import which
from playwright.sync_api import sync_playwright,expect

HTML=(Path(__file__).resolve().parents[1]/'index.html').read_bytes()
APP='https://app.test/?v=patrones'


def probar(browser, ancho):
    p=browser.new_page(viewport={'width':ancho,'height':820},timezone_id='America/Caracas',
        is_mobile=ancho<600,has_touch=ancho<600,color_scheme='dark' if ancho==390 else 'light',
        service_workers='block')
    errores=[]
    p.on('pageerror',lambda e: errores.append(e.stack))
    p.route('**/*',lambda r:r.fulfill(body=HTML,content_type='text/html') if r.request.url==APP else r.fulfill(json={}))
    p.set_default_timeout(6000)
    p.add_init_script("localStorage.setItem('habit-solo-local','1')")
    p.clock.set_fixed_time('2026-09-10T09:30:00-04:00')
    p.goto(APP)
    p.evaluate("""() => {
        state.habits.push({id:'correr',nombre:'Correr',modo:'veces',meta:500,unidadCantidad:'m',
          dias:[0,1,2,3,4,5,6],creado:today(),horas:[]});
        state.log.correr={[today()]:'full'};
        state.progreso.correr={[today()]:750};
        save(); PT.ir('metas');
    }""")
    root=p.locator('#pt-metas')
    def boton(accion):
        return root.locator(f'[data-pm="{accion}"]')
    def campo(nombre):
        return root.locator(f'[name="{nombre}"]')
    def enviar():
        root.locator('button[type=submit]').click()
    def abrir(seccion):
        root.locator('summary').filter(has_text=seccion).first.click()
    def cabe():
        assert root.evaluate('e=>e.scrollWidth<=e.clientWidth+1')
    def reabrir():
        p.reload()
        p.evaluate("PT.ir('metas')")
        root.locator('.pm-fila button').filter(has_text='Correr').first.click()
    boton('crear').click()
    campo('modelo').select_option('p1')
    expect(campo('area')).to_have_value('cuerpo')
    campo('b').fill('10')
    campo('fin').fill('2026-09-20')
    campo('n').select_option('3')
    abrir('Vincular hábitos')
    campo('vinc').check()
    campo('auto').check()
    cabe()
    enviar()
    expect(root).to_contain_text('0,75 de 10 km')
    assert abs(p.evaluate('PT.metasArea(today())[0].avance')-.075)<1e-8
    expect(root).to_contain_text('Hitos · 3')
    p.clock.set_fixed_time('2026-09-15T09:30:00-04:00')
    p.evaluate("state.log.correr[today()]='full';save()")
    reabrir()
    expect(root).to_contain_text('1,25 de 10 km')
    expect(root).to_contain_text('Con retraso')
    assert p.evaluate("PT.metasArea(today())[0].estado")=='Con retraso'
    assert abs(p.evaluate("PT.resumenMetas('2026-09-10').avance")-.075)<1e-8
    assert abs(p.evaluate("PT.resumenMetas().avance")-.125)<1e-8
    assert p.evaluate("PT.abrirMeta(PT.metasArea(today())[0].id)")
    boton('reajustar').click()
    assert campo('fin').input_value()>'2026-09-20'
    campo('fin').fill('2026-10-10')
    enviar()
    reabrir()
    expect(root).to_contain_text('1,25 de 10 km')
    boton('anotar').click()
    campo('v').fill('4')
    enviar()
    expect(root).to_contain_text('4 de 10 km')
    abrir('Historial')
    root.locator('[data-pm^="metas:p:"]').first.click()
    campo('v').fill('3')
    campo('d').fill('2026-09-14')
    enviar()
    reabrir()
    expect(root).to_contain_text('3,5 de 10 km')
    abrir('Hitos')
    root.locator('[data-pm^="metas:h:"]').first.click()
    campo('t').fill('Empieza <con> una vuelta')
    enviar()
    abrir('Hitos')
    expect(root).to_contain_text('Empieza <con> una vuelta')
    cabe()
    if ancho==390:
        abrir('Fotos de progreso')
        boton('foto').click()
        campo('foto').set_input_files(str(Path(__file__).resolve().parents[1]/'icon-192.png'))
        enviar()
        expect(root.locator('img.pm-visual')).to_be_visible()
        reabrir()
        abrir('Fotos de progreso')
        expect(root.locator('img.pm-visual')).to_be_visible()
        root.locator('[data-pm^="metas:f:"]').first.click()
        campo('d').fill('2026-09-11')
        enviar()
        assert root.locator('img.pm-visual').get_attribute('alt').startswith('Foto del 11 ')
        root.locator('[data-pm^="metas:f:"]').first.click()
        boton('eliminar').click()
        boton('eliminar').click()
        expect(root).to_contain_text('Fotos de progreso · 0')
    abrir('Opciones')
    boton('archivar').click()
    abrir('Archivadas')
    root.locator('.pm-fila button').first.click()
    abrir('Opciones')
    boton('archivar').click()
    reabrir()
    expect(root).to_contain_text('3,5 de 10 km')
    boton('volver').click()
    boton('crear').click()
    campo('modelo').select_option('p3')
    enviar()
    boton('anotar').click()
    campo('v').fill('90')
    enviar()
    expect(root).to_contain_text('90 de 90 min · Lograda')
    assert p.evaluate("state.log.correr[today()]")=='full'
    assert not errores,errores
    print(ancho,'unidades, totales, hitos, reajustes, bajar un valor y persistencia',flush=True)
    p.close()

if __name__=='__main__':
    with sync_playwright() as pw,pw.chromium.launch(executable_path=which('chromium')) as b:
        for ancho in [320,390,1280]: probar(b,ancho)
