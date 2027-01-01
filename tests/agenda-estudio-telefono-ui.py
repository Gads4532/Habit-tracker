"""Agenda rápida de Android. Dos medallas locales y un descanso informativo."""
from pathlib import Path
from shutil import which
from urllib.parse import urlparse

from playwright.sync_api import expect, sync_playwright


ROOT = Path(__file__).resolve().parents[1]
APP = 'https://app.test/?v=estudio'
HTML = (ROOT / 'index.html').read_bytes()
PLAN = (ROOT / 'plan-avisos.mjs').read_bytes()


def responder(r):
    url = urlparse(r.request.url)
    if url.netloc == 'app.test' and url.path == '/':
        return r.fulfill(body=HTML, content_type='text/html')
    if url.path == '/plan-avisos.mjs':
        return r.fulfill(body=PLAN, content_type='text/javascript')
    return r.fulfill(json=[] if '/rest/v1/' in url.path else {})


def comprobar_dia(dia, numero):
    filas = dia['filas']
    sesiones = [f for f in filas if '08:15' <= f['hora'] < '09:55']
    assert [(f['hora'], f['min']) for f in sesiones] == [('08:15', 40), ('09:15', 40)], filas
    for fila, materia, cantidad in zip(sesiones, ['Geografía', 'Álgebra'],
                                       ['1 documento', '5 ejercicios']):
        texto = fila['titulo']
        assert materia in texto and cantidad in texto, fila
        assert f'Sesión {numero}/3' in fila['tipo'], fila
        assert 'Medalla' in fila['tipo'] and '0 min de 2 h' in fila['tipo'], fila
        assert not fila['hecha']
    descanso = sesiones[0]['titulo'] + ' ' + sesiones[0]['tipo']
    assert 'Descanso' in descanso and '20 min' in descanso, descanso
    assert '8:55' in descanso and '9:15' in descanso, descanso
    assert sum('Descanso' in f['titulo'] + f['tipo'] for f in filas) == 1, filas


def probar(browser):
    p = browser.new_page(viewport={'width': 390, 'height': 820}, has_touch=True, is_mobile=True,
                         timezone_id='America/Caracas', service_workers='block',
                         user_agent='Android OrgPersonalAndroid/1')
    p.set_default_timeout(20000)
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.route('**/*', responder)
    p.clock.set_fixed_time('2026-09-10T07:00:00-04:00')
    p.add_init_script("""window.OrgAndroid = {
        agendaTelefono(json) { window.agendaPrueba = JSON.parse(json || 'null'); return true; },
        avisosPermitidos: () => false
    };""")
    p.goto(APP)
    for materia, hora, cantidad, unidad in [('Geografía', '08:15', 1, 'documentos de ejercicios'),
                                             ('Álgebra', '09:15', 5, 'ejercicios')]:
        p.evaluate("""([materiaNombre,horaPref,ejDia,unidadEj]) => {
          const r = est.crear({materiaNombre,nombre:'Práctica',fecha:'2026-09-13',
            metaTipo:'ambas',metaEj:ejDia*3,minEjSesion:ejDia,meta:{min:120},temas:[{t:'Repaso'}],
            config:{horaPref,ejDia,unidadEj,minDia:40,bloqueMin:40,vispera:'normal',repasos:false}});
          est.abrir(r.id);
        }""", [materia, hora, cantidad, unidad])
        p.locator('#eu-medalla').click()
        p.locator('#med-fin').click()
    p.evaluate("document.querySelector('[data-view=agenda]').click()")
    expect(p.locator('.ae-plan .ae-sesion')).to_have_count(2)
    expect(p.locator('.ae-plan .ae-pausa')).to_contain_text('20 min')
    p.reload()
    p.wait_for_function("""() => window.agendaPrueba?.dias[0].filas.some(f => f.hora === '09:15' && f.tipo.includes('Medalla'))""")
    dias = p.evaluate('window.agendaPrueba.dias')
    assert dias[0]['fecha'] == '2026-09-10'
    comprobar_dia(dias[0], 1)
    comprobar_dia(dias[1], 2)
    assert p.evaluate("""() => ![...state.tareas.items, ...state.enfoque.agendaHoy.items]
        .some(it => /descanso/i.test(it.titulo || it.t || ''))""")
    assert not errores, errores
    print('Agenda rápida con dos sesiones y un descanso sin tarea adicional')
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        with pw.chromium.launch(executable_path=which('chromium')) as browser:
            probar(browser)
