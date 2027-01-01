"""Inicio, plazo y cierre de estudio en una cuenta ficticia sin red."""
from datetime import datetime
from pathlib import Path
from shutil import which
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


ROOT = Path(__file__).resolve().parents[1]
HOY = '2026-09-10'
# Solo en la copia servida para esta prueba se exponen las consultas privadas de Enfoque.
MARCA = 'function qhIdeas('
HTML = (ROOT / 'index.html').read_text().replace(MARCA, """
    window.pruebaReglas = {
        activa: () => ES.sesion?.que,
        jugar: () => startFocus('Jugar FIFA',30),
        cerrar: () => closeSheet(),
        pendientes: () => rePendientes().map(b=>b.id),
        ocio: () => qhIdeas(false).some(i=>i.tipo==='ocio'),
        registro: id => reRegistro(id),
        iniciar: id => reIniciar(id,'Lock In'),
        revisar: () => reRevisar()
    };
""" + MARCA, 1)


def probar(browser, ancho, sincronizar=False):
    p = browser.new_page(viewport={'width': ancho, 'height': 850}, timezone_id='America/Caracas',
                         is_mobile=ancho == 390, has_touch=ancho == 390, service_workers='block',
                         color_scheme='dark' if ancho == 390 else 'light')
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.set_default_timeout(7000)

    def responder(r):
        url = urlsplit(r.request.url)
        if url.netloc == 'app.test' and url.path in ('/', '/plan-avisos.mjs'):
            return r.fulfill(body=HTML if url.path == '/' else (ROOT / 'plan-avisos.mjs').read_bytes(),
                             content_type='text/html' if url.path == '/' else 'text/javascript')
        return r.fulfill(json=[] if '/rest/v1/' in url.path else {})

    def reloj(hora):
        fecha = f'{HOY}T{hora}-04:00'
        p.clock.set_fixed_time(fecha)
        return int(datetime.fromisoformat(fecha).timestamp() * 1000)

    p.route('**/*', responder)
    p.add_init_script("localStorage.setItem('habit-solo-local','1')")
    reloj('07:00:00')
    p.goto('https://app.test/?v=estudio')
    ruta, bloque = p.evaluate("""() => {
        const {id} = est.crear({materiaNombre:'Álgebra de prueba',nombre:'Problemas',fecha:'2026-09-13',
            metaTipo:'ambas',metaEj:15,meta:{min:120},temas:[{t:'Práctica'}],
            config:{horaPref:'08:15',minDia:40,bloqueMin:40,vispera:'normal',repasos:false,ejDia:5}});
        const r = est.ruta(id);
        for (const [i,b] of r.plan.entries()) {
            b.ej = 5;
            b.preparada = {titulo:'Ecuaciones',mod:Date.now(),curso:'algebra-demo',min:40,cantidad:5,
                claves:Array.from({length:5}, (_,j) => '7.1-'+(5*i+j+1))};
        }
        state.enfoque.reglasEstudio = {activa:true,desde:today(),mod:Date.now(),registros:{}};
        save(); renderAll();
        return [id,r.plan[0].id];
    }""")
    hoja = p.locator('#sheet-body')

    def comprobar(inicio=0, fin=0, tardio=0):
        datos = p.evaluate("""([ruta,id]) => {
            const r = est.ruta(ruta), a = est.real(ruta), x = pruebaReglas.registro(id) || {};
            return {pendientes:pruebaReglas.pendientes(),ocio:pruebaReglas.ocio(),
                    tiempos:[x.inicio || 0,x.fin || 0,x.tardio || 0],
                    credito:[a.min,a.ej,Object.keys(r.hechos)]};
        }""", [ruta, bloque])
        assert datos == {'pendientes': [] if fin else [bloque], 'ocio': bool(fin),
                         'tiempos': [inicio, fin, tardio],
                         'credito': [40, 5, [bloque]] if fin else [0, 0, []]}, (ancho, datos)

    def abrir():
        p.evaluate('id => est.ui.bloqueSheet(id)', bloque)
        expect(hoja).to_be_visible()
        assert hoja.evaluate('e => e.scrollWidth <= e.clientWidth+1'), ancho

    # Aun con tiempo y cantidad suficientes, el acceso directo no sustituye al inicio.
    marcar = 'id => !!est.marcar(id,true,{min:40,ej:5,cantidad:5})'
    assert not p.evaluate(marcar, bloque), 'Se cerró la sesión sin registrar su inicio'
    comprobar()
    aviso = p.locator('#est-aviso')
    expect(aviso).to_be_visible()
    expect(aviso).to_contain_text('1 pendiente')
    paso = aviso.locator('strong')
    expect(paso).to_be_empty()
    if not sincronizar:
        p.evaluate("""() => {
            state.habits.push({id:'inicio',nombre:'Rutina de prueba',rutina:true,creado:today()},
              ...['a','b'].map(id=>({id,nombre:'Paso '+id,modo:'check',padre:'inicio',meta:1,
                dias:[0,1,2,3,4,5,6],creado:today(),horas:[],beneficios:[],contras:[]})));
            state.enfoque.recordatorioEstudio={rutina:'inicio',mod:Date.now(),
              antes:'Tras mi rutina voy a la biblioteca.',despues:'Ahora voy a la biblioteca.'};
            save(); renderAll();
        }""")
        expect(paso).to_have_text('Tras mi rutina voy a la biblioteca.')
        p.evaluate("setMark(state.habits.find(h=>h.id==='a'),'full')")
        expect(paso).to_have_text('Tras mi rutina voy a la biblioteca.')
        p.evaluate("setMark(state.habits.find(h=>h.id==='b'),'full')")
        expect(paso).to_have_text('Ahora voy a la biblioteca.')
        assert 'Ahora voy a la biblioteca.' in p.evaluate("hbRutinaCele(state.habits.find(h=>h.id==='b'))")
        p.reload()
        expect(paso).to_have_text('Ahora voy a la biblioteca.')
        p.evaluate("setMark(state.habits.find(h=>h.id==='a'),'')")
        expect(paso).to_have_text('Tras mi rutina voy a la biblioteca.')
        p.evaluate("setMark(state.habits.find(h=>h.id==='a'),'full')")
        comprobar()
        p.evaluate("""() => {
            const mod=Date.now();
            state.enfoque.recordatorioEstudio.preferido='a';
            state.enfoque.lugaresActividad={sitios:{
                a:{t:'Biblioteca',mod},b:{t:'Aula de lectura',condicion:'Solo con reserva',
                confirmar:'Ya reservé',antes:'Estudiaré en el aula.',despues:'Ahora voy al aula.',mod}
            },usos:{}};
            save();renderAll();
        }""")
        aviso.locator('button').click()
        lugar = hoja.locator('[data-lg]')
        expect(lugar.locator('summary')).to_contain_text('Biblioteca')
        lugar.locator('summary').click()
        lugar.locator('[data-lg-op=b]').click()
        expect(lugar).to_contain_text('Solo con reserva')
        expect(paso).to_have_text('Ahora voy a la biblioteca.')
        lugar.locator('[data-lg-volver]').click()
        lugar.locator('[data-lg-op=b]').click()
        lugar.locator('[data-lg-confirmado]').click()
        expect(lugar.locator('summary')).to_contain_text('Aula de lectura')
        expect(paso).to_have_text('Ahora voy al aula.')
        expect(hoja.locator('[data-lg-aviso]')).to_contain_text('Ahora voy al aula.')
        comprobar()
        p.reload()
        expect(paso).to_have_text('Ahora voy al aula.')
        p.evaluate('id=>est.ui.bloqueSheet(est.ruta(id).plan[1].id)',ruta)
        expect(lugar.locator('summary')).to_contain_text('Biblioteca')
        p.evaluate('pruebaReglas.cerrar()')
        abrir()
        lugar.locator('summary').click()
        lugar.locator('[data-lg-op=""]').click()
        expect(paso).to_have_text('Ahora voy a la biblioteca.')
        p.evaluate('pruebaReglas.cerrar()')
        comprobar()
    expect(aviso).to_contain_text('podemos salir bien y seguir con el grupo')
    expect(aviso).to_contain_text('riesgo de reprobar')
    assert aviso.evaluate('e=>e.scrollWidth<=e.clientWidth+1 && e.scrollHeight<=e.clientHeight+1')
    p.evaluate('pruebaReglas.jugar()')
    expect(hoja).to_contain_text('Primero el estudio')
    assert not p.evaluate('!!pruebaReglas.activa()')
    p.evaluate('pruebaReglas.cerrar()')
    if sincronizar:
        # Simula el formato de seguimiento de Lock In sin instalar el lanzador
        # ni usar una cuenta. La versión anterior desconoce reglasEstudio.
        inicio=reloj('08:16:00')
        p.evaluate("""id => {
           const movil=structuredClone(state), en=Date.now();
           movil.cambiado=en;
           delete movil.enfoque.reglasEstudio;
           const R=(movil.enfoque.seguimiento ||= {seleccion:{},registros:{},huellas:{}}).registros;
           R[crypto.randomUUID()]={estado:'curso', en,mod:en,dia:today(),tipo:'estudio',clave:'estudio:'+id,t:'Prueba',h:'08:15',min:40,nota:'Estoy en ello',motivo:'',pregunta:'¿Estás haciendo Prueba?',paso:''};
           state=mergeStates(state,movil); save(); renderAll();
        }""",bloque)
        comprobar(inicio)
        p.reload()
        comprobar(inicio)
        fin=reloj('08:56:00')
        p.evaluate("""([r,id])=>{
           const movil=structuredClone(state), en=Date.now();
           movil.cambiado=en;
           delete movil.enfoque.reglasEstudio;
           const ruta=movil.enfoque.estudio.rutas.find(x=>x.id===r);
           ruta.cambiado=en;
           ruta.hechos[id]={en,anotadoEn:en,desfase:240,min:40,ej:5,cantidad:5,nota:'',previas:[]};
           state=mergeStates(state,movil); save(); renderAll()
        }""",[ruta,bloque])
        comprobar(inicio,fin)
        p.reload()
        comprobar(inicio,fin)
        p.evaluate("""r=>{
           const ruta=est.ruta(r);
           ruta.plan.push({...ruta.plan[0],id:'anterior',d:'2026-09-01',min:50,preparada:null});
           ruta.replan=0; save(); renderAll();
        }""",ruta)
        assert p.evaluate("pruebaReglas.pendientes()")==['anterior']
        assert not p.evaluate("pruebaReglas.registro('anterior')?.tardio")
        p.locator('#est-aviso button').click()
        hoja.locator('[data-re-iniciar]').click()
        assert p.evaluate("pruebaReglas.registro('anterior')?.inicio") == fin
        assert p.evaluate(marcar.replace('min:40','min:50'), 'anterior')
        expect(aviso).to_contain_text('Ocio disponible')
        assert not errores, errores
        p.close()
        print(ancho, 'Inicio y fin sincronizados, acumulado sin penalización retroactiva', flush=True)
        return

    inicio = reloj('08:16:00')
    abrir()
    expect(hoja.get_by_role('button', name='Modo examen', exact=True)).to_have_count(1)
    hoja.locator('[data-re-iniciar]').click()
    expect(paso).to_have_text('Tras mi rutina voy a la biblioteca.')
    assert p.evaluate("""id => Object.values(state.enfoque.seguimiento?.registros || {})
        .filter(x=>x.estado==='curso' && x.clave==='estudio:'+id).length""", bloque)==1
    comprobar(inicio)
    p.reload()
    comprobar(inicio)
    reloj('08:25:00')
    p.evaluate('id => { pruebaReglas.iniciar(id); }', bloque)
    comprobar(inicio)

    # Inicio del plan a las 08:15 y fin previsto a las 08:55. El inicio real no mueve el corte.
    reloj('09:54:59')
    p.evaluate('pruebaReglas.revisar()')
    comprobar(inicio)
    corte = reloj('09:55:00')
    p.evaluate('pruebaReglas.revisar()')
    comprobar(inicio, tardio=corte)
    p.reload()
    comprobar(inicio, tardio=corte)

    expect(aviso).to_contain_text('1 tardío')
    fin = reloj('10:03:07')
    abrir()
    hoja.locator('[data-sp-registrar]').click()
    hoja.locator('#sp-min').fill('40')
    hoja.locator('#sp-ej').fill('5')
    hoja.locator('#sp-anotar').click()
    comprobar(inicio, fin, corte)
    xp = p.evaluate('xpSumaDia(state.enfoque.xpLog?.[today()],"estudio")')
    reloj('10:05:00')
    assert not p.evaluate(marcar, bloque), 'Se volvió a acreditar un bloque terminado'
    p.evaluate('pruebaReglas.revisar()')
    p.reload()
    comprobar(inicio, fin, corte)
    assert p.evaluate('xpSumaDia(state.enfoque.xpLog?.[today()],"estudio")') == xp
    expect(aviso).to_contain_text('Ocio disponible')
    expect(paso).to_be_empty()
    p.evaluate('pruebaReglas.jugar()')
    assert p.evaluate("pruebaReglas.activa()==='Jugar FIFA'")
    assert not errores, errores
    p.close()
    print(ancho, 'Inicio, ocio, corte de una hora, cierre tardío y recarga', flush=True)


if __name__ == '__main__':
    with sync_playwright() as pw, pw.chromium.launch(executable_path=which('chromium')) as browser:
        for ancho in [390, 1280]:
            probar(browser, ancho)
            probar(browser, ancho, sincronizar=True)
