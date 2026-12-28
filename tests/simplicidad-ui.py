"""Revisión transversal de Organización Personal con datos sintéticos y red aislada."""
from pathlib import Path
from shutil import which
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
APP = 'https://app.test/?v=agenda'
HTML = (ROOT / 'index.html').read_bytes()

def local(r):
    if r.request.resource_type == 'document':
        r.fulfill(body=HTML, content_type='text/html')
    elif r.request.url.startswith('https://app.test/') and r.request.url.endswith('.mjs'):
        archivo = ROOT / r.request.url.rsplit('/',1)[1]
        if archivo.is_file():
            r.fulfill(path=archivo, content_type='text/javascript')
        else:
            r.fulfill(status=404)
    else:
        r.fulfill(json={})

def preparar(browser):
    p = browser.new_page(viewport={'width':390,'height':844}, service_workers='block',
                         timezone_id='America/Caracas', locale='es-VE', has_touch=True)
    errores=[]
    p.on('pageerror',lambda e: errores.append(e.stack))
    p.route('**/*',local)
    p.add_init_script("localStorage.setItem('habit-solo-local','1')")
    p.clock.set_fixed_time('2026-12-28T13:28:00-04:00')
    p.goto(APP)
    p.evaluate("""() => {
        const e=state.enfoque;
        e.consistencias=consNorm([{id:'agua',t:'Un vaso de agua',tipo:'min',n:1,unidad:'vasos',creado:'2026-11-02'}]);
        Object.assign(e.agendaHoy,{organizado:Date.now(),ocultos:['sueno:bajar'],items:[
            {id:'i',t:'Revisar el informe de laboratorio antes de enviarlo al equipo de investigación',h:'13:30',min:30,tipo:'libre'},
            {id:'j',t:'Lectura',h:'14:30',min:10,tipo:'libre'},
            {id:'k',t:'Reunión',h:'',min:40,tipo:'libre'}
        ]});
        save();renderAll();
    }""")
    return p,errores

def acciones(p):
    q=p.locator
    expect(q('#view-agenda [data-exp=i]')).to_be_in_viewport(ratio=1)
    expect(q('#ag-cs-hoy')).to_be_hidden()
    q('#ag-add').click()
    expect(q('#al-fin')).to_be_hidden()
    q('#al-n').fill('Yoga')
    q('#al-n').press('Enter')
    expect(q('#sheet')).to_be_hidden()
    assert p.evaluate("state.enfoque.agendaHoy.items.filter(x=>x.t==='Yoga' && !x.h).length") == 1
    q('[data-agc-vista=cal]').click()
    expect(q('#view-agenda .agc-sc')).to_be_in_viewport()
    expect(q('#view-agenda .agc-dia')).not_to_have_attribute('open','')
    # Un toque en un hueco toma la hora de la cuadrícula. Cerrar no crea la actividad.
    zona=q('#view-agenda .agc-tl')
    y=zona.evaluate("e=>(15*60-Number(e.closest('.agc').dataset.agcIni)+4)*e.offsetHeight/(1440-Number(e.closest('.agc').dataset.agcIni))")
    zona.click(position={'x':110,'y':y})
    expect(q('#al-h')).to_have_value('15:00')
    expect(q('#al-fin')).to_be_visible()
    q('#aa-close').click()
    q('#view-agenda [data-agc-vista=lista]').click()
    p.evaluate("document.querySelector('.tabs .tab[data-view=tareas]').click()")
    expect(q('#ag-plan')).to_be_hidden()
    lupa=q('#buscar-opciones')
    lupa.click()
    filas=q('#buscar-opciones-lista button')
    assert filas.count()<=7
    q('#buscar-opciones-lista .bo-todo').click()
    assert filas.count()>7
    q('#buscar-opciones-campo').fill('informe laboratorio')
    filas.first.click()
    expect(q('#sv-editor [name=titulo]')).to_have_value('Revisar el informe de laboratorio antes de enviarlo al equipo de investigación')
    q('#sv-editor [data-sv-cerrar]').click()
    lupa.click()
    q('#buscar-opciones-campo').fill('simplificar')
    filas.first.click()
    modo=q('#s-vista')
    expect(modo).to_be_focused()
    expect(modo).to_have_value('sencilla')
    modo.select_option('completa')
    q('#sheet-body .hecho-btn').click()
    p.reload()
    expect(q('html')).not_to_have_attribute('data-sencilla','')
    expect(q('#ag-detalles')).to_have_attribute('aria-expanded','true')
    p.evaluate("document.querySelector('.tabs .tab[data-view=tareas]').click()")
    expect(q('#ag-plan')).to_be_visible()
    lupa.click()
    assert filas.count()>7
    q('#buscar-opciones-campo').fill('nivel de detalle')
    filas.first.click()
    modo.select_option('sencilla')
    q('#sheet-body .hecho-btn').click()
    expect(q('#ag-plan')).to_be_hidden()
    assert p.evaluate("state.enfoque.agendaHoy.items.filter(x=>x.t==='Yoga').length")==1
    print('Alta en un paso, hora libre, búsqueda, edición y nivel de detalle tras recargar',flush=True)

def editar_desde_lupa(p):
    q=p.locator
    p.evaluate("""()=>{
        state.habits.push({id:'h',nombre:'Leer cuentos',dias:[0,1,2],creado:'2026-12-01',modo:'check',horas:[]});
        state.tareas.items.push({id:'t',titulo:'Organizar notas',lista:'inbox',min:20,detalle:'Guardado',hecha:false});
        save();renderAll();
    }""")
    def abrir(texto,accion):
        q('#buscar-opciones').click()
        q('#buscar-opciones-campo').fill(texto)
        q('#buscar-opciones-lista').get_by_text(accion,exact=True).click()
    abrir('organizar notas','Editar tarea')
    expect(q('#t-detail')).to_be_hidden()
    q('#t-title').fill('Ordenar notas')
    q('#t-title').press('Enter')
    expect(q('#msg-dialog')).to_be_hidden()
    abrir('ordenar notas','Editar tarea')
    q('#t-opciones > summary').click()
    expect(q('#t-detail')).to_have_value('Guardado')
    q('#t-rep').select_option('dias')
    q('#t-days label').first.click()
    q('#t-go').click()
    assert p.evaluate("state.tareas.items.find(x=>x.id==='t').repite==='dias'")
    abrir('cuentos','Editar hábito')
    expect(q('#hb-edit-nombre')).to_have_value('Leer cuentos')
    q('#cancel').click()
    expect(q('#form-dialog')).to_be_hidden()
    print('Editar una tarea o un hábito desde la lupa sin perder datos secundarios',flush=True)

def contraste(p):
    def luz(s):
        rgb=[int(s[i:i+2],16)/255 for i in (1,3,5)]
        r,g,b=[v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4 for v in rgb]
        return .2126*r+.7152*g+.0722*b
    for estilo in ['light','dark','luz']:
        colores=p.evaluate("""t=>{
            const h=document.documentElement;
            h.dataset.estilo=t;h.dataset.theme=t==='light'?'light':'dark';
            const s=getComputedStyle(h);
            return ['bg','text','muted','green','red','warn'].map(k=>s.getPropertyValue('--'+k).trim());
        }""",estilo)
        fondo=luz(colores[0])
        relaciones=[(max(fondo,luz(c))+.05)/(min(fondo,luz(c))+.05) for c in colores[1:]]
        print('Contraste mínimo de la paleta',estilo,round(min(relaciones),2),flush=True)
        assert min(relaciones)>=4.5, (estilo,colores,relaciones)

def recorrer(p):
    # La ventana de finanzas usa otro origen. Solo se prueban las vistas de esta app.
    vistas=p.locator('.tabs .tab[data-view]').evaluate_all("bs=>bs.map(b=>b.dataset.view).filter(v=>v!=='finanzas')")
    casos=[]
    for ancho,alto,letra in [(320,740,100),(390,844,100),(1280,900,100),(390,844,200)]:
        p.set_viewport_size({'width':ancho,'height':alto})
        p.evaluate("n=>document.documentElement.style.fontSize=n+'%'",letra)
        for v in vistas:
            info=p.evaluate("""async v=>{
                document.querySelector('.tabs .tab[data-view="'+v+'"]').click();
                await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));
                const m=document.querySelector('main'), contenido=document.getElementById('contenido-app');
                // Rápido y Apartados pueden superar la columna de 520 px en escritorio.
                const margen=contenido.scrollWidth-contenido.clientWidth;
                const z=document.getElementById('view-'+v);
                const fuera=[];
                if (margen>1) for(const x of m.querySelectorAll('*')){
                    const a=x.getBoundingClientRect();
                    if(a.right<=innerWidth+1 || x.clientWidth===0)continue;
                    let oculta=false;
                    for(let y=x.parentElement;y&&y!==m;y=y.parentElement)if(getComputedStyle(y).overflowX!=='visible')oculta=true;
                    if(!oculta)fuera.push([x.id||x.className||x.nodeName,Math.round(a.right)]);
                    if(fuera.length>3)break;
                }
                return [view,!!z&&!z.hidden,margen,fuera,!!document.querySelector('dialog[open]')];
            }""",v)
            if info[0]!=v or not info[1] or info[2]>1 or info[4]:
                casos.append((ancho,letra,v,info))
                print(casos[-1],flush=True)
        print(ancho,letra,len(vistas),'apartados',flush=True)
    assert not casos,casos

if __name__=='__main__':
    with sync_playwright() as pw, pw.chromium.launch(executable_path=which('chromium')) as browser:
        p,errores=preparar(browser)
        acciones(p)
        editar_desde_lupa(p)
        contraste(p)
        recorrer(p)
        assert not errores,errores
        p.close()
