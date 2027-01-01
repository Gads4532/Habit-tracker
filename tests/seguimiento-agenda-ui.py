"""Seguimiento de Agenda a 360 px con actividades ficticias y hora de Caracas."""
import re
from pathlib import Path
from shutil import which

from playwright.sync_api import expect, sync_playwright


ROOT = Path(__file__).resolve().parents[1]
HTML = (ROOT / 'index.html').read_bytes()
APP = 'https://app.test/?v=agenda'
DIA = '2026-12-11'
NOTA = 'Abrí las redes y dejé la lectura para después.'


def probar(browser):
    p = browser.new_page(viewport={'width': 360, 'height': 820}, has_touch=True,
                         is_mobile=True, timezone_id='America/Caracas', service_workers='block')
    p.set_default_timeout(10000)
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url == APP else r.fulfill(json={}))
    p.add_init_script("localStorage.setItem('habit-solo-local','1')")
    # 10:15 en Caracas. La primera acabó a las 10:00 y la segunda acaba a las 10:40.
    p.clock.set_fixed_time('2026-12-11T14:15:00Z')
    p.goto(APP)
    p.evaluate("""() => {
      Object.assign(state.enfoque.agendaHoy, {
        fecha:today(), organizado:Date.now(), ocultos:['sueno:bajar'], completa:false,
        items:[
          {id:'lectura', tipo:'libre', t:'Leer el capítulo', h:'09:40', min:20, hecho:false},
          {id:'repaso', tipo:'libre', t:'Repasar apuntes', h:'10:05', min:35, hecho:false}
        ]
      });
      save();
    }""")
    panel = p.locator('#view-agenda [data-seg-panel]')
    hoja = p.locator('#sheet-body')
    vencida = hoja.locator('[data-seg-abrir="lectura"]')
    actual = hoja.locator('[data-seg-abrir="repaso"]')
    opcion = hoja.locator('input[data-seg-on="lectura"]')

    def recargar():
        p.reload()
        expect(panel).to_be_visible()
        assert panel.evaluate('el => el.scrollWidth <= el.clientWidth + 1')

    def lista():
        panel.locator('[data-seg-lista]').tap()
        expect(actual).to_be_visible()

    def herramienta(tipo):
        boton = panel.locator(f'[data-seg-{tipo}]:visible')
        if not boton.count():
            lista()
            boton = hoja.locator(f'[data-seg-{tipo}]')
        boton.tap()

    def control():
        return p.evaluate("""() => {
          const e = state.enfoque;
          return {
            marcas:e.agendaHoy.items.filter(x=>['lectura','repaso'].includes(x.id))
              .map(x=>[x.id,!!x.hecho]).sort(),
            completa:!!e.agendaHoy.completa,
            xp:window.cons._t.xpTotal(), bruto:e.xp?.total || 0
          };
        }""")

    def registros():
        return p.evaluate("""() => Object.values(state.enfoque.seguimiento?.registros || {})
          .filter(x=>x.dia===today()).map(x=>[x.dia,x.estado,x.nota])""")

    recargar()
    inicial = control()
    assert inicial['marcas'] == [['lectura', False], ['repaso', False]]
    expect(p.locator('#ag-seguir')).to_be_visible()
    p.locator('#ag-seguir').tap()
    expect(vencida).to_be_visible()
    expect(vencida.locator('..')).to_contain_text(re.compile('Sin confirmar', re.I))
    expect(actual.locator('..')).to_contain_text(re.compile('en curso|ahora|en horario', re.I))
    assert not registros(), 'El reloj por sí solo no confirma ni atribuye evasiones.'

    vencida.tap()
    evite = hoja.locator('[data-seg-resp="evite"]')
    expect(evite).to_contain_text(re.compile('Lo evité', re.I))
    evite.tap()
    nota = hoja.locator('textarea#seg-nota')
    guardar = hoja.locator('#seg-ok')
    expect(nota).to_be_visible()
    if guardar.is_enabled():
        guardar.tap()
    expect(nota).to_be_visible()
    assert not registros(), 'Una respuesta sin la nota requerida no puede guardarse.'
    nota.fill(NOTA)
    guardar.tap()
    expect(actual).to_be_visible()
    assert registros() == [[DIA, 'evite', NOTA]]
    assert control() == inicial

    recargar()
    assert registros() == [[DIA, 'evite', NOTA]]
    herramienta('hist')
    expect(hoja).to_contain_text('Leer el capítulo')
    expect(hoja).to_contain_text(NOTA)
    hoja.locator('[data-seg-edit]').first.tap()
    hoja.locator('#seg-nota').fill('Corregí mi nota.')
    hoja.locator('#seg-ok').tap()
    expect(hoja).to_contain_text('Corregí mi nota.')
    assert registros() == [[DIA, 'evite', 'Corregí mi nota.']]

    # La elección se guarda al tocarla. Desactivar no borra el registro ni la actividad.
    recargar()
    herramienta('config')
    expect(opcion).to_be_checked()
    opcion.uncheck()
    recargar()
    lista()
    expect(vencida).to_be_hidden()
    assert registros() == [[DIA, 'evite', 'Corregí mi nota.']]
    assert control() == inicial
    recargar()
    herramienta('config')
    expect(opcion).not_to_be_checked()
    opcion.check()
    recargar()
    lista()
    expect(vencida).to_be_visible()
    assert registros() == [[DIA, 'evite', 'Corregí mi nota.']]

    # Confirmar que se está haciendo una actividad tampoco la marca hecha.
    actual.tap()
    hoja.locator('[data-seg-resp="curso"]').tap()
    hoja.locator('#seg-nota').fill('Estoy repasando el primer tema.')
    hoja.locator('#seg-ok').tap()
    expect(vencida).to_be_visible()
    recargar()
    assert sorted(x[1] for x in registros()) == ['curso', 'evite']
    assert control() == inicial
    assert not errores, errores
    print('360 px · seguimiento, nota, historial, selección y recarga sin cambios de XP', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which('chromium'))
        try:
            probar(browser)
        finally:
            browser.close()
