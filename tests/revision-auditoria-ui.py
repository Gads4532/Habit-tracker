"""Revisión de intentos y material por módulo con un curso ficticio y sin red."""
from pathlib import Path
from shutil import which

from playwright.sync_api import expect, sync_playwright


ROOT = Path(__file__).resolve().parents[1]


def probar(browser, ancho):
    p = browser.new_page(viewport={'width': ancho, 'height': 820}, has_touch=True, is_mobile=True,
                         timezone_id='America/Caracas', service_workers='block',
                         color_scheme='dark' if ancho == 390 else 'light')
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))

    def responder(r):
        if r.request.url == 'https://app.test/':
            return r.fulfill(body='<meta name="viewport" content="width=device-width">', content_type='text/html')
        if r.request.url == 'https://app.test/revision-estudio.mjs':
            return r.fulfill(body=(ROOT / 'revision-estudio.mjs').read_bytes(), content_type='text/javascript')
        return r.abort()

    p.route('**/*', responder)
    # En UTC ya es el día siguiente. El límite de correcciones corresponde al día local.
    p.clock.set_fixed_time('2026-09-10T23:15:00-04:00')
    p.goto('https://app.test/')
    p.evaluate("""async () => {
        const {abrirRevision} = await import('./revision-estudio.mjs');
        const libro = {inicio:1, fin:3, grupos:[
            {nombre:'Inicio', icono:1, ids:[], material:[2,0]},
            {nombre:'Ejercicios', icono:2, ids:['L2.1'], material:[1]},
            {nombre:'Práctica', icono:'+', extra:true, ids:['D1']}],
            secciones:[
                {id:'L2.1',name:'Estadística básica',start:2,end:2,ex:[1,2].map(n=>({n,
                    label:'2-'+n,p:2,x:.2,y:.4}))},
                {id:'D1', name:'Gráficos', start:3,end:3,extra:true,ex:[{n:1,p:3,x:.2,y:.3}]}],
            archivos:['Bienvenida','Promedios','Diagrama'].map((nombre,i)=>({
                nombre,tipo:'Teoría',tema:'Lecciones',start:i+1,end:i+1}))};
        const indice = btoa(String.fromCharCode(...new TextEncoder().encode(JSON.stringify(libro))));
        const c = document.createElement('canvas');
        c.width=320; c.height=520;
        const imagen=c.toDataURL().split(',')[1], marcas={}, todos={};
        const intentos=k=>(todos[k]||[]).filter(v=>v.d);
        let seq=0;
        const anotarIntento=(k,extra,{id,d})=>{
            const lista=todos[k]??=[];
            if(!id){id='intento-'+(++seq);lista.push({id,d,en:seq})}
            else lista.find(v=>v.id===id).d=d;
            marcas[k]={d:intentos(k).at(-1)?.d||'',mod:seq,extra};return id;
        };
        const marcar=(k,extra,d)=>anotarIntento(k,extra,{id:intentos(k).at(-1)?.id,
            d:d??(marcas[k]?.d?'':'2026-09-10')});
        marcar('L2.1-1',false,'2026-09-06');
        marcar('D1-1',true,'2026-09-08');
        window.registros={todos,marcas};
        window.abrir=(opciones={})=>abrirRevision({nombre:'Curso de prueba',vigente:()=>true,
            marcas:()=>marcas,marcar,intentos,anotarIntento,salir:()=>{},
            pedir:async k=>k==='indice'?indice:imagen,...opciones});
    }""")
    lector = p.locator('revision-privada')
    filas = lector.locator('[data-registro]')
    buscar = lector.locator('.busqueda')

    def boton(accion):
        return lector.locator(f'[data-a="{accion}"]')

    def cabe():
        for selector in ('dialog', 'main', 'footer'):
            assert lector.locator(selector).evaluate('el => el.scrollWidth <= el.clientWidth + 1'), selector

    def fechas():
        return p.evaluate("registros.todos['L2.1-1'].filter(v=>v.d).map(v=>v.d)")

    p.evaluate('abrir({auditoria:true,directo:true})')
    expect(filas).to_have_count(2)
    expect(filas.first).to_contain_text('Extra')
    expect(filas.last).to_contain_text('Estadística básica')
    expect(filas.last).to_contain_text('Hora de anotación no disponible')
    cabe()
    filas.first.locator('[data-a=quitar]').click()
    expect(filas).to_have_count(1)
    boton('deshacer').click()
    assert p.evaluate("registros.marcas['D1-1'].extra")
    buscar.fill('estadistica 2-1')
    expect(filas).to_have_count(1)
    boton('enunciado').click()
    expect(lector.locator('.hoja .marca')).to_be_visible()
    expect(lector.locator('header')).to_contain_text('Ejercicio 2-1')
    for n in (2, 3, 4):
        boton('repetir').click()
        expect(boton('intentos')).to_contain_text(f'{n} veces')
    assert fechas() == ['2026-09-06'] + ['2026-09-10']*3
    cabe()
    boton('deshacer').click()
    assert len(fechas()) == 3
    boton('intentos').click()
    expect(filas).to_have_count(3)
    expect(filas.first).to_contain_text('Intento 3/3')
    segundo = filas.nth(1)
    segundo.locator('[data-a=fecha]').click()
    fecha = segundo.locator('[type=date]')
    expect(fecha).to_have_attribute('max', '2026-09-10')
    fecha.fill('2026-09-11')
    boton('guardarFecha').click()
    assert fechas()[1] == '2026-09-10'
    fecha.fill('2026-09-05')
    cabe()
    boton('guardarFecha').click()
    assert fechas() == ['2026-09-06', '2026-09-05', '2026-09-10']
    expect(filas.last).to_contain_text('Intento 2/3')
    boton('deshacer').click()
    segundo.locator('[data-a=quitar]').click()
    assert fechas() == ['2026-09-06', '2026-09-10']
    boton('deshacer').click()
    assert fechas() == ['2026-09-06', '2026-09-10', '2026-09-10']
    lector.locator('header [data-a=atras]').click()
    expect(boton('intentos')).to_contain_text('3 veces')
    lector.locator('header [data-a=atras]').click()
    expect(buscar).to_have_value('estadistica 2-1')
    expect(filas).to_have_count(3)
    buscar.fill('2026-09-10')
    expect(filas).to_have_count(2)
    buscar.fill('')
    expect(lector.locator('.conteo')).to_contain_text('2 ejercicios · 4 intentos')
    lector.locator('header [data-a=atras]').click()
    expect(lector.locator('.hero')).to_contain_text('1 de 2')
    boton('auditoria').click()
    expect(filas).to_have_count(4)
    lector.locator('header [data-a=atras]').click()

    # Incluso los módulos sin ejercicios ofrecen sus propios archivos.
    grupo = lector.locator('[data-g="0"]')
    expect(grupo).not_to_contain_text('0/0')
    grupo.locator('[data-modulo]').click()
    archivos = lector.locator('[data-archivo]')
    expect(archivos).to_have_count(2)
    expect(archivos.first).to_contain_text('Diagrama')
    expect(archivos.last).to_contain_text('Bienvenida')
    archivos.first.click()
    expect(lector.locator('.hoja img')).to_be_visible()
    boton('archivos').click()
    expect(archivos).to_have_count(2)
    boton('archivos').click()
    expect(archivos).to_have_count(3)
    boton('inicio').click()
    boton('cerrar').click()
    expect(lector).to_have_count(0)
    p.evaluate("abrir({seleccion:['L2.1-1','L2.1-2']})")
    boton('auditoria').click()
    expect(filas).to_have_count(3)
    lector.locator('header [data-a=atras]').click()
    expect(lector.locator('[data-sesion]')).to_have_count(2)
    assert not errores, errores
    print(ancho, 'Historial, repeticiones, fecha local, reversión, módulos y sesión verificados', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw, pw.chromium.launch(executable_path=which('chromium')) as browser:
        for ancho in [320, 390]:
            probar(browser, ancho)
