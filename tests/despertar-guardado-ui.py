"""Comprobar el despertar temprano al guardar o sincronizar, sin cuentas reales."""
from pathlib import Path
from shutil import which
from playwright.sync_api import expect, sync_playwright

HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
URL = 'https://app.test/?v=tareas'


def perfil(browser):
    ctx = browser.new_context(timezone_id='America/Caracas', service_workers='block')
    ctx.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
              if r.request.url == URL else r.fulfill(json={}))
    ctx.add_init_script("""if (!localStorage.getItem('habit-tracker-v1'))
        localStorage.setItem('habit-tracker-v1', JSON.stringify({
            enfoque: {sueno: {cierreOn:true, finJornada:'00:15', despertar:'06:20', mod:15}}
        }))""")
    ctx.clock.install(time='2026-12-14T09:00:00Z')
    return ctx


def sincronizacion(browser):
    with perfil(browser) as ctx:
        a, b = ctx.new_page(), ctx.new_page()
        for p in (a, b):
            p.goto(URL)
            expect(p.locator('#noche-si')).to_be_visible()
        a.locator('#noche-si').click()
        expect(b.locator('#noche-dialog')).to_be_hidden()
        expect(b.locator('#noche-aviso')).to_be_hidden()
        assert b.evaluate("""() => {
            save();
            const otra = {...state, cambiado: state.cambiado + 1, despertoEl:'2026-12-13'};
            return nocheActual() === null && state.despertoEl === '2026-12-14' &&
                mergeStates(otra, state).despertoEl === state.despertoEl &&
                mergeStates(state, otra).despertoEl === state.despertoEl;
        }""")
        a.reload()
        expect(a.locator('#noche-aviso')).to_be_hidden()
        ctx.clock.fast_forward(a.evaluate("Date.parse('2026-12-15T04:15:01Z') - Date.now()"))
        expect(b.locator('#noche-motivo')).to_be_visible()
        print('Dos pestañas, sincronización de la misma cuenta y cierre a las 12:15 a. m.')


def seguir_de_noche(browser):
    with perfil(browser) as ctx:
        p = ctx.new_page()
        p.goto(URL)
        p.locator('#noche-justificar').click()
        p.locator('#noche-motivo').fill('Terminar la lectura')
        p.locator('#noche-frase').fill('Soy responsable con mi tiempo')
        p.locator('#noche-dialog .primary').click()
        p.reload()
        expect(p.locator('#noche-dialog')).to_be_hidden()
        assert p.evaluate("!state.despertoEl && state.permisoNocturno.dia === nocheActual().dia")
        ctx.clock.fast_forward(p.evaluate("Date.parse('2026-12-14T10:20:01Z') - Date.now()"))
        expect(p.locator('#noche-aviso')).to_be_hidden()
        assert p.evaluate('nocheActual() === null')
        print('Justificación voluntaria y fin automático del cierre a las 6:20 a. m.')


def guardar(browser, calendario):
    with perfil(browser) as ctx:
        p = ctx.new_page()
        preguntas = []

        def responder(d):
            preguntas.append((d.type, d.message))
            d.accept() if d.type == 'confirm' else d.dismiss()

        p.on('dialog', responder)
        p.goto(URL)
        p.locator('#noche-no').click()
        if calendario:
            assert p.evaluate("""async () => {
                gCalFetch = async (_, opciones) => JSON.parse(opciones.body);
                const evento = await gCalCrear({titulo:'Práctica', fecha:'2026-12-14',
                    hora_inicio:'05:20', hora_fin:'05:45'});
                return evento.summary === 'Práctica';
            }""")
        else:
            p.locator('#tadd-input').fill('Leer el capítulo hoy')
            p.locator('#tadd-input').press('Enter')
            expect(p.locator('.ttitle').filter(has_text='Leer el capítulo')).to_have_count(1)
        assert len(preguntas) == 1 and preguntas[0][0] == 'confirm' and '¿Ya despertaste?' in preguntas[0][1], preguntas
        p.reload()
        expect(p.locator('#noche-aviso')).to_be_hidden()
        assert p.evaluate("""nocheActual() === null && !state.permisoNocturno &&
            !Object.keys(state.altasNocturnas || {}).length && state.despertoEl === '2026-12-14'""")
        print('Calendario simulado' if calendario else 'Tarea desde el teclado', 'sin registros tardíos')


if __name__ == '__main__':
    with sync_playwright() as pw:
        with pw.chromium.launch(executable_path=which('chromium')) as browser:
            sincronizacion(browser)
            seguir_de_noche(browser)
            guardar(browser, False)
            guardar(browser, True)
