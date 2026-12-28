"""Una a una muestra una rutina plegada y permite recorrer solo los pasos de hoy."""
from pathlib import Path
from shutil import which

from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
APP = 'https://app.test/?v=agenda'


def probar(browser, ancho):
    movil = ancho < 600
    p = browser.new_page(viewport={'width': ancho, 'height': 750}, timezone_id='America/Caracas',
                         service_workers='block', is_mobile=movil, has_touch=movil,
                         color_scheme='dark' if ancho == 390 else 'light')
    errores = []
    p.on('pageerror', lambda e: errores.append(e.stack))
    p.add_init_script("localStorage.setItem('habit-solo-local','1')")
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url == APP else r.fulfill(json={}))
    p.set_default_timeout(10000)
    p.clock.set_fixed_time('2026-12-29T08:00:00-04:00')
    p.goto(APP, timeout=30000)
    js, q = p.evaluate, p.locator
    js("""()=>{
        state.habits=[{id:'r',rutina:true,nombre:'Mi mañana'},{id:'r2',rutina:true,nombre:'Al terminar'},
          ...[2,0,3,1,4].map(i=>({id:'h'+i,nombre:['Ordenar el escritorio','Leer un capítulo','Planificar la sesión','Domingo','Guardar los libros'][i],
          padre:i===4?'r2':'r',orden:i,modo:'check',min:10,meta:1,dias:i===3?[6]:[0,1,2,3,4,5,6],
          horas:i===0?['08:15']:i===4?['09:45']:[],creado:'2026-11-02',beneficios:[],contras:[]}))];
        const a=state.enfoque.agendaHoy;
        a.organizado=Date.now();a.ocultos=['sueno:bajar'];
        a.items=[{id:'entre',tipo:'libre',t:'Entregar informe',h:'08:22',min:5}];
        save();
    }""")
    p.reload()
    tarjeta = q('.ag-una')
    cabecera = tarjeta.locator('summary')
    titulo = tarjeta.locator('#ag-una-t')
    paso = tarjeta.locator('#ag-una-paso')
    hecho = tarjeta.locator('[data-foco=hecho]')
    reloj = tarjeta.locator('[data-ag-play]')

    def pulsar(el):
        # Enter también debe respetar el breve bloqueo contra el doble toque.
        expect(el).to_be_enabled()
        el.tap() if movil else el.press('Enter')

    pulsar(p.get_by_role('button', name='Una a una', exact=True))
    expect(cabecera).to_have_text('Mi mañana')
    expect(titulo).to_be_hidden()
    expect(hecho).to_be_hidden()
    assert tarjeta.inner_text().strip() == 'Mi mañana'
    assert 'Ordenar el escritorio' not in q('#view-agenda').aria_snapshot()
    expect(p.get_by_text('Ordenar el escritorio').filter(visible=True)).to_have_count(0)
    assert cabecera.bounding_box()['height'] >= 44
    pulsar(cabecera)
    expect(titulo).to_have_text('Ordenar el escritorio')
    expect(paso).to_have_text('Paso 1 de 3')
    expect(tarjeta).not_to_contain_text('Leer un capítulo')
    assert tarjeta.inner_text().count('Mi mañana') == 1
    pulsar(tarjeta.locator('[data-rutina-editar]'))
    expect(q('#rut-dia-inicio')).to_have_value('08:15')
    q('#rut-dia-inicio').fill('08:10')
    pulsar(q('#rut-dia-guardar'))
    expect(q('#sheet')).to_be_hidden()
    expect(tarjeta).to_contain_text('8:10 AM')
    pulsar(reloj)
    expect(reloj).to_have_attribute('data-estado', 'corre')
    pulsar(cabecera)
    expect(reloj).to_be_hidden()
    pulsar(cabecera)
    expect(reloj).to_have_attribute('data-estado', 'corre')
    pulsar(reloj)
    expect(reloj).to_have_attribute('data-estado', 'pausa')
    assert tarjeta.evaluate('e=>e.scrollWidth<=e.clientWidth+1')

    # La actividad de las 8:22 no interrumpe la secuencia abierta.
    for i, nombre in enumerate(['Leer un capítulo', 'Planificar la sesión'], 2):
        pulsar(hecho)
        expect(titulo).to_have_text(nombre)
        expect(titulo).to_be_visible()
        expect(paso).to_have_text(f'Paso {i} de 3')
        expect(hecho).to_have_count(1)
        assert js("!state.habits.some(h=>h.celeDia===today())")
        if not movil:
            expect(titulo).to_be_focused()
    pulsar(hecho)
    expect(titulo).to_have_text('Entregar informe')
    expect(paso).to_have_text('Paso 2 de 3')
    assert js("['h0','h1','h2'].every(id=>state.log[id]?.[today()]==='full')")
    assert js("state.habits.find(h=>h.id==='h2').celeDia===today()")
    expect(q('#cele-go')).to_be_visible()
    q('#cele-go').press('Enter')
    expect(q('#cele-go')).to_be_hidden()
    pulsar(hecho)
    expect(cabecera).to_have_text('Al terminar')
    expect(titulo).to_be_hidden()
    if not movil:
        expect(cabecera).to_be_focused()
    pulsar(cabecera)
    expect(titulo).to_have_text('Guardar los libros')
    expect(paso).to_have_text('Paso 1 de 1')
    # Dos perfiles con los mismos identificadores de prueba no comparten la apertura.
    js("""()=>{
        const anterior=uidLocal;
        try { uidLocal='otro-perfil'; agCal.poner('una'); }
        finally { uidLocal=anterior; }
    }""")
    expect(titulo).to_be_hidden()
    pulsar(cabecera)
    p.reload()
    expect(cabecera).to_have_text('Al terminar')
    expect(titulo).to_be_hidden()
    pulsar(cabecera)
    pulsar(hecho)
    expect(titulo).to_have_text('Completaste las actividades de hoy')
    assert not errores, errores
    p.close()
    print(ancho, 'Rutina plegada, horario, reloj, avance y recarga verificados', flush=True)


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which('chromium'))
        try:
            for ancho in [320, 390, 1280]:
                probar(browser, ancho)
        finally:
            browser.close()
