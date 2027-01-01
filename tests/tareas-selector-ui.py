"""El selector mantiene la primera tarea a la vista incluso con muchas listas."""
from pathlib import Path
from shutil import which

from playwright.sync_api import expect, sync_playwright


APP = 'https://app.test/?v=tareas'
HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()


def probar(browser, ancho):
    p = browser.new_page(viewport={'width': ancho, 'height': 780}, is_mobile=ancho < 600,
                         has_touch=ancho < 600, service_workers='block', reduced_motion='reduce')
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url == APP else r.fulfill(json={}))
    p.clock.set_fixed_time('2026-12-14T15:00:00Z')
    p.goto(APP)
    p.evaluate("""() => {
      const T = state.tareas;
      T.listas = Array.from({length:16}, (_,i) => ({
        id:'grupo-'+i, nombre:'Grupo '+(i+1)+' de investigación y revisión de proyectos del semestre'
      }));
      T.activa = T.listas[0].id;
      T.items = T.listas.map((l,i) => ({
        id:'pendiente-'+i, lista:l.id, titulo:'Revisar el informe '+(i+1),
        hecha:false, creado:Date.now()-1000, fecha:today(), cat:'estudio'
      }));
      save();
    }""")
    p.reload()
    panel = p.locator('#view-tareas')
    selector = panel.locator('#t-lista-activa')
    entrada = panel.locator('#tadd-input')
    titulos = panel.locator('.ttitle')

    def sin_desborde():
        assert panel.evaluate("""el => document.documentElement.scrollWidth <= innerWidth+1 &&
          [el,el.querySelector('#t-filtros'),el.querySelector('#t-filas')].every(
            caja=>caja.scrollWidth<=caja.clientWidth+1)"""), ancho

    expect(selector.locator('option')).to_have_count(16)
    expect(selector).to_have_value('grupo-0')
    expect(titulos).to_have_count(1)
    expect(titulos.first).to_contain_text('Revisar el informe 1')
    expect(entrada).to_be_in_viewport(ratio=0.99)
    expect(titulos.first).to_be_in_viewport(ratio=0.99)
    assert p.evaluate('window.scrollY') == 0
    sin_desborde()

    selector.select_option('grupo-15')
    expect(titulos).to_have_count(1)
    expect(titulos.first).to_contain_text('Revisar el informe 16')
    nombre = 'Preparar el índice'
    entrada.fill(nombre)
    panel.get_by_role('button', name='Guardar tarea', exact=True).click()
    nueva = titulos.filter(has_text=nombre)
    expect(nueva).to_be_visible()
    selector.select_option('grupo-0')
    expect(nueva).to_have_count(0)
    selector.select_option('grupo-15')
    expect(nueva).to_be_visible()
    p.reload()
    expect(selector).to_have_value('grupo-15')
    expect(nueva).to_be_visible()
    expect(titulos).to_have_count(2)
    sin_desborde()

    for modo, total in [('Todas',17), ('Por categoría',17), ('Por lista',2)]:
        panel.get_by_role('tab', name=modo).click()
        expect(titulos).to_have_count(total)
        expect(nueva).to_be_visible()
        sin_desborde()
    expect(selector).to_have_value('grupo-15')
    print(ancho, 'selector, alta, recarga y cambio de vista sin desbordes', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw, pw.chromium.launch(executable_path=which('chromium')) as browser:
        for ancho in [320, 390, 1280]:
            probar(browser, ancho)
