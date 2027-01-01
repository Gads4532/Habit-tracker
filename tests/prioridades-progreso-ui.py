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
      const datos=[['Aprender idiomas',8,'Hablar con mi familia','estudio'],['Leer relatos',6,'','otro'],
        ['Terminar mi curso',4,'','laboral'],['Escribir cuentos',0,'','social']];
      state.enfoque.metas=mtNorm(datos.map(([t,n,porque,cat],i)=>({id:'m'+i,t,cat,modo:'numero',meta:10,
        metrica:'Cantidad',unidad:'sesiones',porque,fecha:hbDiaMas(today(),i+2),avances:[{id:'p'+i,d:today(),n}]})));
      localStorage.setItem('accesos-prioritarios',JSON.stringify(['journal','agenda','hoy','tareas','libro']));
      save();
    }""")
    p.reload()
    # Incluso con metas activas, la agenda queda por encima de ambos paneles.
    expect(q('#pr-agenda [data-pr-hoy]')).to_be_in_viewport(ratio=1)
    expect(q('[data-pr-agrupadas]')).to_be_visible()
    expect(q('.pr-global strong')).to_be_visible()
    agenda=q('#pr-agenda').bounding_box()
    for selector in ('#pr-progreso','#ag-plan','#pr-diarias'):
        assert q(selector).bounding_box()['y']>=agenda['y']+agenda['height']-1, selector
    q('[data-pr-individuales]').click()
    expect(q('.pr-objetivo')).to_contain_text('Aprender idiomas')
    expect(q('.pr-objetivo .pr-dato')).to_contain_text('80%')
    expect(q('.pr-objetivo .pr-dato')).to_contain_text('8 de 10 sesiones')
    expect(q('.pr-razon')).to_contain_text('Hablar con mi familia')
    expect(q('.pr-widget')).to_have_count(4)
    expect(q('.pr-widget .pr-area')).to_have_count(4)
    for i,area in enumerate(['Estudio','Sin área','Trabajo','Social']):
        etiqueta=q(f'.pr-widget[data-clave="smart:m{i}"] .pr-area')
        expect(etiqueta).to_be_visible()
        expect(etiqueta).to_contain_text(area)
    expect(q('.pr-objetivo .pr-dato b')).to_be_visible()
    expect(q('#pr-agenda [data-pr-hoy]')).to_be_visible()
    expect(q('.pr-resumen [data-pr-revision]')).to_be_visible()
    expect(q('#pr-progreso [data-pr-ampliar], #pr-progreso [data-pr-resumir]')).to_have_count(0)
    expect(q('#pr-progreso .pr-tit')).to_be_visible()
    expect(q('.pr-todas')).to_contain_text('Buscar')
    expect(q('.pr-otras [data-pr-ficha]')).to_have_count(3)
    expect(q('.pr-dato b')).to_have_text(['80%','60%','40%','0%'])
    expect(q('.pr-pan')).to_be_visible()
    assert q('.pr-pan').bounding_box()['width']>(ancho*.7 if ancho<600 else 300)
    assert q('.pr-dato b').evaluate_all("bs=>bs.every(b=>parseFloat(getComputedStyle(b).fontSize)>=44)")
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
    expect(q('.pr-widget')).to_have_count(4)
    if ancho<600:
        q('#pr-salto-dia').click()
        expect(q('#pr-diarias')).to_be_in_viewport()
        q('#pr-volver-metas').click()
        expect(q('.pr-todas')).to_be_in_viewport()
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
    q('[data-pr-individuales]').click()
    expect(q('.pr-plazo')).to_contain_text('Fase 2 (6 meses)')
    expect(q('.pr-widget')).to_have_count(4)
    expect(q('.pr-tramos [aria-current]')).to_have_text('Fase 2')
    expect(q('.pr-widget .pr-categoria').first).to_contain_text('Fase 2')
    q('[data-pr-fases]').click()
    expect(q('.pr-periodo[aria-current]')).to_contain_text('Fase 2 (6 meses) · Actual')
    q('[data-auto]').click()
    expect(q('.pr-plazo')).to_contain_text('Fase 1 (3 meses)')
    if ancho>940:
        assert q('#pr-diarias').bounding_box()['x']>q('#pr-progreso').bounding_box()['x']
    assert p.evaluate("['#pr-agenda','#pr-progreso','#pr-diarias','#ag-plan','.pr-directos'].every(s=>{const b=document.querySelector(s);return b.scrollWidth<=b.clientWidth+1})")
    q('.pr-todas').click()
    expect(q('#pr-mis-metas article')).to_have_count(4)
    assert q('.pr-hoja').evaluate("e=>e.scrollWidth<=e.clientWidth+1")
    assert q('#pr-mis-metas .pr-barra').first.bounding_box()['height']>=6
    q('.pr-hoja input').fill('sin area')
    expect(q('#pr-mis-metas article:visible')).to_have_count(1)
    expect(q('#pr-mis-metas article:visible')).to_contain_text('Leer relatos')
    q('.pr-hoja input').fill('relatos')
    expect(q('#pr-mis-metas article:visible')).to_have_count(1)
    q('[data-pr-pin="1"]').click()
    expect(q('.pr-objetivo')).to_contain_text('Leer relatos')
    q('.pr-razon').click()
    q('#pr-porque').fill('Aprender vocabulario <img src=x>')
    q('.pr-hoja button[type=submit]').click()
    p.reload()
    q('[data-pr-individuales]').click()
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
    expect(q('#view-prioridades')).to_be_visible()
    expect(q('.pr-widget')).to_have_count(4)
    expect(q('.pr-resumen')).to_be_visible()
    expect(q('.pr-todas')).to_be_in_viewport()
    expect(q('#pr-progreso [data-pr-ampliar], #pr-progreso [data-pr-resumir]')).to_have_count(0)
    p.evaluate('''() => {
      const ext=Array.from({length:60},(_,i)=>({id:'extra'+i,t:i===0?'UnaMeta'.repeat(14):'Ejemplo '+i,
        modo:'numero',meta:10,unidad:'veces',archivada:i===58,hecho:i===57,
        inicio:i===59?hbDiaMas(today(),1):today(),fecha:hbDiaMas(today(),50)}));
      state.enfoque.metas=mtNorm([...state.enfoque.metas,...ext]);
      prPintarMetas();
    }''')
    expect(q('.pr-widget')).to_have_count(64)
    expect(q('.pr-widget .pr-area')).to_have_count(64)
    assert q('.pr-widget .pr-area').evaluate_all('xs=>xs.every(x=>x.innerText.trim().length>0)')
    assert q('.pr-dato b').evaluate_all("bs=>bs.length===64 && bs.every(b=>parseFloat(getComputedStyle(b).fontSize)>=44)")
    expect(q('.pr-widget[data-clave="smart:extra59"] em')).to_contain_text('Empieza el')
    expect(q('.pr-widget[data-clave="smart:extra58"] em')).to_contain_text('Archivada')
    expect(q('.pr-widget[data-clave="smart:extra57"] em')).to_contain_text('Cumplida')
    assert q('.pr-widget').evaluate_all('xs=>new Set(xs.map(x=>x.dataset.clave)).size===64 && xs.every(x=>x.scrollWidth<=x.clientWidth+1)')
    if ancho==320:
        comprobar_areas(p)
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


def comprobar_areas(p):
    # Una SMART y su seguimiento comparten tarjeta. Las áreas se leen de la
    # cuenta y sus nombres se tratan como texto, también en la búsqueda.
    assert p.evaluate("""() => {
      const area=(id,nombre,orden,metas=[])=>({id,nombre,orden,metas,proposito:'',accion:'',habitos:[]});
      const medida={t:'Medición',a:0,b:12,u:'km',area:'cuerpo',inicio:today(),fin:hbDiaMas(today(),60),vinc:[],auto:[]};
      state.enfoque.metas=mtNorm([
        {id:'plan',t:'Caminar',cat:'salud',proposito:{area:5,horizonte:'corto'}},
        {id:'vinculo',t:'Mi reto',cat:'otro'}
      ]);
      if(!PT.write({
        'personal:area:uno':area('uno','Salud <img src=x>',1),
        'personal:propositos':{5:'uno'},
        'personal:area:dos':area('dos','Familia',2,['dato']),
        'personal:area:tres':area('tres','Recreación',3,['dato']),
        'metas:g:dato':{...medida,id:'dato',origen:'vinculo'},
        'metas:g:libre':{...medida,id:'libre'}
      }))return false;
      const antes=JSON.stringify(state.enfoque.metas);
      prPintarMetas();
      return antes===JSON.stringify(state.enfoque.metas);
    }""")
    q=p.locator
    expect(q('.pr-widget')).to_have_count(3)
    expect(q('[data-clave="smart:plan"] .pr-area')).to_have_text('Salud <img src=x>')
    expect(q('[data-clave="smart:vinculo"] .pr-area')).to_have_text(['Familia','Recreación'])
    expect(q('[data-clave="patron:libre"] .pr-area')).to_have_text('Cuerpo')
    expect(q('.pr-area img')).to_have_count(0)
    q('.pr-todas').click()
    expect(q('#pr-mis-metas img')).to_have_count(0)
    q('.pr-hoja input').fill('recreacion')
    expect(q('#pr-mis-metas article:visible')).to_have_count(1)
    expect(q('#pr-mis-metas article:visible')).to_contain_text('Mi reto')
    q('.pr-hoja [data-pr-cerrar]').click()
    expect(q('.pr-hoja')).to_be_hidden()
    p.evaluate('''() => {
      const h={id:'lectura',nombre:'Un capítulo',creado:today(),modo:'check',
        meta:1,dias:[0,1,2,3,4,5,6],horas:[],cat:'estudio',tipoMeta:{tipo:'si'}};
      state.habits.push(h);
      state.log[h.id]={};
      state.enfoque.consCategorias=[{id:'club',nombre:'Club de lectura'}];
      state.enfoque.categoriasAgenda={'habito:lectura':{cat:'club'}};
      state.enfoque.consistencias=[{id:'c',t:'Una reseña',creado:today(),tipo:'si'}];
      state.enfoque.metas=mtNorm([{id:'leer',t:'Leer diez libros',
        vinc:[{tipo:'habito',ref:h.id},{tipo:'consistencia',ref:'c'}]}]);
      prPintarMetas();
    }''')
    for clave in ['smart:leer','cons:c','regla:lectura']:
        expect(q(f'[data-clave="{clave}"] .pr-area')).to_have_text('Club de lectura')


if __name__=='__main__':
    with sync_playwright() as pw,pw.chromium.launch(executable_path=which('chromium')) as b:
        for ancho in [320,390,1280]:
            probar(b,ancho)
