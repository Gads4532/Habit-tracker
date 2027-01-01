"""Las listas identifican cada sesión por la materia y la ficha conserva su tema."""
from pathlib import Path
from shutil import which
from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
APP = 'https://app.test/?v='


def probar(browser, ancho, preparada):
    movil = ancho < 600
    p = browser.new_page(viewport={'width': ancho, 'height': 850}, is_mobile=movil,
                         has_touch=movil, timezone_id='America/Caracas', service_workers='block')
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url.startswith(APP) else r.fulfill(json={}))
    p.set_default_timeout(7000)
    p.add_init_script("localStorage.setItem('habit-solo-local','1')")
    p.clock.set_fixed_time('2026-09-10T07:00:00-04:00')
    p.goto(APP + 'estudio')
    ruta = p.evaluate("""preparada => {
        const {id} = est.crear({materiaNombre:'Álgebra',nombre:'Parcial de prueba',fecha:'2026-09-14',
            metaTipo:'ambas',metaEj:20,meta:{min:160},temas:[{t:'Matrices'}],
            config:{horaPref:'08:15',minDia:40,bloqueMin:40,vispera:'normal',repasos:false,ejDia:5}});
        const r = est.ruta(id);
        if (preparada) r.plan.forEach((b,i) => {
            b.ej = 5;
            b.preparada = {titulo:'Ecuaciones de primer grado',mod:Date.now(),curso:'algebra',
                claves:Array.from({length:5}, (_,j) => '7.1-'+(5*i+j+1)),min:40,cantidad:5};
        });
        save();
        if (preparada) {renderAll();est.abrir(id);}
        return id;
    }""", preparada)
    q = p.locator
    if preparada:
        q('#eu-medalla').click()
        q('#med-fin').click()
    p.clock.set_fixed_time('2026-09-11T08:20:00-04:00')
    p.goto(APP + 'estudio')
    tema = 'Ecuaciones de primer grado' if preparada else 'Matrices'

    def tocar(control):
        control.tap() if movil else control.click()

    def sin_tema(fila):
        expect(fila).to_be_visible()
        assert 'Álgebra' in fila.inner_text(), fila.inner_text()
        assert tema not in fila.inner_text(), fila.inner_text()
        assert 'Matrices' not in fila.inner_text(), fila.inner_text()
        ayudas = fila.evaluate("""el => [...el.querySelectorAll('[title],[aria-label]')]
            .flatMap(b => [b.title, b.getAttribute('aria-label')]).filter(Boolean)""")
        assert not any(tema in x or 'Matrices' in x for x in ayudas), ayudas

    hoy = q('#eu-hoy-b .eu-b')
    expect(hoy.locator('.t strong').first).to_have_text('Álgebra')
    sin_tema(hoy)
    sugerencia = p.evaluate('iniOpc.ahora()')
    assert sugerencia['t'] == 'Álgebra', sugerencia
    # La tarjeta tiene una segunda lista con los próximos bloques.
    proximos = q('.eu-card .er-l [data-er-b]:visible')
    expect(proximos.first).to_be_visible()
    for proximo in proximos.all():
        sin_tema(proximo)
    primero = proximos.first.locator('[data-er=ficha]')
    expect(primero.locator('.er-n')).to_have_text('Álgebra')
    tocar(primero)
    expect(q('#sheet-body h2').first).to_contain_text(tema)
    p.keyboard.press('Escape')
    expect(q('#sheet')).to_be_hidden()
    if preparada:
        tocar(q('.eu-card [data-sp-lista]'))
        fichas = q('#sheet-body [data-sp-ficha]')
        expect(fichas).to_have_text(['Álgebra'] * 4)
        sin_tema(q('#sheet-body'))
        tocar(fichas.first)
        expect(q('#sheet-body h2').first).to_contain_text(tema)
        p.keyboard.press('Escape')
        expect(q('#sheet')).to_be_hidden()
    tocar(q('#eu-acumulados summary'))
    acumulado = q('#eu-acumulados [data-eu-recuperar]')
    sin_tema(acumulado)
    expect(acumulado).to_contain_text('40 min')
    tocar(acumulado)
    expect(q('#sheet-body h2').first).to_contain_text(tema)
    p.goto(APP + 'agenda')
    if preparada:
        sesion = q('.ae-plan .ae-sesion')
        sin_tema(sesion)
        expect(sesion).to_contain_text('40 min')
    fila = q('.ag-it.ag-est')
    expect(fila.locator('.ag-tema .actividad-nombre')).to_have_text('Álgebra')
    sin_tema(fila)
    expect(fila.locator('.ag-jornada > strong')).to_have_text('2/4' if preparada else '1/4')
    tocar(q('[data-agc-vista=una]'))
    expect(q('#ag-una-t')).to_have_text('Álgebra')
    sin_tema(q('.ag-una'))
    tocar(q('[data-agc-vista=cal]'))
    bloque = q('.agc-s.agc-t-estudio')
    expect(bloque.locator('.agc-tt')).to_have_text('Álgebra')
    sin_tema(bloque)
    tocar(q('.agc-dia summary'))
    indice = q('.agc-dia .agc-t-estudio')
    sin_tema(indice)
    expect(indice).to_contain_text('8:15 AM')
    p.goto(APP + 'prioridades')
    prioridad = q('#pr-agenda [data-pd-fila^="estudio:"]')
    expect(prioridad.locator('b, .pd-titulo')).to_have_text('Álgebra')
    sin_tema(prioridad)
    tocar(prioridad)
    expect(q('#sheet-body')).to_contain_text(tema)
    if preparada:
        assert p.evaluate('id => est.ruta(id).plan[1].preparada.titulo', ruta) == tema
    assert not errores, errores
    print(ancho, 'Solo materia en Estudio, Agenda y Prioridades. Tema conservado en la ficha.', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw, pw.chromium.launch(executable_path=which('chromium')) as browser:
        for ancho, preparada in [(320, True), (390, False), (1280, True)]:
            probar(browser, ancho, preparada)
