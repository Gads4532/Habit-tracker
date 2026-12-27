"""Prueba el flujo local desde la descarga hasta MCP y la revisión de hábitos."""
import json
from pathlib import Path
from shutil import which
from subprocess import run
from tempfile import TemporaryDirectory
from playwright.sync_api import sync_playwright,expect

REPO=Path(__file__).resolve().parents[1]
HTML=(REPO/'index.html').read_bytes()
APP='https://app.test/?v=patrones'


def probar(browser, ancho):
    p=browser.new_page(viewport={'width':ancho,'height':820},timezone_id='America/Caracas',
        is_mobile=ancho<600,has_touch=ancho<600,service_workers='block',accept_downloads=True)
    errores=[]
    p.on('pageerror',lambda e: errores.append(e.stack))
    p.route('**/*',lambda r:r.fulfill(body=HTML,content_type='text/html') if r.request.url==APP else r.fulfill(json={}))
    p.set_default_timeout(10000)
    p.add_init_script("localStorage.setItem('habit-solo-local','1')")
    p.clock.set_fixed_time('2026-09-10T09:30:00-04:00')
    p.goto(APP)
    p.evaluate("""() => {
        PT.ir('conectar');
        state.habits=[{id:'p',nombre:'Meditar',accionNombre:'',modo:'check',creado:'2026-09-01',dias:[0,1,2,3,4,5,6],horas:[]}];
        state.log.p={'2026-09-09':'full','2026-09-05':''};
        PT.write({'metas:g:a':{id:'a',t:'Caminar <más>',area:'cuerpo',u:'km',a:0,b:50,inicio:today(),fin:'2026-12-01',
          vinc:[],auto:[]},'metas:p:a:2026-09-10':{d:today(),v:10},'diario:dia:2026-09-10':{nota:'PRIVADO'}});
        PT.pintar()
    }""")
    root=p.locator('#pt-conectar')
    def item(k):return root.locator('#pc-'+k)
    def previa():return json.loads(item('previa').text_content())
    esperado={'formato':'patrones-resumen-v1','fecha':'2026-09-10','estadisticas':{'previstos':7,'hechos':1}}
    assert previa()==esperado,previa()
    item('estadisticas').uncheck()
    expect(item('exportar')).to_be_disabled()
    item('habitos').check()
    item('metas').check()
    assert previa()['habitos']==[{'nombre':'Hábito 1','hecho':False}]
    assert previa()['metas']==[{'nombre':'Meta 1','porcentaje':20}]
    item('fecha').fill('2026-09-09')
    assert previa()['habitos'][0]['hecho'] is True
    assert not previa()['metas']
    item('fecha').fill('2026-09-10')
    item('nombres').check()
    assert previa()['metas'][0]['nombre']=='Caminar <más>'
    assert 'PRIVADO' not in item('previa').text_content()
    with TemporaryDirectory() as carpeta,p.expect_download() as desc:
        item('exportar').click()
        archivo=Path(carpeta)/'resumen.json'
        desc.value.save_as(archivo)
        assert json.loads(archivo.read_text())==previa()
        secuencia=[{'id':1,'method':'initialize','params':{'protocolVersion':'2025-11-25'}},
                   {'method':'notifications/initialized'},{'id':2,'method':'tools/call','params':{'name':'resumen_metas'}}]
        entrada=''.join(json.dumps({'jsonrpc':'2.0',**s})+'\n' for s in secuencia)
        salida=run(['node',REPO/'herramientas/patrones-mcp.mjs',archivo],input=entrada,check=True,timeout=8,text=True,capture_output=True)
        assert json.loads(json.loads(salida.stdout.splitlines()[-1])['result']['content'][0]['text'])['metas']==previa()['metas']
    root.locator('summary').filter(has_text='Importar hábitos').click()
    def subir(s,ext='csv'):
        item('archivo').set_input_files({'name':'resumen.'+ext,'mimeType':'text/csv' if ext=='csv' else 'application/json','buffer':s.encode()})
    subir('{"habits":[],"diario":"PRIVADO"}','json')
    expect(item('aviso')).to_contain_text('incompatible')
    subir('nombre,fecha\nLeer,2026-02-29')
    expect(item('aviso')).to_contain_text('incompatible')
    CSV='nombre,fecha,hecho\n"Mover, hoy",2026-09-08,1\nMeditar,2026-09-09,1\nMeditar,2026-09-08,1\nMeditar,2026-09-05,1\nMeditar,2026-09-08,1\nOmitir,2026-09-08,0\nOtro,2026-09-07,1'
    subir(CSV)
    expect(item('aviso')).to_contain_text('3 marcas nuevas')
    assert p.evaluate('state.habits.length')==1
    item('cancelar').click()
    assert p.evaluate('state.habits.length')==1
    subir(CSV)
    item('grupo-2').uncheck()
    assert root.evaluate('e=>e.scrollWidth<=e.clientWidth+1')
    item('aplicar').click()
    expect(item('aviso')).to_contain_text('Importación guardada · 2 marcas')
    assert p.evaluate("state.log.p['2026-09-05']")=='' and p.evaluate("state.log.p['2026-09-08']")=='full'
    assert p.evaluate("state.habits.length")==2
    p.reload()
    p.evaluate("PT.ir('conectar')")
    assert p.evaluate("state.habits.at(-1).nombre")=='Mover, hoy'
    root.locator('summary').filter(has_text='Importar hábitos').click()
    subir('[{"habit":"Mover, hoy","date":"2026-09-08","done":true}]','json')
    expect(item('aviso')).to_contain_text('Sin días cumplidos nuevos')
    subir('[{"habit":"Leer","date":"2026-09-09","done":true}]','json')
    item('aplicar').click()
    expect(item('aviso')).to_contain_text('Importación guardada · 1 marcas')
    assert p.evaluate("state.habits.length")==3
    assert not errores,errores
    print(ancho,'descarga MCP, lectura por stdio, privacidad, fechas, CSV, JSON, cancelación y deduplicación',flush=True)
    p.close()

if __name__=='__main__':
    with sync_playwright() as pw,pw.chromium.launch(executable_path=which('chromium')) as b:
        for ancho in [320,1280]: probar(b,ancho)
