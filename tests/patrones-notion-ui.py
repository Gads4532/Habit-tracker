"""Importar y devolver una revisión voluntaria. Página, cuenta y datos sintéticos."""
from pathlib import Path
from shutil import which
import json
from playwright.sync_api import expect, sync_playwright

HTML=(Path(__file__).resolve().parents[1]/'index.html').read_bytes()
APP='https://app.test/?v=patrones&pt=vinculo'


def probar(b, ancho):
    p=b.new_page(viewport={'width':ancho,'height':844},service_workers='block',timezone_id='America/Caracas')
    errores=[]
    p.on('pageerror',lambda e: errores.append(e.stack))
    p.route('**/*',lambda r:r.fulfill(body=HTML,content_type='text/html') if r.request.url.startswith(APP) else r.fulfill(json={}))
    p.add_init_script("localStorage.setItem('habit-solo-local','1')")
    p.set_default_timeout(10000)
    p.goto(APP)
    q=p.locator
    expect(q('#pt-plan-file')).to_be_visible()
    plantilla={'formato':'areas-personales-v1','areas':[{'nombre':'Área de prueba','proposito':'Leer <img src=x>','accion':'Buscar un texto'}]}
    q('#pt-plan-file').set_input_files({'name':'archivo.json','mimeType':'application/json','buffer':json.dumps(plantilla).encode()})
    expect(q('.pt-vinculo')).to_have_count(1)
    assert not q('.pt-vinculo img').count()
    q('#pt-v-cancelar').click()
    assert p.evaluate('PT.personales().length===0')
    p.evaluate("""()=>{window.envios=[];
      window.ptPaginaPlan=async(i,e)=>e?envios.push(e):[
        ...Array.from({length:15},(_,j)=>[(j+1)+'. Ejemplo '+j,'Mi propósito','Acción opcional']),
        '16. Ejemplo extra. Una frase.','17. Otra dimensión. Otra frase.'
      ];}""")
    q('#pt-plan-url').fill('https://www.notion.so/p/'+32*'a')
    q('#pt-traer').click()
    expect(q('.pt-vinculo')).to_have_count(17)
    assert p.evaluate('PT.personales().length===0 && !envios.length')
    q('#pt-v-confirmar').click()
    assert p.evaluate('PT.personales().length===17 && !state.habits.length && !envios.length')
    p.reload()
    p.evaluate("""()=>{window.envios=[];window.ptPaginaPlan=async(i,e)=>envios.push(e)}""")
    q('#pt-devolver').click()
    expect(q('#pt-v-confirmar')).to_be_disabled()
    q('.pt-vinculo input').first.check()
    q('#pt-v-confirmar').click()
    expect(q('#pt-personal')).to_be_visible()
    assert p.evaluate("envios.length===1 && envios[0].length===2 && envios[0][1].startsWith('Área · Ejemplo 0')")
    assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
    assert not errores,errores
    print(ancho,'archivo, 17 áreas, vista previa, ninguna alta de Agenda y envío selectivo')
    p.close()


with sync_playwright() as pw:
    navegador=pw.chromium.launch(executable_path=which('chromium'))
    for ancho in [320,1280]:
        probar(navegador,ancho)
    navegador.close()
