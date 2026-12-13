"""Ejecuta el plan compartido con un puente Android simulado, sin avisos reales."""
from pathlib import Path
from shutil import which
from playwright.sync_api import sync_playwright


ROOT = Path(__file__).resolve().parents[1]
URL = 'https://app.test/?v=agenda'
PLAN = (ROOT / 'plan-avisos.mjs').read_bytes()
HTML = (ROOT / 'index.html').read_text().replace(
    'window.avReprogramar = avReprogramar;',
    '''window.pruebaAndroid = { avPasada, avProgramarPersonalesAndroid,
        parar: () => tempNativo('paro') };
    window.avReprogramar = avReprogramar;''').encode()


def comprobar(browser):
    p = browser.new_page(viewport={'width': 390, 'height': 820}, is_mobile=True,
                         has_touch=True, timezone_id='America/Caracas',
                         user_agent='Android OrgPersonalAndroid/1.0', service_workers='block')
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html') if r.request.url == URL
            else r.fulfill(body=PLAN, content_type='text/javascript') if r.request.url.endswith('/plan-avisos.mjs')
            else r.fulfill(json={}))
    p.add_init_script("""window.alarmas = new Map(); window.enviados = 0;
        window.OrgAndroid = {
          avisosPermitidos: () => true,
          programarAviso: (id, t, titulo, texto, sonido) => {
            if (id.startsWith('agenda|personal-')) ++enviados;
            alarmas.set(id, {t, titulo, texto, sonido});
          },
          cancelarAviso: id => id ? alarmas.delete(id) : alarmas.clear()
        };
        window.personales = () => [...alarmas].filter(([k])=>k.startsWith('agenda|personal-'));
        window.guardar = lista => {
          const prefs = {personales:lista, manana:false, habitos:false, planes:false,
            proyectos:false, agenda:false, constantes:false, mediodia:false, noche:false, semana:false};
          localStorage.setItem('rumbo-avisos',JSON.stringify({on:true, modo:'android', prefs}));
        };""")
    p.clock.set_fixed_time('2026-12-10T13:59:30Z')
    p.goto(URL)
    p.evaluate("""async () => {
        window.uno = {id:'a', texto:'Preparar los apuntes', fecha:'2026-12-10', hora:'10:00',
          dias:[], desde: Date.now()};
        window.lejos = {...uno, id:'b', fecha:'2028-07-07', texto:'Renovar la inscripción'};
        window.diario = {...uno, id:'c', dias:[0,1,2,3,4,5,6], hora:'16:00', texto:'Ordenar el escritorio'};
        guardar([uno, lejos, diario]);
        await pruebaAndroid.avProgramarPersonalesAndroid(uno.id);
        await pruebaAndroid.avPasada();
        await pruebaAndroid.avPasada();
    }""")
    assert p.evaluate('enviados === 16 && personales().length === 16')
    assert p.evaluate("""personales().some(([k,a])=>a.t===Date.parse('2026-12-10T14:00:00Z') &&
        a.titulo === uno.texto && a.sonido && a.texto.includes('10:00'))""")
    assert p.evaluate("personales().some(([k,a])=>a.t===Date.parse('2028-07-07T14:00:00Z'))")
    assert p.evaluate("![...alarmas.keys()].some(k=>k.startsWith('su|op|') && k.includes('personal-'))")
    p.evaluate("""async () => {
        guardar([{...uno, texto:'Cambió el texto'}, diario]);
        await pruebaAndroid.avProgramarPersonalesAndroid(uno.id);
        pruebaAndroid.parar();
    }""")
    assert p.evaluate("personales().length===15 && personales().some(([k,a])=>a.titulo==='Cambió el texto')")
    p.evaluate("""async () => {
        guardar([{...uno, hora:'18:00'}]);
        await pruebaAndroid.avProgramarPersonalesAndroid(uno.id);
    }""")
    assert p.evaluate("personales().length===1 && personales()[0][1].t===Date.parse('2026-12-10T22:00:00Z')")
    p.reload()
    p.evaluate('pruebaAndroid.avPasada()')
    assert p.evaluate("personales().length===1 && personales()[0][1].t===Date.parse('2026-12-10T22:00:00Z')")
    p.evaluate('guardar([]); pruebaAndroid.avProgramarPersonalesAndroid()')
    assert p.evaluate('personales().length===0')
    assert p.evaluate("""async () => {
        guardar(Array.from({length:64}, (_,i)=>({id:'m'+i, texto:'Planificar', fecha:'2026-12-10',
          hora:'18:00', dias:[], desde: Date.now()})));
        try { await pruebaAndroid.avProgramarPersonalesAndroid('m63'); }
        catch (e) { return e.message.includes('espacio') && personales().length===0; }
    }""")
    p.evaluate("""async () => {
        state.enfoque.vacaciones = {act:{desde:'2026-12-10',hasta:'2026-12-15',t:Date.now()}};
        guardar([{id:'d', texto:'Repasar', fecha:'2026-12-10', hora:'18:00',
          dias:[0,1,2,3,4,5,6], desde:Date.now()}]);
        await pruebaAndroid.avProgramarPersonalesAndroid('d');
        await pruebaAndroid.avPasada();
    }""")
    assert p.evaluate("personales()[0][1].t===Date.parse('2026-12-16T22:00:00Z')")
    assert p.evaluate("""async () => {
        const permiso = OrgAndroid.avisosPermitidos;
        OrgAndroid.avisosPermitidos = () => false;
        try { await pruebaAndroid.avProgramarPersonalesAndroid('d'); }
        catch (e) { return e.message.includes('Permite'); }
        finally { OrgAndroid.avisosPermitidos = permiso; }
    }""")
    p.evaluate('window.avCuentaCambio()')
    assert p.evaluate('!personales().length')
    p.evaluate("pruebaAndroid.avProgramarPersonalesAndroid('d')")
    assert p.evaluate('personales().length===14')
    p.evaluate('window.avSalir()')
    assert p.evaluate("!personales().length && !localStorage.getItem('op-avisos-personales')")
    assert not errores, errores
    print('Android simulado · programación personal, repetición, edición, recarga, vacaciones y baja')
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which('chromium'))
        try:
            comprobar(browser)
        finally:
            browser.close()
