"""Un solo aviso por fin de reloj, sin emitir sonidos o notificaciones reales."""
from pathlib import Path
from shutil import which
from playwright.sync_api import sync_playwright

URL = 'https://app.test/?v=agenda'
HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()

SIMULAR = """
window.tonos = [];
window.avisos = [];
window.programados = new Map();
window.alarmas = new Map();
window.AudioContext = class {
  state = 'running'; currentTime = 0; destination = {};
  createBuffer() { return {}; }
  createBufferSource() { return { connect(){}, start(){ window.audioListo = true; } }; }
  createGain() { return { gain: {setValueAtTime(){}, exponentialRampToValueAtTime(){}}, connect(){} }; }
  createOscillator() {
    return { frequency: {}, connect(){}, start(){ tonos.push(this.frequency.value); }, stop(){} };
  }
};
window.Notification = class { static permission = 'granted'; };
navigator.serviceWorker.getRegistration = async () => ({
  getNotifications: async () => [...programados.keys()].map(k => ({close: () => programados.delete(k)})),
  showNotification: async (titulo, op) => {
    if (op.silent && op.vibrate) throw new TypeError('silent con vibrate');
    if (op.showTrigger) { programados.set(op.showTrigger.fin, op); return; }
    if (op.tag === 'temporizador') avisos.push({titulo, ...op});
  }
});
window.OrgAndroid = {
  avisosPermitidos: () => true,
  programarAviso: (k, fin, titulo, texto, sonido) => alarmas.set(k, {fin, sonido}),
  cancelarAviso: k => alarmas.delete(k),
  avisoDado: (k, fin) => window.entregado === fin
};
"""


def abrir(browser, android=False):
    p = browser.new_page(viewport={'width': 390, 'height': 850}, timezone_id='America/Caracas',
                         is_mobile=True, has_touch=True, service_workers='block',
                         user_agent='Android OrgPersonalAndroid/1.0' if android else None)
    p.set_default_timeout(6000)
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url == URL else r.fulfill(json={}))
    p.add_init_script(SIMULAR)
    p.clock.install(time='2026-12-10T10:00:00Z')
    p.goto(URL)
    p.evaluate("""() => {
      state.habits = [{ id:'r', rutina:true, nombre:'Preparar la clase' },
        ...[2,3].map((min,i) => ({
          id:'h'+i, nombre:'Paso '+(i+1), padre:'r', orden:i, modo:'check', meta:1, min,
          dias:[0,1,2,3,4,5,6], horas:i ? [] : ['07:10'], creado:today(), beneficios:[], contras:[]
        }))];
      Object.assign(state.enfoque.agendaHoy, {
        items:[{id:'a',t:'Lectura',tipo:'libre',min:4,h:'06:00'}],
        organizado:Date.now(), ocultos:['sueno:bajar']
      });
      save();
    }""")
    p.reload()
    return p


def fin(p):
    quedan = p.evaluate('window.temp.estado().quedan')
    p.clock.fast_forward(1000 * (quedan + 2))


def comprobar(p, timbres, silencios):
    tonos, avisos = p.evaluate('[tonos, avisos]')
    # Cada timbre produce cuatro notas con su armónico.
    assert len(tonos) == timbres * 8 and all(f > 0 for f in tonos), tonos
    assert [a['silent'] for a in avisos] == silencios, avisos


def ampliar(p):
    p.locator('#temp-chip').tap()
    antes = p.evaluate('window.temp.estado().fin')
    p.locator('#tm-mas').tap()
    despues = p.evaluate('window.temp.estado().fin')
    assert abs(despues - antes - 300000) < 1000
    p.locator('#tm-seguir').tap()


def probar_web(browser):
    p = abrir(browser)
    play = p.locator('.ag-tablero [data-id="a"] [data-ag-play]')
    play.tap()
    ampliar(p)
    p.clock.fast_forward(241000)
    comprobar(p, 0, [])
    play.tap()
    p.clock.fast_forward(360000)
    comprobar(p, 0, [])
    play.tap()
    p.reload()
    p.locator('#temp-chip').tap()
    assert p.evaluate('!!window.audioListo')
    fin(p)
    comprobar(p, 1, [True])
    p.clock.fast_forward(5000)
    comprobar(p, 1, [True])
    # La acción del aviso amplía el intervalo sin volver a sonar por el fin anterior.
    assert p.evaluate("window.opTempAccion('mas5', avisos[0].data.k)")
    assert p.evaluate('window.temp.estado().quedan') == 300
    assert p.locator('#tm-intervalo').inner_text() == 'Hoy · 6:00 AM–6:14 AM · 14 min'
    comprobar(p, 1, [True])
    fin(p)
    comprobar(p, 2, [True, True])
    p.reload()
    p.clock.fast_forward(5000)
    comprobar(p, 0, [])
    p.evaluate('window.temp.dejar()')
    p.locator('.ag-tablero [data-ag-play-rut="r"]').tap()
    fin(p)
    assert p.evaluate('window.temp.estado().ref') == 'h1'
    comprobar(p, 1, [True])
    fin(p)
    comprobar(p, 2, [True, True])
    p.evaluate('window.temp.dejar()')
    play.tap()
    p.locator('#temp-chip').tap()
    assert p.locator('#tm-sonido').is_checked()
    p.locator('#tm-sonido').tap()
    assert p.evaluate("localStorage.getItem('ag-temp-sonido') === '0'")
    fin(p)
    comprobar(p, 2, [True, True, True])
    p.close()


def probar_oculto(browser):
    p = abrir(browser)
    play = p.locator('.ag-tablero [data-id="a"] [data-ag-play]')
    play.tap()
    p.evaluate("Object.defineProperty(document, 'visibilityState', {value:'hidden'})")
    fin(p)
    comprobar(p, 0, [False])
    p.evaluate("window.temp.dejar(); Notification.permission = 'denied'")
    play.tap()
    fin(p)
    comprobar(p, 1, [False])
    p.close()


def probar_programado(browser):
    p = abrir(browser)
    p.evaluate("""() => {
      Notification.prototype.showTrigger = null;
      window.TimestampTrigger = class { constructor(fin) { this.fin = fin; } };
    }""")
    play = p.locator('.ag-tablero [data-id="a"] [data-ag-play]')
    play.tap()
    inicial = p.evaluate('window.temp.estado().fin')
    assert p.evaluate('[...programados.keys()]') == [inicial]
    ampliar(p)
    assert p.evaluate('[...programados.keys()]') == [p.evaluate('window.temp.estado().fin')]
    play.tap()
    assert p.evaluate('programados.size') == 0
    play.tap()
    assert p.evaluate('[...programados.keys()]') == [p.evaluate('window.temp.estado().fin')]
    fin(p)
    comprobar(p, 0, [])  # El aviso programado ya se ocupa del sonido.
    p.close()


def probar_android(browser):
    p = abrir(browser, android=True)
    play = p.locator('.ag-tablero [data-id="a"] [data-ag-play]')
    play.tap()
    ampliar(p)
    pendientes = "[...alarmas].filter(([k])=>k.startsWith('a|')).map(([,v])=>v)"
    assert p.evaluate(pendientes) == [{'fin': p.evaluate('window.temp.estado().fin'), 'sonido': True}]
    play.tap()
    assert p.evaluate(pendientes) == []
    play.tap()
    p.evaluate('window.entregado = window.temp.estado().fin')
    fin(p)
    comprobar(p, 0, [])
    p.evaluate('window.temp.dejar()')
    play.tap()
    fin(p)
    comprobar(p, 1, [])
    p.evaluate("window.temp.dejar()")
    play.tap()
    p.locator('#temp-chip').tap()
    p.locator('#tm-sonido').tap()
    assert p.evaluate(pendientes) == [{'fin': p.evaluate('window.temp.estado().fin'), 'sonido': False}]
    fin(p)
    comprobar(p, 1, [])
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which('chromium'))
        try:
            for prueba in [probar_web, probar_oculto, probar_programado, probar_android]:
                prueba(browser)
                print(prueba.__name__, 'OK', flush=True)
        finally:
            browser.close()
