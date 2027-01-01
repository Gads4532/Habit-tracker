"""Áreas personales. Datos ficticios y cuenta local, sin red."""
from pathlib import Path
from shutil import which
from playwright.sync_api import sync_playwright,expect

HTML=(Path(__file__).resolve().parents[1]/'index.html').read_bytes()
APP='https://app.test/?v=patrones'


def probar(browser, ancho):
    p=browser.new_page(viewport={'width':ancho,'height':820},timezone_id='America/Caracas',
        is_mobile=ancho<600,has_touch=ancho<600,service_workers='block')
    errores=[]
    p.on('pageerror',lambda e: errores.append(e.stack))
    p.route('**/*',lambda r:r.fulfill(body=HTML,content_type='text/html') if r.request.url==APP else r.fulfill(json={}))
    p.set_default_timeout(10000)
    p.add_init_script("localStorage.setItem('habit-solo-local','1')")
    p.clock.set_fixed_time('2026-09-10T09:30:00-04:00')
    p.goto(APP)
    p.evaluate("""() => {
        PT.ir('personal');
        state.habits=[{id:'p',nombre:'Practicar',accionNombre:'',modo:'check',creado:'2026-09-01',dias:[0,1,2,3,4,5,6],horas:[]}];
        state.log.p={[today()]:'full'};
        PT.write({'metas:g:a':{id:'a',t:'Caminar',area:'cuerpo',u:'km',a:0,b:50,inicio:today(),fin:'2026-12-01',
          vinc:[],auto:[]},'metas:p:a:2026-09-10':{d:today(),v:10}});
        PT.pintar()
    }""")
    root=p.locator('#pt-personal')
    def boton(k):return root.locator(f'[data-personal="{k}"]')
    def campo(k):return root.locator(f'[name="{k}"]')
    def guardar():root.locator('button[type=submit]').click()
    def areas():return p.evaluate('PT.personales()')
    def abrir():
        p.reload()
        p.evaluate("PT.ir('personal')")
    def vincular():
        for k in ['habitos','metas']:
            root.locator(f'details:has(input[name="{k}"]) summary').click()
            campo(k).check()
    expect(root.locator('button.primary')).to_have_text('Traer o enviar mi plan')
    assert not p.evaluate("PT.guardarPersonales([{nombre:'Prueba'},{nombre:'   '}])")
    assert not areas()
    seis=p.evaluate('PT.areas()')
    assert len(seis)==6
    boton('nueva').click()
    campo('nombre').fill('Jardín <verde>')
    campo('proposito').fill('Cultivar')
    campo('accion').fill('Regar\nPodar')
    vincular()
    guardar()
    original=areas()[0]
    assert original['accion']=='Regar\nPodar' and original['habitos']==['p'] and original['metas']==['a']
    assert p.evaluate("""() => PT.guardarPersonales(Array.from({length:16},(_,i)=>
        ({nombre:'Área '+i,proposito:'Prueba',accion:'Escribir'})))""")
    assert p.evaluate("""() => PT.guardarPersonales([{id:PT.personales()[0].id,nombre:'Jardín renovado',
        proposito:'Cultivar en casa',accion:'Regar\\nPodar'}])""")
    assert p.evaluate("PT.guardarPersonales([{nombre:'Área 0',proposito:'Cambio'}])")
    assert len(areas())==17 and areas()[0]['habitos']==['p'] and areas()[0]['metas']==['a']
    abrir()
    boton('1').click()
    boton('editar').click()
    vincular()
    guardar()
    expect(root.locator('[data-pa-total]')).to_have_text('Hoy · 1 de 1 hábitos · Metas · 20 %')
    assert p.evaluate('PT.areas()')==seis
    boton('0').click()
    expect(root).to_contain_text('Cultivar en casa')
    assert root.evaluate('e=>e.scrollWidth<=e.clientWidth+1')
    root.locator('#pa-accion').select_option('1')
    boton('habito').click()
    expect(p.locator('#hb-edit-nombre')).to_have_value('Podar')
    p.locator('#cancel').click()
    assert len(areas()[0]['habitos'])==1 and p.evaluate('state.habits.length')==1
    root.locator('#pa-vincular').check()
    boton('habito').click()
    p.locator('#form .dialog-actions [type=submit]').click()
    p.wait_for_function("PT.personales()[0].habitos.length===2")
    abrir()
    boton('0').click()
    expect(root.locator('#pa-vincular')).not_to_be_checked()
    root.locator('#pa-vincular').check()
    boton('meta').click()
    expect(p.locator('#pt-metas [name=t]')).to_have_value('Regar')
    assert len(areas()[0]['metas'])==1 and p.evaluate('PT.metasArea().length')==1
    p.locator('#pt-metas button[type=submit]').click()
    abrir()
    assert len(areas()[0]['metas'])==2 and len(areas()[1]['metas'])==1
    assert len(areas()[0]['habitos'])==2 and len(areas()[1]['habitos'])==1
    assert p.evaluate('state.habits.length')==2
    assert not errores,errores
    print(ancho,'17 áreas, 6 indicadores, deduplicación, actualización y borradores opcionales',flush=True)
    p.close()

if __name__=='__main__':
    with sync_playwright() as pw,pw.chromium.launch(executable_path=which('chromium')) as b:
        for ancho in [320,1280]: probar(b,ancho)
