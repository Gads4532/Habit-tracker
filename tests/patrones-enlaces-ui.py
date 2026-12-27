"""Enlaces de Hábitos a metas de Patrones. Perfil y red simulados."""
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
    p.set_default_timeout(6000)
    p.add_init_script("localStorage.setItem('habit-solo-local','1')")
    p.clock.set_fixed_time('2026-09-10T09:30:00-04:00')
    p.goto(APP)
    p.evaluate("""() => {
        const meta={id:'a',t:'Caminar <más>',area:'cuerpo',u:'km',a:0,b:50,inicio:today(),fin:'2026-12-01',
          vinc:['previo'],auto:['previo']};
        PT.ir('metas');
        PT.write({'metas:g:a':meta,'metas:g:b':{...meta,id:'b',t:'Leer',vinc:[],auto:[],u:'páginas'},
          'metas:g:c':{...meta,id:'c',archivo:true,t:'Archivo'}});
        PT.ver('hoy');
        openForm();
    }""")
    grupo=p.locator('#hb-medicion')
    selector=p.locator('#hb-meta-vinculo')
    aut=p.locator('#hb-meta-auto')
    ir=p.locator('#hb-meta-ir')
    guardar=p.locator('#form .dialog-actions [type=submit]')
    def medicion():
        grupo.locator(':scope > summary').click()
        expect(selector).to_be_visible()
    def leer(m):
        return p.evaluate("id=>PT.get('metas:g:'+id)",m)
    def editar():
        p.evaluate("id=>openForm(state.habits.find(h=>h.id===id))",hid)
        medicion()
    p.locator('#hb-edit-nombre').fill('Pasear')
    medicion()
    expect(selector.locator('option')).to_have_count(3)
    selector.select_option('a')
    expect(aut).to_be_disabled()
    grupo.locator('.seg label').filter(has_text='Cantidad').click()
    p.locator('#hb-meta').fill('800')
    p.locator('#hb-unidad').fill('m')
    aut.check()
    assert p.locator('#form').evaluate('e=>e.scrollWidth<=e.clientWidth+1')
    ir.click()
    expect(p.locator('#form-dialog')).not_to_be_visible()
    expect(p.locator('#pt-metas h3').first).to_have_text('Caminar <más>')
    hid=p.evaluate('state.habits.at(-1).id')
    assert leer('a')['vinc']==['previo',hid]
    assert leer('a')['auto']==['previo',hid]
    p.evaluate("id=>{state.log[id]={[today()]:'full'};save()}",hid)
    p.reload()
    p.evaluate("PT.abrirMeta('a')")
    expect(p.locator('#pt-metas')).to_contain_text('0,8 de 50 km')
    p.locator('#pt-metas summary').filter(has_text='Hábitos').click()
    p.locator('[data-pm^="edithab:"]').first.click()
    medicion()
    expect(selector).to_have_value('a')
    expect(aut).to_be_checked()
    aut.uncheck()
    guardar.click()
    expect(p.locator('#pt-metas')).to_contain_text('0 de 50 km')
    assert leer('a')['auto']==['previo']
    editar()
    expect(aut).not_to_be_checked()
    selector.select_option('b')
    expect(aut).to_be_disabled()
    p.locator('#cancel').click()
    assert leer('a')['vinc']==['previo',hid]
    editar()
    selector.select_option('b')
    guardar.click()
    assert leer('a')['vinc']==leer('a')['auto']==['previo']
    assert leer('b')['vinc']==[hid] and leer('b')['auto']==[]
    editar()
    selector.select_option('')
    guardar.click()
    assert leer('b')['vinc']==[]
    assert leer('c')['vinc']==['previo']
    editar()
    selector.select_option('a')
    p.evaluate("PT.put('metas:g:a',{...PT.get('metas:g:a'),archivo:true})")
    guardar.click()
    assert leer('a')['archivo'] and leer('a')['vinc']==['previo']
    p.evaluate('openForm(null,{rutina:true})')
    expect(selector).to_have_count(0)
    p.locator('#cancel').click()
    assert not errores,errores
    print(ancho,'nuevo hábito, salto, corrección, cambio de meta, cancelación y archivo',flush=True)
    p.close()

if __name__=='__main__':
    with sync_playwright() as pw,pw.chromium.launch(executable_path=which('chromium')) as b:
        for ancho in [320,1280]: probar(b,ancho)
