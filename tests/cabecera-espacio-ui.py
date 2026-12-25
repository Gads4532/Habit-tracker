"""Cabecera de la app con y sin una cuenta atrás de varias horas."""
from pathlib import Path
from shutil import which
from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
URL = 'https://app.test/?v=agenda'

# Medimos las áreas de toque completas, no solo el rectángulo de cada dibujo.
MEDIR = """h => {
    const fallos = [], caja = h.getBoundingClientRect();
    const visibles = [...h.querySelectorAll(
        '#ir-inicio,#title,#ag-salto,#ag-detalles,.date,#xp-chip,.g-streak,.g-rate,.g-ajustes,#temp-chip'
    )].filter(el => el.offsetWidth && el.offsetHeight);
    if (caja.left < -1 || caja.right > innerWidth + 1) fallos.push('Cabecera fuera de pantalla');
    const reloj = h.querySelector('#temp-chip');
    if (reloj?.offsetWidth && reloj.getBoundingClientRect().top < h.querySelector('.date').getBoundingClientRect().bottom - 1)
        fallos.push('La cuenta atrás debe ir debajo de la fecha');
    const nombre = el => el.id || el.className;
    for (const [i, el] of visibles.entries()) {
        const r = el.getBoundingClientRect();
        if (r.left < caja.left - 1 || r.right > caja.right + 1 || el.scrollWidth > el.clientWidth + 1)
            fallos.push(nombre(el) + ' desborda');
        for (const previo of visibles.slice(0,i)) {
            const p = previo.getBoundingClientRect();
            if (Math.min(r.right,p.right) - Math.max(r.left,p.left) > 1 &&
                Math.min(r.bottom,p.bottom) - Math.max(r.top,p.top) > 1)
                fallos.push(nombre(el) + ' tapa ' + nombre(previo));
        }
    }
    const centros = visibles.filter(el => el.matches('.g-ajustes,.g-streak')).map(el => {
        const r = el.getBoundingClientRect();
        if (r.width < 44 || r.height < 44) fallos.push(nombre(el) + ' mide menos de 44 px');
        return r.y + r.height / 2;
    });
    if (centros.length !== 5 || Math.max(...centros) - Math.min(...centros) > 1)
        fallos.push('Revisar la alineación de racha, búsqueda, finanzas, avisos y ajustes');
    return fallos;
}"""


def probar(browser, ancho):
    movil = ancho < 600
    p = browser.new_page(viewport={'width': ancho, 'height': 850}, timezone_id='America/Caracas',
                         is_mobile=movil, has_touch=movil, service_workers='block', reduced_motion='reduce')
    p.set_default_timeout(6000)
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url == URL else r.fulfill(json={}))
    p.clock.set_fixed_time('2026-12-10T12:00:00Z')
    p.goto(URL)
    p.evaluate("""() => {
      state.nombre = 'María Alejandra';
      Object.assign(state.enfoque.agendaHoy, {
        items:[{id:'a',t:'Estudio Persona y Organización con detalles adicionales de la jornada',
                tipo:'libre',min:180,h:'11:35'}],
        organizado:Date.now(), ocultos:['sueno:bajar']
      });
      save();
    }""")
    p.reload()

    def tocar(selector):
        boton = p.locator(selector)
        boton.tap() if movil else boton.click()

    def revisar(vista, activo):
        expect(p.locator('#view-' + vista)).to_be_visible()
        cabecera = p.locator('header.top')
        expect(cabecera.locator('#title')).to_be_visible()
        if vista == 'agenda':
            # La lista de hoy muestra la fecha en el selector del día, una sola vez.
            expect(cabecera.locator('#today')).to_be_hidden()
            expect(p.locator('.ag-simple .agd-hnav .paso')).to_be_visible()
            expect(p.locator('.ag-simple .agd-hnav .paso')).to_contain_text('10 dic')
        else:
            expect(cabecera.locator('#today')).to_be_visible()
        if activo:
            expect(cabecera.locator('#temp-chip .tc-l')).to_contain_text('3:00:00')
        else:
            expect(cabecera.locator('#temp-chip')).to_be_hidden()
        errores.extend(f'{vista} ({activo=}) {f}' for f in cabecera.evaluate(MEDIR))

    revisar('agenda', False)
    tocar('#ag-detalles')
    revisar('agenda', False)
    fecha = p.locator('.ag-simple .agd-hnav .paso')
    alto_fecha = fecha.bounding_box()['height']
    tocar('.ag-tablero [data-id="a"] [data-ag-play]')
    revisar('agenda', True)
    tocar('#ir-inicio')
    for vista in ['inicio', 'prioridades']:
        tocar(f'[data-tdn={vista}]')
        revisar(vista, True)
    tasa = p.locator('header.top .g-rate')
    racha = p.locator('header.top .g-streak')
    expect(tasa).to_be_hidden()
    expect(racha).to_have_text('0')
    p.evaluate("""() => {
      const dias = Array.from({length:101}, (_, i) => dayKey(addDays(new Date(), -i)));
      state.habits = [{ id:'leer', nombre:'Leer', modo:'check', meta:1, min:10,
                        dias:[0,1,2,3,4,5,6], horas:[], creado:dias.at(-1), beneficios:[], contras:[] }];
      state.log.leer = Object.fromEntries(dias.map(d => [d,'full']));
      save();
      render();
    }""")
    expect(tasa).to_be_visible()
    expect(tasa).to_contain_text('100%')
    expect(racha).to_have_text('101')
    revisar('prioridades', True)
    p.evaluate('window.temp.dejar()')
    revisar('prioridades', False)
    tocar('[data-tdn=inicio]')
    revisar('inicio', False)
    p.goto(URL)
    revisar('agenda', False)
    expect(racha).to_have_text('101')
    assert fecha.bounding_box()['height'] <= alto_fecha + 1, (ancho, 'La racha encoge la fecha de Agenda')
    p.close()
    assert not errores, (ancho, errores)
    print(ancho, 'cabecera, iconos y reloj en Agenda, Inicio y Prioridades', flush=True)


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which('chromium'))
        try:
            for ancho in [320, 390, 520, 768, 1280]:
                probar(browser, ancho)
        finally:
            browser.close()
