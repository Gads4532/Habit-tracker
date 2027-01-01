"""Simula la programación semanal de Android con solo los avisos de estudio."""
from datetime import datetime
from pathlib import Path
from re import search
from shutil import which
from urllib.parse import urlparse

from playwright.sync_api import expect, sync_playwright


ROOT = Path(__file__).resolve().parents[1]
APP = 'https://app.test/?v=estudio'
HTML = (ROOT / 'index.html').read_bytes()
PLAN = (ROOT / 'plan-avisos.mjs').read_bytes()
MATERIAS = [('Geografía', '08:15', 1, 'documentos de ejercicios'),
            ('Álgebra', '09:15', 5, 'ejercicios')]


def responder(r):
    url = urlparse(r.request.url)
    if url.netloc == 'app.test' and url.path == '/':
        return r.fulfill(body=HTML, content_type='text/html')
    if url.path == '/plan-avisos.mjs':
        return r.fulfill(body=PLAN, content_type='text/javascript')
    return r.fulfill(json=[] if '/rest/v1/' in url.path else {})


def comprobar(p):
    p.wait_for_function('window.semana?.length > 0')
    lote = p.evaluate('window.semana')
    assert len(lote) == len({a['id'] for a in lote}) == 6, lote
    for i, aviso in enumerate(lote):
        materia, hora, _, _ = MATERIAS[i % 2]
        inicio = datetime.fromisoformat(f'2026-09-{10 + i // 2}T{hora}:00-04:00')
        assert aviso['cuando'] == int(inicio.timestamp() * 1000), aviso
        texto = aviso['titulo'] + ' ' + aviso['texto']
        cantidad = r'\b1 documento\b' if i % 2 == 0 else r'\b5 ejercicios\b'
        assert materia in texto and search(cantidad, texto) and search(r'\b40 min\b', texto), aviso
        assert bool(search(r'\b20 min\b', texto)) == (i % 2 == 0), aviso
    assert p.evaluate("""() => {
      const cfg = JSON.parse(localStorage.getItem(claveCuenta('rumbo-avisos')) || '{}');
      return !cfg.agendaNativa && !cfg.on && !Object.keys(avisos).some(k => k.startsWith('agenda|'));
    }""")
    return lote


def probar(browser):
    p = browser.new_page(viewport={'width': 390, 'height': 820}, has_touch=True, is_mobile=True,
                         timezone_id='America/Caracas', service_workers='block',
                         user_agent='Android OrgPersonalAndroid/1')
    p.set_default_timeout(20000)
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.route('**/*', responder)
    p.clock.set_fixed_time('2026-09-10T07:00:00-04:00')
    p.add_init_script("""
      window.avisos = {};
      window.OrgAndroid = {
        agendaTelefono: () => true,
        programarAgenda: json => { window.semana = JSON.parse(json); return true; },
        programarAviso: (id, t, titulo, texto) => { avisos[id] = {t, titulo, texto}; },
        cancelarAviso: id => { delete avisos[id]; },
        avisoDado: () => false, avisoExacto: () => true, avisosPermitidos: () => true,
        canalActividadPermitido: () => true, canalAgendaPermitido: () => true
      };
    """)
    p.goto(APP)
    for materia, hora, cantidad, unidad in MATERIAS:
        p.evaluate("""([materiaNombre,horaPref,ejDia,unidadEj]) => {
          const r = est.crear({materiaNombre,nombre:'Práctica',fecha:'2026-09-13',
            metaTipo:'ambas',metaEj:ejDia*3,minEjSesion:ejDia,meta:{min:120},
            fechas:{'2026-09-13':{min:0}},temas:[{t:'Repaso'}],
            config:{horaPref,ejDia,unidadEj,minDia:40,bloqueMin:40,vispera:'normal',repasos:false}});
          est.abrir(r.id);
        }""", [materia, hora, cantidad, unidad])
        p.locator('#eu-medalla').click()
        p.locator('#med-fin').click()
    p.evaluate("""() => {
      state.tareas.items.push({id:'informe',titulo:'Enviar informe',fecha:today(),
        hora:'14:15',min:25,lista:'inbox',hecha:false});
      save(); renderAll(); window.opActualizarAvisos();
    }""")
    assert p.evaluate('window.semana') == []
    p.evaluate("""() => {
      state.enfoque.avisosEstudio = {on:true,mod:Date.now()};
      save(); renderAll();
      document.querySelector('[data-view=agenda]').click();
    }""")
    expect(p.locator('.ae-plan .ae-sesion')).to_have_count(2)
    expect(p.locator('#ag-tablero-hoy')).to_contain_text('Enviar informe')
    lote = comprobar(p)
    p.reload()
    assert comprobar(p) == lote
    assert not errores, errores
    print('Dos medallas, seis avisos de inicio, sin duplicados ni alertas de otras tareas')
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        with pw.chromium.launch(executable_path=which('chromium')) as browser:
            probar(browser)
