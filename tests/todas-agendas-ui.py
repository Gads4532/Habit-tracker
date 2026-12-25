"""Navegación por fechas desde Agenda sin modificar los planes al consultarlos."""
from pathlib import Path
from shutil import which

from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
URL = 'https://app.test/?v=agenda'


def probar(browser, ancho):
    movil = ancho < 600
    p = browser.new_page(viewport={'width': ancho, 'height': 820}, is_mobile=movil,
                         has_touch=movil, timezone_id='America/Caracas', service_workers='block')
    p.set_default_navigation_timeout(30000)
    p.set_default_timeout(10000)
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url == URL else r.fulfill(json={}))
    p.clock.set_fixed_time('2026-12-13T15:00:00Z')
    p.goto(URL)
    p.evaluate("""() => {
        const e = state.enfoque;
        const fila = (id,t,h,min) => ({id, ref:id, tipo:'libre', t,h,min});
        e.agendaHist['2026-12-04'] = [fila('antigua','Práctica de dibujo','10:00',60)];
        e.agendaHist['2026-12-12'] = [
            fila('nota','Sin horario','',10),
            fila('clase','Clase <de física>','09:00',45),
            fila('caminar','Caminar','14:00',30)
        ];
        e.agendaHoy = {fecha:today(), organizado:Date.now(), ocultos:[],
                       items:[fila('hoy','Revisar el informe','13:30',30)]};
        e.agendaPlanes['2026-12-14'] = {fecha:'2026-12-14', organizado:Date.now(),
            items:[fila('taller','Taller de cerámica','10:00',90)]};
        state.habits.push({id:'leer', nombre:'Leer diez páginas', creado:today(), modo:'check',
                           meta:1, dias:[1], horas:['07:10'], beneficios:[], contras:[]});
        state.tareas.items.push({id:'ejercicio', titulo:'Estudiar matemáticas',
                                fecha:'2026-12-16', lista:'inbox', hecha:false});
        save();
    }""")
    p.reload()
    p.locator('#ag-detalles').click()
    vista = p.locator('#act-vista')

    def pulsar(selector):
        boton = p.locator(selector)
        if movil:
            boton.tap()
        else:
            boton.click()

    def abrir_agendas():
        semana = '[aria-controls="ag-util-semana"][aria-expanded="false"]'
        if p.locator(semana).is_visible():
            pulsar(semana)
        pulsar('#as-todas')

    def datos():
        return p.evaluate("""() => {
            const e = state.enfoque;
            return [e.agendaHist,e.agendaPlanes,state.habits,state.tareas.items];
        }""")

    def fecha(d):
        return f'[data-act-abrir="{d}"]'

    def periodo(desde, hasta):
        botones = vista.locator('[data-act-abrir]')
        expect(botones).to_have_count(7)
        expect(botones.first).to_have_attribute('data-act-abrir', desde)
        expect(botones.last).to_have_attribute('data-act-abrir', hasta)
        assert p.locator('#sheet-body').evaluate('el => el.scrollWidth <= el.clientWidth + 1')

    abrir_agendas()
    periodo('2026-12-11', '2026-12-17')
    inicial = datos()
    ayer = vista.locator(fecha('2026-12-12'))
    expect(ayer).to_contain_text('Clase <de física>')
    expect(ayer).to_contain_text('9:00 AM–9:45 AM')
    expect(ayer).to_contain_text('+ 1 más')
    expect(vista.locator('[aria-current="date"]')).to_contain_text('Revisar el informe')
    expect(vista.locator(fecha('2026-12-14'))).to_contain_text('Taller de cerámica')
    expect(vista.locator(fecha('2026-12-15'))).to_contain_text('Leer diez páginas')
    expect(vista.locator(fecha('2026-12-15'))).to_contain_text('7:10 AM')
    expect(vista.locator(fecha('2026-12-16'))).to_contain_text('Estudiar matemáticas')
    expect(vista.locator(fecha('2026-12-16'))).to_contain_text('Sin hora')
    pulsar('#act-ant')
    periodo('2026-12-04', '2026-12-10')
    expect(vista).to_contain_text('Práctica de dibujo')
    pulsar('#act-hoy')
    pulsar('#act-sig')
    periodo('2026-12-18', '2026-12-24')
    pulsar('#act-sig')
    periodo('2026-12-25', '2026-12-31')
    pulsar('#act-sig')
    periodo('2027-01-01', '2027-01-07')
    pulsar('#act-mes')
    expect(p.locator('#ac-mes')).to_contain_text('Enero de 2027')
    pulsar('#ac-todas')
    periodo('2027-01-01', '2027-01-07')
    pulsar('#act-hoy')
    assert datos() == inicial

    for d, titulo in [('2026-12-12', 'Clase <de física>'), ('2026-12-14', 'Taller de cerámica'),
                      ('2026-12-13', 'Revisar el informe')]:
        pulsar(fecha(d))
        expect(vista).to_be_hidden()
        assert p.evaluate('agDiaVer()') == (None if d == '2026-12-13' else d)
        expect(p.locator('#view-agenda')).to_contain_text(titulo)
        abrir_agendas()

    pulsar('[data-act-revisar="2026-12-15"]')
    expect(p.locator('#ac-revisar')).to_have_attribute('data-fecha', '2026-12-15')
    expect(p.locator('#ac-revisar')).to_contain_text('Leer diez páginas')
    pulsar('#ac-cancelar')
    assert datos() == inicial
    assert not errores, errores
    print(ancho, 'vista por fechas, navegación y apertura sin guardar', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which('chromium'))
        try:
            for ancho in [320, 1280]:
                probar(browser, ancho)
        finally:
            browser.close()
