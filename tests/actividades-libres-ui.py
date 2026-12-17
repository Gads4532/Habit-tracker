"""Lista reutilizable de Agenda → Hoy con marcas por fecha, independiente del plan."""
from pathlib import Path
from shutil import which
from playwright.sync_api import expect, sync_playwright

HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
URL = 'https://app.test/?v=agenda'
NOMBRE = 'Tiempos con vulnerabilidad de improductividad'
PERFIL = """if (!localStorage.getItem('habit-tracker-v1')) {
    localStorage.setItem('habit-tracker-v1', JSON.stringify({enfoque: {
        agendaHoy: {fecha:'2026-12-14', organizado:Date.now(), ocultos:['sueno:bajar'],
            items:[{id:'plan', t:'Preparar materiales', tipo:'libre', h:'16:00', min:20}]}
    }}));
}"""


def probar(browser, ancho):
    movil = ancho < 600
    p = browser.new_page(viewport={'width': ancho, 'height': 820}, timezone_id='America/Caracas',
                         is_mobile=movil, has_touch=movil, service_workers='block', reduced_motion='reduce')
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url == URL else r.fulfill(json={}))
    p.add_init_script(PERFIL)
    p.clock.install(time='2026-12-14T15:00:00Z')
    p.goto(URL)
    p.locator('#ag-detalles').click()
    lista = p.locator('#ag-libres')
    abrir = lista.locator('#ag-libres-abrir')
    cuenta = lista.locator('#ag-libres-cuenta')
    titulo = lista.locator('#ag-libre-titulo')
    minutos = lista.locator('#ag-libre-min')
    guardar = lista.locator('#ag-libre-guardar')
    filas = lista.locator('[data-libre-fila]')
    progreso = p.locator('.ag-cuenta-hoy')

    def pulsar(boton):
        boton.tap() if movil else boton.click()

    def comprobar_ancho():
        assert lista.evaluate("""el => {
            const caja = el.getBoundingClientRect();
            return caja.left >= -1 && caja.right <= innerWidth + 1 && el.scrollWidth <= el.clientWidth + 1;
        }"""), ancho

    def desplegar():
        expect(abrir).to_contain_text(NOMBRE)
        expect(abrir).to_have_attribute('aria-expanded', 'false')
        comprobar_ancho()
        pulsar(abrir)
        expect(abrir).to_have_attribute('aria-expanded', 'true')
        expect(titulo).to_be_visible()
        comprobar_ancho()

    desplegar()
    expect(progreso).to_have_text('0/1')
    expect(progreso).to_have_attribute('aria-label', '0 de 1 hechas')
    largo = 'Revisar el documento <b>Notas</b> y ordenar los apuntes de la semana'
    titulo.fill(largo)
    minutos.fill('10')
    pulsar(guardar)
    expect(filas).to_contain_text(largo)
    comprobar_ancho()
    titulo.fill('Leer un artículo')
    pulsar(filas.locator('[data-libre-editar]'))
    expect(titulo).to_have_value(largo)
    expect(minutos).to_have_value('10')
    titulo.fill('Ordenar apuntes')
    minutos.fill('5')
    pulsar(guardar)
    expect(filas).to_have_count(1)
    apuntes = filas.filter(has_text='Ordenar apuntes')
    expect(apuntes).to_contain_text('5 min')

    # Otra actividad sin duración, sin tocar las obligaciones ni su contador.
    expect(titulo).to_have_value('Leer un artículo')
    expect(minutos).to_have_value('')
    pulsar(guardar)
    expect(cuenta).to_have_text('0/2')
    filtro = lista.locator('#ag-libres-filtro select')
    filtro.select_option('5')
    expect(filas).to_have_count(1)
    casilla = apuntes.get_by_role('checkbox')
    pulsar(casilla)
    expect(cuenta).to_have_text('1/2')
    filtro.select_option('0')
    expect(filas).to_have_count(2)
    pulsar(casilla)
    expect(casilla).not_to_be_checked()
    expect(cuenta).to_have_text('0/2')
    pulsar(casilla)
    p.reload()
    desplegar()
    expect(casilla).to_be_checked()
    expect(cuenta).to_have_text('1/2')
    expect(progreso).to_have_text('0/1')
    expect(progreso).to_have_attribute('aria-label', '0 de 1 hechas')
    comprobar_ancho()

    p.clock.fast_forward(24 * 3600000)
    p.reload()
    desplegar()
    expect(cuenta).to_have_text('0/2')
    expect(casilla).not_to_be_checked()
    pulsar(apuntes.locator('[data-libre-editar]'))
    pulsar(lista.locator('#ag-libre-borrar'))
    expect(filas).to_have_count(1)
    p.reload()
    desplegar()
    expect(cuenta).to_have_text('0/1')
    expect(filas).to_have_text('Leer un artículo')
    assert not errores, errores
    p.close()
    print(f'{ancho}px · edición, borrador, filtro, marcas, recarga, cambio de día y borrado', flush=True)


def integracion(browser):
    p = browser.new_page(viewport={'width': 390, 'height': 820}, timezone_id='America/Caracas',
                         is_mobile=True, has_touch=True, service_workers='block', reduced_motion='reduce')
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.on('dialog', lambda d: (errores.append(d.message), d.dismiss()))
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url == URL else r.fulfill(json={}))
    p.add_init_script("""localStorage.setItem('habit-tracker-v1', JSON.stringify({
        enfoque:{sueno:{cierreOn:true, finJornada:'22:00', despertar:'06:20', mod:15},
                 alternativas:['Revisar el correo']}
    }))""")
    p.clock.install(time='2026-12-14T09:00:00Z')
    p.goto(URL)
    p.locator('#noche-no').tap()
    p.locator('#ag-detalles').tap()
    p.locator('#ag-libres-abrir').tap()
    titulo = p.locator('#ag-libre-titulo')
    titulo.fill('Mi borrador')
    p.locator('[data-libre-idea]').tap()
    expect(p.locator('#noche-si')).to_be_visible()
    expect(p.locator('[data-libre-fila]')).to_have_count(0)
    p.locator('#noche-si').tap()
    expect(p.locator('[data-libre-fila]')).to_have_text('Revisar el correo')
    expect(titulo).to_have_value('Mi borrador')
    p.locator('[aria-controls=ag-util-metas]').tap()
    expect(p.locator('#ag-libres')).to_be_hidden()
    p.locator('[data-ag-hoy]').tap()
    p.locator('.ag-elegir-vista summary').tap()
    for vista in ('cal', 'una', 'lista'):
        p.locator('[data-agc-vista=' + vista + ']').tap()
        expect(titulo).to_have_value('Mi borrador')
        expect(p.locator('#ag-libres')).to_have_count(1)
    p.locator('[data-libre-check]').tap()
    expect(p.locator('#ag-libres-cuenta')).to_have_text('1/1')
    assert p.evaluate("""() => {
        const [actividad] = state.enfoque.actividadesLibres;
        const copia = structuredClone(state);
        const otra = copia.enfoque.actividadesLibres[0];
        otra.t = 'Correo revisado';
        otra.mod++;
        otra.hechos = {'2026-12-13': 9};
        const combinar = () => mergeStates(structuredClone(state), structuredClone(copia)).enfoque.actividadesLibres;
        const [mezcla] = combinar();
        if (mezcla.t !== otra.t || !mezcla.hechos['2026-12-14'] || !mezcla.hechos['2026-12-13']) return false;
        otra.hechos['2026-12-14'] = -actividad.hechos['2026-12-14'] - 1;
        if (combinar()[0].hechos['2026-12-14'] >= 0) return false;
        copia.borrados.push(actividad.id);
        return !combinar().length && !Object.keys(state.altasNocturnas || {}).length;
    }""")
    assert not errores, errores
    p.close()
    print('Ideas, cierre, vistas, borrador y sincronización de ediciones, marcas y borrados', flush=True)


if __name__ == '__main__':
    with sync_playwright() as pw:
        with pw.chromium.launch(executable_path=which('chromium')) as browser:
            for ancho in (320, 1280):
                probar(browser, ancho)
            integracion(browser)
