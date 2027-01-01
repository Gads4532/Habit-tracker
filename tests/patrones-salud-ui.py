"""Simula el puente Android. No lee datos reales de salud."""
from pathlib import Path
from shutil import which
from playwright.sync_api import sync_playwright,expect

HTML=(Path(__file__).resolve().parents[1]/'index.html').read_bytes()
APP='https://app.test/?v=patrones'


def probar(browser):
    p=browser.new_page(viewport={'width':320,'height':820},timezone_id='America/Caracas',
        is_mobile=True,has_touch=True,color_scheme='dark',service_workers='block')
    errores=[]
    p.on('pageerror',lambda e: errores.append(e.stack))
    p.route('**/*',lambda r:r.fulfill(body=HTML,content_type='text/html') if r.request.url==APP else r.fulfill(json={}))
    p.set_default_timeout(6000)
    p.add_init_script("localStorage.setItem('habit-solo-local','1')")
    p.clock.set_fixed_time('2026-09-10T09:30:00-04:00')
    p.goto(APP)
    root=p.locator('#pt-metas')
    salud=root.locator('[data-pm-salud]')
    valor=root.locator('[name=v]')
    fecha=root.locator('[name=d]')
    def boton(accion):
        return root.locator(f'[data-pm="{accion}"]')
    def abrir(unidad='m',base=1000):
        p.evaluate("""([u,a])=>{
          const m={id:'prueba',area:'cuerpo',t:'Meta',inicio:'2026-07-01',fin:'2026-12-01',
            a,b:100000,u,vinc:[],auto:[]};
          PT.ir('metas');
          PT.put('metas:g:prueba',m);
          PT.abrirMeta(m.id)
        }""",[unidad,base])
        boton('anotar').click()
    def leer(metrica='distancia',dia='2026-09-10'):
        n=p.evaluate('lecturas.length')
        salud.click()
        expect(salud).to_be_disabled()
        assert p.evaluate('lecturas.length')==n+1
        assert p.evaluate('lecturas.at(-1).slice(1)')==[metrica,dia]
        assert p.evaluate('window.opSalud.vigente()')
    def responder(estado='ok',cantidad=1.5,unidad='km'):
        p.evaluate("""([estado,cantidad,u])=>window.opSalud(opSalud.id,estado,cantidad,u)""",
            [estado,cantidad,unidad])
        assert p.evaluate("typeof window.opSalud==='undefined'")
        expect(salud).to_be_enabled()
    abrir()
    expect(salud).to_have_count(0)
    p.evaluate("""() => {
        window.lecturas=[];
        window.OrgAndroid={saludDisponible:()=>false,leerSalud(id,metrica,fecha){
          const op=window.opSalud;
          if (!op || op.id!==id || !/^[a-f0-9-]{36}$/.test(id) || op.metrica!==metrica || op.fecha!==fecha || op.vigente()!==true)
            throw Error('Solicitud sin autorización');
          lecturas.push([id,metrica,fecha]);
        }};
    }""")
    abrir()
    expect(salud).to_have_count(0)
    p.evaluate("OrgAndroid.saludDisponible=()=>true")
    abrir('páginas')
    expect(salud).to_have_count(0)
    abrir()
    expect(salud).to_be_visible()
    assert p.evaluate('lecturas.length')==0
    assert root.evaluate('e=>e.scrollWidth<=e.clientWidth+1')
    fecha.fill('2026-08-11')
    expect(salud).to_be_disabled()
    fecha.fill('2026-08-12')
    leer(dia='2026-08-12')
    p.evaluate("opSalud('otro-id','ok',120,'km')")
    expect(valor).to_have_value('1000')
    responder()
    expect(valor).to_have_value('2500')
    fecha.fill('2026-09-10')
    expect(valor).to_have_value('1000')
    for error in ('cancelado','permiso','sin_datos','ocupado','error','no_disponible','fecha'):
        leer()
        responder(error,None)
        expect(valor).to_have_value('1000')
    for num,u in ((-3,'km'),(None,'km'),(10,'min')):
        leer()
        responder(cantidad=num,unidad=u)
        expect(valor).to_have_value('1000')
    leer()
    p.evaluate('window.anterior=opSalud')
    fecha.fill('2026-09-09')
    assert p.evaluate("!window.opSalud && !anterior.vigente()")
    p.evaluate("anterior(anterior.id,'ok',123,'km')")
    expect(valor).to_have_value('1000')
    fecha.fill('2026-09-10')
    leer()
    boton('volver').click()
    assert p.evaluate("!window.opSalud")
    boton('anotar').click()
    leer()
    valor.fill('1001')
    assert p.evaluate("!window.opSalud")
    leer()
    responder()
    expect(valor).to_have_value('2500')
    assert p.evaluate("PT.keys('metas:p:').length")==0
    leer()
    responder()
    expect(valor).to_have_value('2500')
    valor.fill('2499')
    root.locator('button[type=submit]').click()
    expect(root).to_contain_text('2499')
    assert p.evaluate("PT.get('metas:p:prueba:2026-09-10')")=={'d':'2026-09-10','v':2499}
    boton('anotar').click()
    leer()
    responder()
    expect(valor).to_have_value('2500')
    p.evaluate("PT.put('metas:p:prueba:2026-09-10',null)")
    for u,base,metrica,lectura,origen,total in [('g',3,'peso',65.7,'kg',65700),
            ('horas',2,'ejercicio',90,'min',3.5),('pasos',100,'pasos',456,'pasos',556)]:
        abrir(u,base)
        leer(metrica)
        responder(cantidad=lectura,unidad=origen)
        expect(valor).to_have_value(str(total))
    leer('pasos')
    p.evaluate("uidLocal='otro-perfil'")
    assert p.evaluate('opSalud.vigente()===false')
    responder(cantidad=300,unidad='pasos')
    expect(valor).to_have_value('556')
    assert not errores,errores
    print('Health Connect · lectura explícita, perfil, cancelación, fecha, conversión y corrección manual',flush=True)
    p.close()

if __name__=='__main__':
    with sync_playwright() as pw,pw.chromium.launch(executable_path=which('chromium')) as b:
        probar(b)
