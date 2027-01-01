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
    p.set_default_navigation_timeout(20000)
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

    # La ropa es el único paso que requiere una descripción. Cancelar no marca ni premia.
    dialogo = p.locator('#hb-ropa-dialog[open]')
    prendas = dialogo.locator('#hb-ropa-prendas')
    guardar = dialogo.locator('#hb-ropa-guardar')
    cancelar = dialogo.locator('#hb-ropa-cancelar')
    agenda = p.locator('#ag-tablero-hoy .ag-sub[data-ref=ropa]')
    casilla = agenda.locator('[data-chk]')
    primera = 'Camiseta azul, short negro y tenis'
    segunda = 'Pantalón azul y camisa blanca'

    def pendiente():
        assert p.evaluate('''() => !state.log.ropa[today()] && !state.logRopa?.ropa?.[today()]?.prendas &&
            !state.habits.find(h => h.id === 'ropa').xpDia''')

    def guardar_ropa(texto):
        expect(dialogo).to_be_visible()
        assert dialogo.evaluate('e => e.scrollWidth <= e.clientWidth+1')
        prendas.fill(texto)
        pulsar(guardar)
        expect(dialogo).to_be_hidden()
        assert p.evaluate('state.log.ropa[today()]') == 'full'
        assert p.evaluate('state.logRopa.ropa[today()].prendas') == texto

    pulsar(casilla)
    expect(dialogo).to_be_visible()
    expect(dialogo.locator('#hb-ropa-indicacion')).to_have_text(PLAN)
    for valor in ('  ', 'Hecho', 'Mi pijama'):
        prendas.fill(valor)
        pulsar(guardar)
        expect(dialogo.locator('#hb-ropa-error')).to_be_visible()
        pendiente()
    pulsar(cancelar)
    expect(casilla).to_have_attribute('aria-pressed', 'false')
    pendiente()

    # Deslizar la rutina completa tampoco puede saltarse la comprobación ni marcar a medias.
    def deslizar():
        p.locator('#ag-tablero-hoy [data-rut="r"] .t[data-exp]').evaluate('''el => {
          for (const [type,x] of [['touchstart',10],['touchmove',120],['touchend',120]]) {
            const touch = new Touch({identifier:1,target:el,clientX:x,clientY:100});
            el.dispatchEvent(new TouchEvent(type,{bubbles:true,cancelable:true,touches:[touch],changedTouches:[touch]}));
          }
        }''')
        expect(dialogo).to_be_visible()

    deslizar()
    p.keyboard.press('Escape')
    expect(dialogo).to_be_hidden()
    pendiente()
    assert p.evaluate('!state.log.agua?.[today()] && !state.log.lavar?.[today()]')

    pulsar(casilla)
    expect(prendas).to_have_value('')
    guardar_ropa(primera)
    p.reload()
    ver_rutina(PLAN)
    pulsar(agenda.locator('[data-hb-ropa-ver]'))
    expect(prendas).to_have_value(primera)
    guardar_ropa(segunda)
    p.goto(APP+'hoy')
    if rutina.get_attribute('aria-expanded') != 'true':
        pulsar(rutina)
    pulsar(paso.locator('[data-hb-ropa-ver]'))
    expect(prendas).to_have_value(segunda)
    pulsar(cancelar)
    pulsar(paso.locator('[data-act=undo]').first)
    assert p.evaluate('!state.log.ropa[today()] && !state.logRopa.ropa[today()].prendas')
    pulsar(paso.locator('.check'))
    expect(prendas).to_have_value('')
    pulsar(cancelar)
    expect(paso.locator('.check')).to_have_attribute('data-act', 'full')
    assert p.evaluate("state.log.ropa['2026-12-09']") == 'full'
    p.goto(APP+'agenda')
    ver_rutina(PLAN)
    deslizar()
    guardar_ropa(primera)
    assert p.evaluate("['agua','ropa','lavar'].every(id => state.log[id][today()] === 'full')")
    assert p.evaluate("Object.keys(state.logRopa).length === 1")

    # Anotar una fecha anterior es independiente del registro de hoy. Al unir copias,
    # prevalece la edición (o el deshacer) del día aunque se guarde otra cosa después.
    p.reload()
    p.evaluate('''() => {
      const h = state.habits.find(h => h.id === 'ropa');
      hbPasMarcar(h, '2026-12-08', 'full');
    }''')
    expect(prendas).to_have_value('')
    prendas.fill(segunda)
    pulsar(guardar)
    assert p.evaluate("state.logRopa.ropa['2026-12-08'].prendas") == segunda
    assert p.evaluate('state.logRopa.ropa[today()].prendas') == primera
    assert p.evaluate('''() => {
      const viejo = structuredClone(state), h = state.habits.find(h => h.id === 'ropa');
      hbPasMarcar(h,'2026-12-08',null);
      viejo.cambiado = state.cambiado + 100;
      const unido = mergeStates(viejo,structuredClone(state));
      return !unido.log.ropa['2026-12-08'] && !unido.logRopa.ropa['2026-12-08'].prendas &&
          unido.log.ropa['2026-12-09'] === 'full' && unido.logRopa.ropa[today()].prendas === state.logRopa.ropa[today()].prendas;
    }''')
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
