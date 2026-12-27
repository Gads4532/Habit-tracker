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
    expect(q('.pr-objetivo .pr-dato')).to_contain_text('80%')
    expect(q('.pr-objetivo .pr-dato')).to_contain_text('8 de 10 sesiones')
    expect(q('.pr-razon')).to_contain_text('Hablar con mi familia')
    expect(q('.pr-widget')).to_have_count(1)
    expect(q('.pr-resumen [data-pr-hoy]')).to_be_visible()
    expect(q('#pr-progreso [data-pr-ampliar]')).to_have_text('Ver todas (4) ›')
    q('.pr-resumen [data-pr-revision]').click()
    expect(q('.pr-dias button')).to_have_count(7)
    assert q('.pr-dias').evaluate("e=>getComputedStyle(e).display==='grid' && e.scrollWidth<=e.clientWidth+1")
    assert q('[data-pr-plazo]').evaluate_all("bs=>bs.every(b=>b.getBoundingClientRect().height>=44)")
    expect(q('[data-pr-vence]')).to_have_count(0)  # Domingo
    q('[data-pr-plazo="mes"]').click()
    expect(q('[data-pr-vence]')).to_have_count(3)  # Hasta el 31
    q('[data-pr-plazo="fase"]').click()
    expect(q('[data-pr-vence]')).to_have_count(4)
    q('[data-pr-vence]').first.click()
    expect(q('#mt-f-edit')).to_be_visible()
    p.keyboard.press('Escape')
    q('#pr-progreso [data-pr-ampliar]').click()
    expect(q('.pr-otras [data-pr-ficha]')).to_have_count(3)
    expect(q('#pr-progreso .pr-tit')).to_be_in_viewport(ratio=1)
    expect(q('.pr-widget')).to_have_count(4)
    expect(q('.pr-dato b')).to_have_text(['80%','60%','40%','0%'])
    assert q('.pr-pan').bounding_box()['width']>(ancho*.7 if ancho<600 else 300)
    assert q('.pr-dato b').evaluate_all("bs=>bs.every(b=>parseFloat(getComputedStyle(b).fontSize)>=44)")
    if ancho<600:
        q('#pr-salto-dia').click()
        expect(q('#pr-diarias')).to_be_in_viewport()
        q('#pr-volver-metas').click()
        expect(q('[data-pr-resumir]')).to_be_in_viewport()
    q('#pr-progreso [data-pr-ficha="3"]').click()
    expect(q('#mt-f-edit')).to_be_visible()
    p.keyboard.press('Escape')
    q('#pr-progreso [data-pr-fijar-meta="3"]').click()
    expect(q('.pr-objetivo')).to_contain_text('Escribir cuentos')
    q('#pr-progreso [data-pr-fijar-meta="0"]').click()
    expect(q('.pr-objetivo')).to_contain_text('Aprender idiomas')
    original=p.evaluate('JSON.stringify(state.enfoque.metas)')
    expect(q('.pr-presente')).to_contain_text('Fase actual')
    expect(q('.pr-plazo')).to_contain_text('Fase 1 (3 meses)')
    expect(q('.pr-tramos [aria-current]')).to_have_text('Fase 1')
    assert p.evaluate('''() => {
        const f={dePlan:true,meses:6,inicio:'2024-01-31',esPlazo:true};
        const ms=[{...f,inicio:'2023-01-01'},{...f,hecha:true},f,{inicio:'2022-01-01',esPlazo:true}];
        const fase=prFases(ms,'2024-04-29');
        return fase.actual===1 && fase.tramo(2).desde==='2024-04-30' && fase.tramo(3).desde==='2024-07-31'
          && fase.meta({...f,fecha:'2024-07-31'})===2 && fase.meta(f)===2
          && prFases(ms,'2024-04-30').actual===2 && prFases(ms,'2025-01-31').actual===5
          && !prFases(ms,'2024-01-30').actual;
    }''')
    q('[data-pr-fases]').click()
    q('#pr-inicio-plan').fill('2026-07-01')
    q('.pr-fecha button[type=submit]').click()
    p.reload()
    expect(q('.pr-plazo')).to_contain_text('Fase 2 (6 meses)')
    q('#pr-progreso [data-pr-ampliar]').click()
    expect(q('.pr-tramos [aria-current]')).to_have_text('Fase 2')
    expect(q('.pr-widget .pr-categoria').first).to_contain_text('Fase 2')
    q('[data-pr-fases]').click()
    expect(q('.pr-periodo[aria-current]')).to_contain_text('Fase 2 (6 meses) · Actual')
    q('[data-auto]').click()
    expect(q('.pr-plazo')).to_contain_text('Fase 1 (3 meses)')
    if ancho>940:
        assert q('#pr-diarias').bounding_box()['x']>q('#pr-progreso').bounding_box()['x']
    assert p.evaluate("['#pr-progreso','#pr-diarias','#ag-plan','.pr-directos'].every(s=>{const b=document.querySelector(s);return b.scrollWidth<=b.clientWidth+1})")
    q('.pr-todas').click()
    expect(q('#pr-mis-metas article')).to_have_count(4)
    assert q('.pr-hoja').evaluate("e=>e.scrollWidth<=e.clientWidth+1")
    assert q('#pr-mis-metas .pr-barra').first.bounding_box()['height']>=6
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
    q('[data-tdn=inicio]').click()
    expect(q('#view-inicio .ini-horizonte')).to_be_visible()
    q('#view-inicio [data-pr-revision]').click()
    expect(q('.pr-dias button')).to_have_count(7)
    p.keyboard.press('Escape')
    q('#view-inicio [data-pr-ampliar]').click()
    expect(q('.pr-widget')).to_have_count(4)
    q('[data-pr-resumir]').click()
    expect(q('.pr-widget')).to_have_count(1)
    q('#pr-progreso [data-pr-ampliar]').click()
    p.evaluate('''() => {
      const ext=Array.from({length:60},(_,i)=>({id:'extra'+i,t:i===0?'UnaMeta'.repeat(14):'Ejemplo '+i,
        modo:'numero',meta:10,unidad:'veces',archivada:i===58,hecho:i===57,
        inicio:i===59?hbDiaMas(today(),1):today(),fecha:hbDiaMas(today(),50)}));
      state.enfoque.metas=mtNorm([...state.enfoque.metas,...ext]);
      prPintarMetas();
    }''')
    expect(q('.pr-widget')).to_have_count(64)
    expect(q('.pr-widget[data-clave="smart:extra59"] em')).to_contain_text('Empieza el')
    expect(q('.pr-widget[data-clave="smart:extra58"] em')).to_contain_text('Archivada')
    expect(q('.pr-widget[data-clave="smart:extra57"] em')).to_contain_text('Cumplida')
    assert q('.pr-widget').evaluate_all('xs=>new Set(xs.map(x=>x.dataset.clave)).size===64 && xs.every(x=>x.scrollWidth<=x.clientWidth+1)')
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
