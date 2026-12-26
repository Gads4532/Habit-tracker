"""Comprobación de Agenda y Estudio. Sin red, usuario y material ficticios."""
import json
from pathlib import Path
from shutil import which
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


ROOT = Path(__file__).resolve().parents[1]
DIA, MANANA = '2026-09-11', '2026-09-12'
UID = '00000000-0000-4000-8000-000000000022'
HTML = (ROOT / 'index.html').read_bytes()


def responder(r):
    u = urlsplit(r.request.url)
    if u.netloc == 'app.test' and u.path == '/':
        return r.fulfill(body=HTML, content_type='text/html')
    if u.netloc == 'app.test' and u.path == '/plan-avisos.mjs':
        return r.fulfill(body=(ROOT / 'plan-avisos.mjs').read_bytes(), content_type='text/javascript')
    if u.netloc == 'app.test' and u.path == '/revision-estudio.mjs':
        return r.fulfill(body='export function abrirRevision(api) { window.lector = api; }',
                         content_type='text/javascript')
    return r.fulfill(json=[] if '/rest/v1/' in u.path else {})


def ejecutar(browser):
    p = browser.new_page(viewport={'width': 360, 'height': 820}, has_touch=True, is_mobile=True,
                         timezone_id='America/Caracas', service_workers='block')
    p.set_default_timeout(60000)
    p.route('**/*', responder)
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.on('console', lambda m: errores.append(m.text) if 'oyente' in m.text else None)
    sesion = json.dumps({'uid': UID, 'access_token': UID, 'expires_at': 4102444800000})
    p.add_init_script('localStorage.setItem("habit-auth",' + json.dumps(sesion) + ')')

    def hora(h):
        p.clock.set_fixed_time(DIA + 'T' + h + ':00-04:00')

    hora('09:55')
    p.goto('https://app.test/?v=agenda')
    ruta, bid, aid = p.evaluate("""() => {
        const r = est.crear({materiaNombre:'Álgebra',nombre:'Problemas',fecha:'2026-09-14',
            metaTipo:'ambas',metaEj:15,meta:{min:120},temas:[{t:'Práctica'}],
            config:{horaPref:'10:00',minDia:40,bloqueMin:40,vispera:'normal',repasos:false,ejDia:5}});
        r.plan.forEach((b,i) => {
            b.ej = 5;
            b.preparada = {titulo:'Problemas '+(i+1),mod:Date.now(),curso:'demo',
                claves:Array.from({length:5}, (_,j) => '7.1-'+(5*i+j+1)),min:40,cantidad:5};
        });
        state.enfoque.revisionEstudio = {demo:{nombre:'Álgebra',ruta:r.id,total:15,mod:Date.now(),hechos:{}}};
        save(); renderAll();
        return [r.id, r.plan[0].id,state.enfoque.agendaHoy.items.find(it=>it.ref===r.plan[0].id).id];
    }""")
    panel = p.locator('#view-agenda [data-seg-panel]')
    hoja = p.locator('#sheet-body')
    selector = f'[data-seg-abrir="{aid}"]'
    acceso = p.locator('#view-agenda [data-revisar=demo]').first

    def abrir():
        panel.locator('[data-seg-lista]').tap()
        hoja.locator(selector).tap()
        expect(hoja.locator('[data-seg-resp=resultado]')).to_be_visible()
        assert hoja.evaluate('el => el.scrollWidth <= el.clientWidth + 1')

    def intento(k):
        acceso.tap()
        p.wait_for_function('!!window.lector')
        return p.evaluate("""k=>{
            const id = lector.anotarIntento(k,false,{d:today()});
            const en = lector.intentos(k).find(it=>it.id===id).en;
            lector.salir(); delete window.lector;
            return en;
        }""", k)

    def datos():
        return p.evaluate("""([rid,bid])=>{
            const e=state.enfoque, r=est.ruta(rid), b=est.bloque(bid);
            const de=k=>Object.values(e.seguimiento?.[k]||{}).filter(x=>x.clave==='estudio:'+bid);
            return {
                bloque:[b.d,b.h,b.min,b.preparada.min,b.preparada.cantidad,!!b.hecho],
                real:[est.real(rid).min,est.real(rid).ej],tandas:r.sesiones.filter(x=>x.preparadaId===bid).map(x=>[x.d,x.min,x.cantidad]),
                filas:e.agendaHoy.items.filter(x=>x.ref===bid).map(x=>[x.h,!!x.hecho]),
                registros:de('registros').map(x=>[x.estado,x.nota]),
                huellas:de('huellas').map(x=>[x.h,x.estado,x.senal||0,x.destino||'',x.hora||''])
            };
        }""", [ruta, bid])

    def responder_nota(accion, texto):
        abrir()
        hoja.locator(f'[data-seg-resp="{accion}"]').tap()
        antes = datos()
        nota = hoja.locator('#seg-nota')
        nota.fill('  ')
        hoja.locator('#seg-ok').tap()
        expect(nota).to_be_visible()
        assert datos() == antes
        nota.fill(texto)
        hoja.locator('#seg-ok').tap()
        d = datos()
        assert [accion, texto] in d['registros'], d
        assert d['bloque'] == antes['bloque'] and d['real'] == antes['real'] and d['huellas'] == antes['huellas'], d

    expect(panel).to_be_visible()
    intento('7.1-1')  # antes de las 10
    hora('10:01')
    p.evaluate('renderAll()')
    abrir()
    expect(hoja).to_contain_text('0/40 min · 1/5 ejercicios')
    expect(hoja).not_to_contain_text('Avance registrado')
    assert not datos()['huellas'], datos()
    p.keyboard.press('Escape')
    hora('10:04')
    adentro = intento('7.1-1')  # misma clave, segundo intento
    abrir()
    expect(hoja).to_contain_text('Avance registrado')
    expect(hoja).to_contain_text('0/40 min · 1/5 ejercicios')
    p.keyboard.press('Escape')
    hora('10:40')
    intento('7.1-2')  # en el límite final ya no pertenece al intervalo
    abrir()
    expect(hoja).to_contain_text('Falta cerrar')
    expect(hoja).to_contain_text('0/40 min · 2/5 ejercicios')
    p.keyboard.press('Escape')
    huella = [['10:00', 'avance', adentro, '', '']]
    assert datos()['huellas'] == huella and not datos()['registros'], datos()
    print('Intentos antes, durante y al cierre verificados', flush=True)

    hora('10:41')
    responder_nota('resultado', 'Terminé una parte.')
    expect(hoja.locator('#sp-min')).to_be_visible()
    hoja.locator('#sp-min').fill('15')
    hoja.locator('#sp-ej').fill('1')
    hoja.locator('#sp-anotar').tap()
    d = datos()
    assert d['real'] == [15, 3] and d['tandas'] == [[DIA, 15, 1]], d
    assert d['bloque'] == [DIA, '10:00', 40, 40, 5, False] and d['filas'] == [['10:00', False]], d
    assert d['huellas'] == huella, d
    print('Resultado parcial tras guardar en hoja nativa', flush=True)

    hora('10:42')
    responder_nota('mover', 'Quizá necesite cambiar la hora.')
    hoja.locator('#sp-h').fill('11:30')
    hoja.locator('[data-sp-cerrar]').tap()
    d = datos()
    assert d['huellas'] == huella and d['bloque'][1] == '10:00', d
    hora('10:44')
    responder_nota('mover', 'Continuaré por la tarde.')
    hoja.locator('#sp-h').fill('13:30')
    hoja.locator('#sp-guardar').tap()
    p.reload()
    expect(panel).to_be_visible()
    d = datos()
    assert d['bloque'] == [DIA, '13:30', 40, 40, 5, False] and d['filas'] == [['13:30', False]], d
    huella = [['10:00', 'movido', adentro, DIA, '13:30']]
    assert d['huellas'] == huella and d['real'] == [15, 3], d
    print('Cancelar, reprogramar hora y recargar verificados', flush=True)

    hora('10:46')
    responder_nota('mover', 'Cambio a mañana.')
    hoja.locator('#sp-d').fill(MANANA)
    hoja.locator('#sp-h').fill('11:20')
    hoja.locator('#sp-guardar').tap()
    p.reload()
    expect(panel).to_be_visible()
    d = datos()
    assert d['bloque'] == [MANANA, '11:20', 40, 40, 5, False] and not d['filas'], d
    assert d['real'] == [15, 3] and d['tandas'] == [[DIA, 15, 1]], d
    assert sorted(d['huellas']) == huella + [['13:30', 'movido', 0, MANANA, '11:20']], d
    panel.locator('[data-seg-hist]').tap()
    expect(hoja).to_contain_text('Cambio a mañana.')
    expect(hoja).to_contain_text('Nuevo horario · '+MANANA)
    expect(hoja).to_contain_text('Registro de estudio · 2026-09-11 · 10:04:00 UTC-04:00')
    assert not errores, errores
    print('Reprogramación de día, historial y avance conservado tras recargar', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw, pw.chromium.launch(executable_path=which('chromium')) as browser:
        ejecutar(browser)
