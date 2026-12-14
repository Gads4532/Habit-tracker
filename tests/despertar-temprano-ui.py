"""Desde las 4 a. m. se puede iniciar el día sin justificar ni cambiar el horario."""
from pathlib import Path
from shutil import which
from playwright.sync_api import expect, sync_playwright

HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
URL = 'https://app.test/?v='
PERFIL = """if (!localStorage.getItem('habit-tracker-v1')) {
  localStorage.setItem('habit-tracker-v1', JSON.stringify({
    enfoque: {
      sueno: {cierreOn:true, finJornada:'22:00', despertar:'06:20', mod:15},
      agendaHoy: {fecha:'2026-12-14', organizado:Date.now(), ocultos:['sueno:bajar'],
                  items:[{id:'sola', t:'Preparar materiales', tipo:'libre', min:4, h:'05:15'}]}
    }
  }));
}"""


def probar(browser, ancho, inicio):
    movil = ancho < 600
    p = browser.new_page(timezone_id='America/Caracas', viewport={'width': ancho, 'height': 820},
                         is_mobile=movil, has_touch=movil, service_workers='block', reduced_motion='reduce')
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.on('dialog', lambda d: (errores.append(d.message), d.dismiss()))
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url.startswith(URL) else r.fulfill(json={}))
    p.add_init_script(PERFIL)
    p.clock.install(time='2026-12-14T09:00:00Z' if inicio == '05:00' else '2026-12-14T07:59:00Z')
    p.goto(URL + 'agenda')
    modal = p.locator('#noche-dialog')
    aviso = p.locator('#noche-aviso')
    motivo = p.locator('#noche-motivo')
    pregunta = modal.get_by_role('heading', name='¿Ya despertaste?', exact=True)

    def pulsar(boton):
        boton.tap() if movil else boton.click()

    def comprobar_despierto():
        expect(modal).to_be_hidden()
        expect(aviso).to_be_hidden()
        assert p.evaluate("""!state.permisoNocturno && !Object.keys(state.altasNocturnas || {}).length &&
            state.enfoque.sueno.cierreOn && state.enfoque.sueno.despertar === '06:20' &&
            state.enfoque.sueno.finJornada === '22:00'""")

    if inicio != '05:00':
        expect(motivo).to_be_visible()
        p.clock.pause_at('2026-12-14T07:59:59Z')
        expect(pregunta).to_be_hidden()
        if inicio == '03:59 cancelado':
            pulsar(modal.get_by_role('button', name='Cancelar'))
            expect(modal).to_be_hidden()
        p.clock.fast_forward(1000)

    expect(pregunta).to_be_visible()
    expect(motivo).to_be_hidden()
    pulsar(modal.get_by_role('button', name='Todavía no'))
    expect(modal).to_be_hidden()
    confirmar = aviso.get_by_role('button', name='Sí, ya desperté')
    expect(confirmar).to_be_visible()
    if inicio == '05:00':
        # Aplazar mantiene el cierre. La acción pendiente debe ejecutarse una sola vez.
        boton = p.locator('.ag-tablero [data-id="sola"] [data-ag-play]')
        p.evaluate("""() => {
          window.inicios = 0;
          document.addEventListener('click', e => {
            if (e.composedPath().some(el => el.dataset?.agPlay === 'sola')) window.inicios++;
          }, true);
        }""")
        pulsar(boton)
        expect(pregunta).to_be_visible()
        assert p.evaluate('window.temp.estado() === null && window.inicios === 0')
        pulsar(modal.get_by_role('button', name='Sí, ya desperté'))
        expect(p.locator('#temp-chip')).to_be_visible()
        assert p.evaluate("window.inicios === 1 && window.temp.estado().id === 'sola' && !window.temp.estado().pausa")
        p.evaluate('window.temp.dejar()')
    else:
        pulsar(confirmar)

    comprobar_despierto()
    p.reload()
    comprobar_despierto()
    p.goto(URL + 'tareas')
    p.locator('#tadd-input').fill('Revisar el borrador hoy')
    p.locator('#tadd-input').press('Enter')
    p.reload()
    expect(p.locator('.ttitle').filter(has_text='Revisar el borrador')).to_have_count(1)
    comprobar_despierto()

    # La confirmación de la mañana no abre la noche siguiente.
    p.clock.fast_forward(p.evaluate("Date.parse('2026-12-15T02:00:01Z') - Date.now()"))
    expect(motivo).to_be_visible()
    expect(pregunta).to_be_hidden()
    p.clock.fast_forward(6 * 3600000)
    expect(pregunta).to_be_visible()
    expect(motivo).to_be_hidden()
    assert not errores, errores
    p.close()
    print(f'{inicio} · {ancho}px · despertar, recarga y siguiente cierre verificados', flush=True)


if __name__ == '__main__':
    with sync_playwright() as pw:
        with pw.chromium.launch(executable_path=which('chromium')) as browser:
            probar(browser, 320, '03:59 abierto')
            probar(browser, 1280, '03:59 cancelado')
            probar(browser, 390, '05:00')
