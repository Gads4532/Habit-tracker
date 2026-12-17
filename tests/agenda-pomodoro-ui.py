"""Pomodoro dentro del intervalo de la agenda. El reloj y el audio son simulados."""
import re
from pathlib import Path
from shutil import which
from playwright.sync_api import expect, sync_playwright

URL = 'https://app.test/?v=agenda'
HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()

# Contamos una salida de audio por timbre, independientemente del número de notas.
SIMULAR = """
window.timbres = 0;
window.Notification = class { static permission = 'denied'; };
window.AudioContext = class {
  state = 'running'; currentTime = 0; destination = {};
  createBuffer() { return {}; }
  createBufferSource() { return { connect(){}, start(){} }; }
  createGain() {
    return {gain: {setValueAtTime(){}, exponentialRampToValueAtTime(){}},
      connect: dest => { if (dest === this.destination) timbres++; }};
  }
  createOscillator() { return {frequency:{}, connect(){}, start(){}, stop(){}}; }
};
"""


def probar(browser, ancho):
    movil = ancho < 600
    p = browser.new_page(viewport={'width': ancho, 'height': 850}, timezone_id='America/Caracas',
                         is_mobile=movil, has_touch=movil, service_workers='block')
    p.set_default_timeout(7000)
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url == URL else r.fulfill(json={}))
    p.add_init_script(SIMULAR)
    p.clock.install(time='2026-12-10T10:00:00Z')
    p.goto(URL)
    p.evaluate("""() => {
      state.habits = [{ id:'r', rutina:true, nombre:'Preparar la clase' },
        ...[2,3].map((min,i) => ({
          id:'h'+i, nombre:'Paso '+(i+1), padre:'r', orden:i, modo:'check', meta:1, min,
          dias:[0,1,2,3,4,5,6], horas:i ? [] : ['08:10'], creado:today(), beneficios:[], contras:[]
        }))];
      Object.assign(state.enfoque.agendaHoy, {
        items:[{id:'a',t:'Lectura',tipo:'libre',min:65,h:'06:00'}],
        organizado:Date.now(), ocultos:['sueno:bajar']
      });
      save();
    }""")
    p.reload()
    lista = p.locator('.ag-tablero')
    fila = lista.locator('[data-id="a"]')
    modo = p.locator('#tm-pomodoro')
    fase = p.locator('#tm-fase')
    panel = p.locator('#sheet-body')

    def pulsar(el):
        el.tap() if movil else el.click()

    def editar_horario():
        if fila.locator('[name=fin]').is_hidden():
            pulsar(fila.locator('.ag-intervalo-corto'))

    def iniciar_pomodoro():
        pulsar(fila.locator('.ag-mas-fila'))
        pulsar(fila.locator('[data-ag-pomodoro]'))

    def reloj():
        return p.evaluate('window.temp.estado()')

    def hasta(minuto):
        # Avanzar desde el inicio efectivo descuenta solo el tiempo en marcha.
        ms = p.evaluate('m => window.temp.estado().ini + m*60000 - Date.now()', minuto)
        p.clock.fast_forward(ms + 1500)

    def comprobar(nombre, minutos, minutos_fase, avisos):
        expect(modo).to_have_attribute('aria-pressed', 'true')
        expect(fase).to_contain_text(nombre)
        expect(fila.locator('[data-ag-pomodoro]')).to_contain_text(nombre)
        expect(fase).to_contain_text(re.compile(r'\d+:\d\d'))
        m, s = re.search(r'(\d+):(\d\d)', fase.inner_text()).groups()
        assert minutos_fase * 60 - 10 <= int(m) * 60 + int(s) <= minutos_fase * 60
        assert minutos * 60 - 10 <= reloj()['quedan'] <= minutos * 60
        assert p.evaluate('window.timbres') == avisos
        assert panel.evaluate('el => el.scrollWidth <= el.clientWidth + 1')

    # Los descansos están incluidos en los 65 minutos de la actividad.
    iniciar_pomodoro()
    assert lista.evaluate('el => el.scrollWidth <= el.clientWidth + 1')
    pulsar(p.locator('#temp-chip'))
    expect(p.locator('#tm-intervalo')).to_contain_text('6:00 AM–7:05 AM')
    comprobar('Enfoque', 65, 25, 0)
    hasta(25)
    comprobar('Descanso', 40, 5, 1)
    pulsar(p.locator('#tm-pausa'))
    pausa = reloj()
    assert pausa['pausa']
    p.reload()
    p.clock.fast_forward(8 * 60000)
    pulsar(p.locator('#temp-chip'))
    assert reloj()['quedan'] == pausa['quedan']
    comprobar('Descanso', 40, 5, 0)
    pulsar(p.locator('#tm-pausa'))
    hasta(30)
    comprobar('Enfoque', 35, 25, 1)

    # Ampliar desde la fila y ajustar a mano debe conservar la fase activa.
    pulsar(p.locator('#tm-seguir'))
    pulsar(fila.locator('[data-ag-mas]'))
    expect(fila.locator('[name=fin]')).to_have_value('07:10')
    assert reloj()['fin'] - reloj()['ini'] == 70 * 60000
    editar_horario()
    fila.locator('[name=fin]').fill('07:05')
    pulsar(fila.locator('[type=submit]'))
    assert reloj()['fin'] - reloj()['ini'] == 65 * 60000
    pulsar(p.locator('#temp-chip'))
    hasta(55)
    comprobar('Descanso', 10, 5, 2)
    hasta(60)
    comprobar('Enfoque', 5, 5, 3)
    hasta(65)
    expect(panel).to_contain_text('Se cumplió el tiempo')
    p.clock.fast_forward(5000)
    assert reloj()['quedan'] == 0 and p.evaluate('window.timbres') == 4
    pulsar(p.locator('#tm-x'))

    # Cambiar de modalidad no vuelve a empezar el reloj. Un subhábito
    # individual termina en sus dos minutos y no arranca el siguiente.
    rutina = lista.locator('[data-rut="r"]')
    pulsar(rutina.locator('.t[data-exp]').first)
    paso = rutina.locator('.ag-sub').first
    pulsar(paso.locator('.ag-paso-acciones > .ag-mas-fila'))
    pulsar(paso.locator('[data-ag-pomodoro]'))
    p.clock.fast_forward(20000)
    pulsar(p.locator('#temp-chip'))
    antes = reloj()
    assert antes['ref'] == 'h0' and not antes.get('cad')
    expect(modo).to_have_attribute('aria-pressed', 'true')
    for valor in ('false', 'true'):
        pulsar(modo)
        expect(modo).to_have_attribute('aria-pressed', valor)
        assert reloj()['fin'] == antes['fin']
    hasta(2)
    expect(panel).to_contain_text('Se cumplió el tiempo')
    assert reloj()['ref'] == 'h0' and p.evaluate('window.timbres') == 5

    if not movil:
        # Si todo lo que resta cabe en el descanso, terminar trabajando.
        pulsar(p.locator('#tm-x'))
        editar_horario()
        fila.locator('[name=fin]').fill('06:30')
        pulsar(fila.locator('[type=submit]'))
        iniciar_pomodoro()
        pulsar(p.locator('#temp-chip'))
        hasta(25)
        comprobar('Enfoque', 5, 5, 5)
        # Ampliar cuando ya se ha superado el minuto 25 no puede inventar
        # un descanso que hubiera empezado hace tres minutos.
        hasta(28)
        pulsar(p.locator('#tm-mas'))
        comprobar('Enfoque', 7, 7, 5)
        hasta(35)
        expect(panel).to_contain_text('Se cumplió el tiempo')
        assert p.evaluate('window.timbres') == 6

        # En tres horas cabe el descanso largo del cuarto bloque. Si la
        # página estuvo suspendida solo se oye el aviso del tramo actual.
        pulsar(p.locator('#tm-x'))
        editar_horario()
        fila.locator('[name=inicio]').fill('11:35')
        fila.locator('[name=fin]').fill('14:35')
        pulsar(fila.locator('[type=submit]'))
        iniciar_pomodoro()
        pulsar(p.locator('#temp-chip'))
        expect(p.locator('#tm-intervalo')).to_contain_text('11:35 AM–2:35 PM')
        hasta(115)
        comprobar('Descanso largo', 65, 15, 7)
        hasta(130)
        comprobar('Enfoque', 50, 25, 8)
    assert not errores, errores
    print(ancho, 'Pomodoro, pausas, recarga, intervalos, timbres y paso corto', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which('chromium'))
        try:
            for ancho in [320, 390, 1280]:
                probar(browser, ancho)
        finally:
            browser.close()
