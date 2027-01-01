"""Mi día. Red y dictado simulados, sin enviar reflexiones a ningún servidor."""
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
    p.add_init_script("""localStorage.setItem('habit-solo-local','1');
      window.OrgAndroid={dictar:id=>queueMicrotask(()=>window.opDictado(id,'Texto dictado','ok'))}""")
    p.clock.set_fixed_time('2026-09-10T09:30:00-04:00')
    p.goto(APP)
    p.evaluate("PT.ir('diario')")
    root=p.locator('#pt-diario')
    def abrir():
        p.reload()
        p.evaluate("PT.ir('diario')")
    campo=root.locator('#pd-r-0')
    estado=root.locator('[data-pd-estado]')
    diario=root.locator('#pd-journal')
    guardar=root.locator('#pd-guardar')
    guardar.click()
    expect(estado).to_contain_text('Puntúa')
    root.locator('[data-pd-nota="4"]').click()
    campo.fill('Escrito')
    root.locator('[data-dictar=pd-r-0]').click()
    expect(campo).to_have_value('Escrito Texto dictado')
    root.locator('[data-pd-opciones] summary').first.click()
    root.locator('#pd-grupo').select_option('Carrera')
    root.locator('#pd-propia').fill('¿Qué significa <ser> mejor?')
    root.locator('#pd-agregar').click()
    root.locator('#pd-r-2').fill('Probar algo nuevo.')
    root.locator('#pd-notas').fill('Notas privadas')
    abrir()
    expect(estado).to_contain_text('Borrador')
    expect(campo).to_have_value('Escrito Texto dictado')
    expect(root.locator('#pd-r-2')).to_have_value('Probar algo nuevo.')
    expect(diario).not_to_be_checked()
    guardar.click()
    expect(estado).to_contain_text('Guardado en Mi día.')
    assert p.evaluate('state.enfoque.diario.length')==0
    assert p.evaluate('PT.miDia()')=={'d':'2026-09-10','valor':4,'cantidad':2}
    diario.check()
    guardar.click()
    expect(estado).to_contain_text('Mi día y Journaling')
    assert p.evaluate('state.enfoque.diario.length')==1
    assert 'Notas privadas' in p.evaluate('state.enfoque.diario[0].txt')
    campo.fill('Una corrección')
    diario.check()
    guardar.click()
    abrir()
    assert p.evaluate('state.enfoque.diario.length')==1
    assert 'Una corrección' in p.evaluate('state.enfoque.diario[0].txt')
    p.evaluate("PT.cambiarDia('2026-09-09')")
    expect(campo).to_have_value('')
    expect(root.locator('#pd-r-2')).to_have_value('')
    root.locator('[data-pd-nota="3"]').click()
    guardar.click()
    expect(root.locator('#pd-hist')).to_contain_text('Historial · 2')
    root.locator('#pd-hist summary').click()
    root.locator('[data-pd-dia="2026-09-10"]').click()
    expect(campo).to_have_value('Una corrección')
    p.evaluate("state.enfoque.diario[0].txt='Corrección en el diario';save()")
    diario.check()
    guardar.click()
    expect(estado).to_contain_text('Se conserva tu edición')
    assert p.evaluate('state.enfoque.diario[0].txt')=='Corrección en el diario'
    assert root.evaluate('e=>e.scrollWidth<=e.clientWidth+1')
    assert not errores,errores
    print(ancho,'preguntas, dictado, fecha, borrador y envío optativo sin duplicados',flush=True)
    p.close()

if __name__=='__main__':
    with sync_playwright() as pw,pw.chromium.launch(executable_path=which('chromium')) as b:
        for ancho in [320,390,1280]: probar(b,ancho)
