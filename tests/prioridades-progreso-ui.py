"""Prioridades. Avance, motivo y acceso a la fuente con datos locales ficticios."""
from pathlib import Path
from shutil import which
from playwright.sync_api import sync_playwright,expect

HTML=(Path(__file__).resolve().parents[1]/'index.html').read_bytes()
APP='https://app.test/?v=prioridades'


def probar(b,ancho):
    p=b.new_page(viewport={'width':ancho,'height':844},timezone_id='America/Caracas',
                 is_mobile=ancho<600,has_touch=ancho<600,service_workers='block')
    errores=[]
    p.on('pageerror',lambda e: errores.append(e.stack))
    p.route('**/*',lambda r:r.fulfill(body=HTML,content_type='text/html') if r.request.url==APP else r.fulfill(json={}))
    p.set_default_timeout(10000)
    p.add_init_script("localStorage.setItem('habit-solo-local','1')")
    p.clock.set_fixed_time('2026-12-27T15:00:00-04:00')
    p.goto(APP)
    q=p.locator
    expect(q('#pr-progreso .pr-empezar')).to_be_visible()
    expect(q('.pr-directos [data-pr-ir]')).to_have_count(6)
    p.evaluate("""() => {
      const datos=[['Aprender idiomas',8,'Hablar con mi familia'],['Leer relatos',6,''],['Terminar mi curso',4,''],['Escribir cuentos',0,'']];
      state.enfoque.metas=mtNorm(datos.map(([t,n,porque],i)=>({id:'m'+i,t,modo:'numero',meta:10,
        metrica:'Cantidad',unidad:'sesiones',porque,fecha:hbDiaMas(today(),i+2),avances:[{id:'p'+i,d:today(),n}]})));
      localStorage.setItem('accesos-prioritarios',JSON.stringify(['journal','agenda','hoy','tareas','libro']));
      save();
    }""")
    p.reload()
    expect(q('.pr-objetivo')).to_contain_text('Aprender idiomas')
    expect(q('.pr-dato')).to_contain_text('80%')
    expect(q('.pr-dato')).to_contain_text('8 de 10 sesiones')
    expect(q('.pr-razon')).to_contain_text('Hablar con mi familia')
    expect(q('.pr-otras button')).to_have_count(2)
    expect(q('#pr-progreso')).to_be_in_viewport(ratio=1)
    original=p.evaluate('JSON.stringify(state.enfoque.metas)')
    if ancho>940:
        assert q('#pr-diarias').bounding_box()['x']>q('#pr-progreso').bounding_box()['x']
    assert p.evaluate("['#pr-progreso','#pr-diarias','#ag-plan','.pr-directos'].every(s=>{const b=document.querySelector(s);return b.scrollWidth<=b.clientWidth+1})")
    q('.pr-todas').click()
    expect(q('#pr-mis-metas article')).to_have_count(4)
    q('.pr-hoja input').fill('relatos')
    expect(q('#pr-mis-metas article:visible')).to_have_count(1)
    q('[data-pr-pin="1"]').click()
    expect(q('.pr-objetivo')).to_contain_text('Leer relatos')
    q('.pr-razon').click()
    q('#pr-porque').fill('Aprender vocabulario <img src=x>')
    q('.pr-hoja button[type=submit]').click()
    p.reload()
    expect(q('.pr-objetivo')).to_contain_text('Leer relatos')
    expect(q('.pr-razon')).to_contain_text('Aprender vocabulario <img src=x>')
    expect(q('.pr-razon img')).to_have_count(0)
    assert p.evaluate('JSON.stringify(state.enfoque.metas)')==original
    q('.pr-objetivo').click()
    expect(q('#mt-f-edit')).to_be_visible()
    p.keyboard.press('Escape')
    q('.pr-areas').click()
    expect(q('#view-patrones')).to_be_visible()
    expect(q('#pr-progreso')).to_be_hidden()
    q('#buscar-opciones').click()
    expect(q('#buscar-opciones-lista .bo-directo').first).to_contain_text('Journal')
    q('#buscar-opciones-campo').fill('Mis áreas personales')
    q('#buscar-opciones-campo').press('Enter')
    expect(q('#pt-personal')).to_be_visible()
    assert not errores,errores
    print(ancho, 'avance, selección, motivo, navegación y metas originales intactas')
    p.close()


if __name__=='__main__':
    with sync_playwright() as pw,pw.chromium.launch(executable_path=which('chromium')) as b:
        for ancho in [320,390,1280]:
            probar(b,ancho)
