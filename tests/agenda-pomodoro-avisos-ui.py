"""Avisos intermedios sin acciones. Usa los dobles de audio y Android de agenda-sonido-ui."""
from pathlib import Path
from runpy import run_path
from shutil import which
from playwright.sync_api import sync_playwright

sonido = run_path(str(Path(__file__).with_name('agenda-sonido-ui.py')))


def abrir(browser, modo):
    p = sonido['abrir'](browser, android=modo == 'android')
    p.evaluate("state.enfoque.agendaHoy.items.find(it => it.id === 'a').min = 65; save()")
    p.reload()
    if modo == 'triggers':
        p.evaluate("""() => {
          Notification.prototype.showTrigger = null;
          window.TimestampTrigger = class { constructor(fin) { this.fin = fin; } };
          navigator.serviceWorker.getRegistration = async () => ({
            getNotifications: async ({tag}) => [...programados.keys()].filter(k => !tag || k === tag)
              .map(k => ({tag:k, close: () => programados.delete(k)})),
            showNotification: async (titulo, op) => {
              if (op.showTrigger) programados.set(op.tag, op);
              else avisos.push(op);
            }
          });
        }""")
    fila = p.locator('.ag-tablero [data-id="a"]')
    fila.locator('.ag-mas-fila').tap()
    fila.locator('[data-ag-pomodoro]').tap()
    p.locator('#temp-chip').tap()
    return p


def hasta(p, minuto):
    ms = p.evaluate('m => window.temp.estado().ini + m*60000 - Date.now()', minuto)
    p.clock.fast_forward(ms + 1200)


def probar_web(browser):
    p = abrir(browser, 'web')
    for i, (minuto, nombre) in enumerate([(25, 'Descanso'), (30, 'Enfoque'), (55, 'Descanso'), (60, 'Enfoque')]):
        hasta(p, minuto)
        p.clock.fast_forward(2000)
        sonido['comprobar'](p, i+1, [True] * (i+1))
        aviso = p.evaluate('avisos.at(-1)')
        assert aviso['titulo'].startswith(nombre) and aviso['body'] == 'Lectura' and not aviso['actions'], aviso
    hasta(p, 65)
    sonido['comprobar'](p, 5, [True] * 5)
    assert p.evaluate("avisos.at(-1).actions.map(a=>a.action)") == ['hecho', 'mas5']
    p.close()


def probar_rutina(browser):
    p = sonido['abrir'](browser, android=True)
    p.evaluate("state.enfoque.agendaHoy.items.find(it => it.ref === 'h1').min = 65; save()")
    p.reload()
    rutina = p.locator('.ag-tablero [data-rut="r"]')
    rutina.locator('.ag-fila-controles > .ag-mas-fila').tap()
    rutina.locator('.ag-fila-controles [data-ag-pomodoro]').tap()
    inicio = p.evaluate('window.temp.estado().ini')
    pendientes = "[...alarmas].filter(([k])=>k.includes(':habito:')).map(([,a])=>a.fin)"
    finales = [inicio + m*60000 for m in [2, 27, 32, 57, 62, 67]]
    assert sorted(p.evaluate(pendientes)) == finales
    hasta(p, 2)
    assert sorted(p.evaluate(pendientes)) == finales[1:]
    sonido['comprobar'](p, 1, [])
    p.close()


def probar_programados(browser, modo):
    p = abrir(browser, modo)

    def comprobar(minutos, sonido_on=True):
        if modo == 'android':
            lista = p.evaluate("""[...alarmas].filter(([k])=>k.startsWith('a|') || k.startsWith('su|pom|'))
                .map(([k,a]) => [a.fin, a.sonido, k.startsWith('a|')])""")
        else:
            lista = p.evaluate('[...programados.values()].map(a => [a.showTrigger.fin, !a.silent, !!a.actions.length])')
        inicio = p.evaluate('window.temp.estado().ini')
        assert sorted(lista) == [[inicio + m*60000, sonido_on, m == minutos[-1]] for m in minutos], lista

    comprobar([25, 30, 55, 60, 65])
    p.locator('#tm-mas').tap()
    comprobar([25, 30, 55, 60, 70])
    p.locator('#tm-pausa').tap()
    comprobar([])
    p.clock.fast_forward(80000)
    p.locator('#tm-pausa').tap()
    comprobar([25, 30, 55, 60, 70])
    p.locator('#tm-sonido').tap()
    comprobar([25, 30, 55, 60, 70], False)
    p.locator('#tm-sonido').tap()
    p.locator('#tm-pomodoro').tap()
    comprobar([70])
    p.locator('#tm-pomodoro').tap()
    # El sistema ya mostró el aviso del descanso. No añadir otro al volver.
    ms = p.evaluate("""() => {
      const t = window.temp.estado();
      window.entregado = t.ini + t.pomo.desde + 25*60000;
      return window.entregado - Date.now();
    }""")
    p.clock.fast_forward(ms + 1200)
    sonido['comprobar'](p, 0, [])
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which('chromium'))
        try:
            probar_web(browser)
            probar_rutina(browser)
            for modo in ('triggers', 'android'):
                probar_programados(browser, modo)
            print('Cambios de fase, pausa, ampliación, silencio y fin en web y Android simulados')
        finally:
            browser.close()
