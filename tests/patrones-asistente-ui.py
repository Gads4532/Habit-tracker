"""Asistente de Patrones. SDK y tráfico simulados. Sin cuentas ni claves reales."""
from pathlib import Path
from shutil import which
from urllib.parse import urlparse

from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
SDK = """
export default class {
  constructor() {
    this.beta={messages:{stream:opciones=>{
      solicitudes.push(structuredClone(opciones));
      const paso=cola.shift();
      return {on(){},finalMessage:async()=>paso
        ? {stop_reason:'tool_use',content:[{type:'tool_use',id:'local-'+solicitudes.length,...paso}]}
        : {stop_reason:'end_turn',content:[{type:'text',text:'Turno terminado.'}]}};
    }}};
  }
}
"""
META = dict(nombre='Leer ensayo', inicial=0, objetivo=100, area='intelecto', unidad='páginas', fin='2027-01-31')
DIALOGO = '#pt-ia-confirmar'


def responder(r):
    url = urlparse(r.request.url)
    if url.netloc == 'app.test' and url.path == '/':
        return r.fulfill(body=HTML, content_type='text/html')
    if '/vendor/anthropic' in url.path:
        return r.fulfill(body=SDK, content_type='text/javascript')
    return r.fulfill(json=[] if '/rest/v1/' in url.path else {})


def iniciar(p, accion, datos):
    p.evaluate("""([nombre,datos])=>{
        window.resultado=hbRel.ia('patrones_'+nombre,datos);
    }""", [accion, datos])
    expect(p.locator(DIALOGO)).to_be_visible(timeout=2000)
    expect(p.locator(DIALOGO)).to_contain_text('Anthropic')
    assert p.locator(DIALOGO).evaluate('n=>n.scrollWidth<=n.clientWidth+1')


def confirmar(p, accion, datos):
    iniciar(p, accion, datos)
    p.locator('#pt-ia-si').click()
    expect(p.locator(DIALOGO)).to_have_count(0)
    assert p.evaluate('resultado') == {'ok': True, 'guardado': True}


def comprobar_chat(p):
    # La llamada pasa por el formulario real de Asistente, su SDK simulado y el despachador.
    p.evaluate("""() => {
      state.habits=[{id:'leer',nombre:'Lectura privada',creado:'2026-12-30',
        dias:[0,1,2,3,4,5,6],beneficios:[],contras:[],horas:[],min:15}];
      state.log.leer={'2026-12-30':'full','2026-12-31':'full'};
      PT.write({
        'diario:dia:2026-12-31':{valor:4,pares:[{p:'Pregunta',r:'Apunte confidencial'}]},
        'guia:memoria':{id:'leer',nota:'Nota confidencial'},
        'metas:f:privada:0001':{d:'2026-12-31',secreto:'Imagen confidencial'}
      });
      cola.push({name:'patrones_resumen',input:{semana:'actual'}});
    }""")
    p.locator('#ia-in').evaluate("(el,t)=>{el.value=t;el.getRootNode().querySelector('#ia-send').click()}",
                                 'Revisa Patrones esta semana')
    expect(p.locator(DIALOGO)).to_contain_text('2 de 2 evaluados')
    assert p.evaluate('solicitudes.length') == 1
    assert p.evaluate("""solicitudes[0].tools.filter(t=>t.name.startsWith('patrones_')).length""") == 7
    p.locator('#pt-ia-si').click()
    expect(p.locator('#ia-in')).to_be_enabled()
    r = p.evaluate('JSON.parse(solicitudes.at(-1).messages.at(-1).content[0].content)')
    assert r == {'ok': True, 'resumen': {'desde': '2026-12-28', 'hasta': '2026-12-31',
                'cumplidos': 2, 'evaluados': 2, 'metas_activas': 0, 'metas_alcanzadas': 0}}, r
    p.evaluate("""m=>{cola.push({name:'patrones_meta_crear',input:m})}""", META)
    p.locator('#ia-in').evaluate("(el,t)=>{el.value=t;el.getRootNode().querySelector('#ia-send').click()}",
                                 'Prepara una meta de lectura')
    expect(p.locator(DIALOGO)).to_contain_text('Leer ensayo')
    assert not p.evaluate("PT.keys('metas:g:')")
    p.locator('#pt-ia-no').click()
    expect(p.locator('#ia-in')).to_be_enabled()
    assert p.evaluate("JSON.parse(solicitudes.at(-1).messages.at(-1).content[0].content).ok===false")
    assert not p.evaluate("PT.keys('metas:g:')")
    assert 'confidencial' not in p.evaluate("JSON.stringify(solicitudes.map(s=>s.messages))")


def comprobar_cambios(p):
    confirmar(p, 'meta_crear', META)
    p.evaluate("""() => {
        window.idMeta=PT.metasArea()[0].id;
        window.medida=()=>PT.get('metas:g:'+idMeta);
    }""")
    assert p.evaluate('medida().b') == 100
    confirmar(p, 'meta_actualizar', dict(meta=META['nombre'], campo='objetivo', valor='120'))
    confirmar(p, 'vincular', dict(meta=META['nombre'], habito='Lectura privada'))
    assert p.evaluate('medida().vinc') == ['leer']
    assert p.evaluate('medida().auto') == []
    confirmar(p, 'hito', dict(meta=META['nombre'], fecha='2027-01-15', valor=45, nombre='Primera parte'))
    confirmar(p, 'hito', dict(meta=META['nombre'], fecha='2027-01-16', valor=60, nombre='Primera parte'))
    assert p.evaluate("PT.keys('metas:h:').map(k=>PT.get(k).v)") == [60]
    progreso = dict(meta=META['nombre'], fecha='', cantidad=9, modo='total')
    confirmar(p, 'progreso', progreso)
    confirmar(p, 'progreso', dict(progreso, modo='sumar', cantidad=3))
    assert p.evaluate("PT.totalMedible(medida(),today())") == 12
    assert p.evaluate("PT.metasArea()[0].avance") == .1
    iniciar(p, 'progreso', dict(progreso, cantidad=120))
    p.keyboard.press('Escape')
    assert not p.evaluate('resultado')['ok']
    assert p.evaluate("PT.totalMedible(medida(),today())") == 12
    confirmar(p, 'preferencia', dict(campo='nota', valor='Priorizar pasos cortos'))
    assert p.evaluate("PT.get('guia:memoria')") == {'id': 'leer', 'nota': 'Priorizar pasos cortos'}
    confirmar(p, 'preferencia', dict(campo='nota', valor=''))
    assert p.evaluate("PT.get('guia:memoria')") == {'id': 'leer', 'nota': ''}
    p.reload()
    assert p.evaluate('PT.metasArea()[0].avance') == .1


def comprobar_seguridad(p):
    # Propuestas inválidas, ambiguas o con campos ajenos no revelan información.
    for accion, entrada in [('meta_crear', META), ('meta_crear', dict(META, objetivo=0)),
            ('meta_actualizar', dict(meta='Leer', campo='objetivo', valor='5')),
            ('resumen', dict(semana='actual', diario=True)), ('exportar_fotos', {}),
            ('hito', dict(meta=META['nombre'], fecha='2032-01-01', valor=48, nombre='Otro'))]:
        r = p.evaluate("([n,a])=>hbRel.ia('patrones_'+n,a)", [accion, entrada])
        assert not r['ok'] and 'resumen' not in r and 'confidencial' not in str(r)
        expect(p.locator(DIALOGO)).to_have_count(0)
    iniciar(p, 'preferencia', dict(campo='nota', valor='<img src=x onerror=alert()>'))
    expect(p.locator(DIALOGO + ' img')).to_have_count(0)
    assert not p.evaluate("PT.iaEjecutar('patrones_resumen',{semana:'anterior'})")['ok']
    p.evaluate("document.querySelector('#pt-ia-si').click()")
    assert not p.evaluate('resultado')['ok']
    iniciar(p, 'progreso', dict(meta=META['nombre'], modo='total', cantidad=28, fecha=''))
    p.evaluate("""() => {
        const k=PT.keys('metas:p:')[0];
        PT.put(k,{d:today(),v:33});
    }""")
    p.locator('#pt-ia-si').click()
    assert not p.evaluate('resultado')['ok']
    assert p.evaluate('PT.totalMedible(PT.get(PT.keys("metas:g:")[0]),today())') == 33
    iniciar(p, 'resumen', dict(semana='anterior'))
    p.evaluate('cambioPerfil=true')
    expect(p.locator(DIALOGO)).to_have_count(0, timeout=3000)
    assert not p.evaluate('resultado')['ok']


if __name__ == '__main__':
    with sync_playwright() as pw, pw.chromium.launch(executable_path=which('chromium')) as browser:
        for ancho in [320, 1280]:
            page = browser.new_page(viewport={'width': ancho, 'height': 820}, service_workers='block',
                                   timezone_id='America/Caracas', is_mobile=ancho < 600, has_touch=ancho < 600)
            errores = []
            page.on('pageerror', lambda e: errores.append(str(e)))
            page.route('**/*', responder)
            page.set_default_timeout(6000)
            page.add_init_script("""window.cola=[];window.solicitudes=[];
                localStorage.setItem('habit-solo-local','1');
                localStorage.setItem('rumbo-claude',JSON.stringify({key:'simulado'}));""")
            page.clock.set_fixed_time('2026-12-31T09:00:00-04:00')
            page.goto('https://app.test/?v=ia')
            comprobar_chat(page)
            comprobar_cambios(page)
            comprobar_seguridad(page)
            assert not errores, errores
            page.close()
            print(f'{ancho} px · Asistente, resumen, confirmaciones, metas y privacidad')
