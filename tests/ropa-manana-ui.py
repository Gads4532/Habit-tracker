"""La indicación del paso de vestirse depende de la primera hora del día elegido."""
from pathlib import Path
from shutil import which

from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
APP = 'https://app.test/?v='
DEPORTE = 'Ponte ropa deportiva. Sin pijama.'
PLAN = 'Vístete para tu plan. Sin pijama.'
NOMBRE = 'Ponerme la ropa adecuada para la jornada 1 vez al día'


def probar(browser, ancho):
    movil = ancho < 600
    p = browser.new_page(viewport={'width': ancho, 'height': 844}, is_mobile=movil,
                         has_touch=movil, timezone_id='America/Caracas', service_workers='block')
    p.set_default_timeout(5000)
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url.startswith(APP) else r.abort())
    p.clock.set_fixed_time('2026-12-10T13:00:00Z')
    p.goto(APP+'agenda')
    p.evaluate("""nombre => {
      const paso = (id, nombre, padre, horas=[]) => ({id, nombre, padre, horas, accionNombre:'',
        modo:'check', meta:1, dias:[0,1,2,3,4,5,6], creado:'2026-12-01', beneficios:[], contras:[]});
      state.habits = [
        {id:'r', rutina:true, nombre:'Rutina matutina'},
        paso('agua','Beber agua','r',['06:20']), paso('ropa',nombre,'r'),
        paso('lavar','Lavar la ropa','r'),
        {id:'n', rutina:true, nombre:'Rutina nocturna'}, paso('noche',nombre,'n',['20:00']),
        paso('suelto',nombre,''), {...paso('otro','Entrenamiento','',['06:30']), dias:[1]}
      ];
      state.log.ropa = {'2026-12-09':'full'};
      const e = state.enfoque, mañana = '2026-12-11';
      e.sueno.despertar = '06:20';
      e.agendaHoy = {fecha:today(), organizado:Date.now(), items:[
        {id:'descanso',tipo:'sueno',t:'Dormir',h:'06:20',min:10},
        {id:'sin',tipo:'libre',t:'Sin hora',h:'',min:15},
        {id:'fin',tipo:'libre',t:'Termina al despertar',h:'06:00',min:20},
        {id:'plan',tipo:'libre',t:'Clase',h:'07:20',min:30}
      ]};
      e.agendaPlan = e.agendaPlanes[mañana] = {fecha:mañana, organizado:Date.now(),items:[
        {id:'clase',tipo:'libre',t:'Clase de mañana',h:'06:20',min:30}
      ]};
      save();
    }""", NOMBRE)
    p.reload()

    def pulsar(b):
        b.tap() if movil else b.click()

    def comprobar(fila, mensaje):
        indicacion = fila.locator('.hb-ropa-hoy')
        expect(indicacion).to_be_visible()
        expect(indicacion).to_have_text(mensaje)
        assert indicacion.evaluate('e => e.scrollHeight <= e.clientHeight+1 && e.scrollWidth <= e.clientWidth+1')
        assert fila.evaluate('e => e.scrollWidth <= e.clientWidth+1')
        assert p.evaluate('document.documentElement.scrollWidth <= innerWidth')

    def ver_rutina(mensaje):
        rutina = p.locator('#ag-tablero-hoy [data-rut="r"]')
        if rutina.locator('.t[data-exp]').get_attribute('aria-expanded') != 'true':
            pulsar(rutina.locator('.t[data-exp]'))
        comprobar(rutina.locator('.ag-sub[data-ref=ropa]'), mensaje)
        expect(p.locator('#ag-tablero-hoy .hb-ropa-hoy')).to_have_count(1)

    ver_rutina(DEPORTE)
    p.evaluate("window.agDiaIr('2026-12-11')")
    matutina = p.locator('.agd-fut .ag-rut-dia').filter(has_text='Rutina matutina')
    pulsar(matutina.locator('summary'))
    futura = matutina.locator('.agm-it').filter(has_text=NOMBRE)
    comprobar(futura, PLAN)
    expect(p.locator('.agd-fut .hb-ropa-hoy')).to_have_count(1)

    # La revisión de la primera hora respeta la duración y la configuración de sueño.
    for hora, despertar, mensaje in [('07:19', '06:20', PLAN), ('06:00', '06:30', DEPORTE),
                                     ('06:00', '06:29', PLAN)]:
        p.evaluate("""([hora,despertar]) => {
          state.enfoque.sueno.despertar = despertar;
          state.enfoque.agendaHoy.items.find(x=>x.id==='plan').h = hora;
          save();
        }""", [hora, despertar])
        p.goto(APP+'agenda')
        ver_rutina(mensaje)
    p.goto(APP+'hoy')
    rutina = p.locator('#list .title[data-id=r]')
    paso = p.locator('#list .habit[data-id=ropa]')
    if rutina.get_attribute('aria-expanded') != 'true':
        pulsar(rutina)
    comprobar(paso, PLAN)
    expect(paso.locator('.name')).to_have_text(NOMBRE)
    expect(p.locator('#list .hb-ropa-hoy')).to_have_count(1)
    for activar in [False, True]:
        pulsar(paso.locator('[data-act=edit]'))
        detalles = p.locator('#hb-edit-detalles')
        if not detalles.evaluate('e => e.open'):
            pulsar(detalles.locator('summary'))
        opcion = detalles.locator('#hb-ropa-activa')
        expect(opcion).to_be_visible()
        assert opcion.is_checked() != activar
        pulsar(opcion)
        pulsar(p.locator('#form button[type=submit]'))
        expect(p.locator('#form-dialog')).to_be_hidden()
        p.reload()
        if rutina.get_attribute('aria-expanded') != 'true':
            pulsar(rutina)
        expect(paso.locator('.hb-ropa-hoy')).to_have_count(int(activar))
        expect(paso.locator('.name')).to_have_text(NOMBRE)
        assert p.evaluate('state.log.ropa') == {'2026-12-09': 'full'}
    p.goto(APP+'agenda')
    ver_rutina(PLAN)
    assert not errores, errores
    print(ancho, 'OK')
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which('chromium'))
        try:
            for ancho in [320, 390, 1280]:
                probar(browser, ancho)
        finally:
            browser.close()
