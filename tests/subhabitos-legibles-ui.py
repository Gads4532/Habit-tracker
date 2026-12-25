"""Nombres, detalles y horas en los pasos de una rutina desplegada en Agenda."""
from pathlib import Path
from shutil import which

from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
URL = 'https://app.test/?v=agenda'


def probar(browser, ancho):
    p = browser.new_page(viewport={'width': ancho, 'height': 844}, is_mobile=ancho < 600,
                         has_touch=ancho < 600, timezone_id='America/Caracas', service_workers='block')
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url == URL else r.fulfill(json={}))
    p.clock.set_fixed_time('2026-12-08T11:00:00Z')
    p.goto(URL)
    p.evaluate("""() => {
      const pasos = ['Preparar la mochila', 'Meditar durante cinco minutos',
        'Ponerme la ropa adecuada para la jornada',
        'Comprobar que todas las actividades de la jornada están planificadas antes de salir de casa'];
      state.habits = [{id:'r', rutina:true, nombre:'Rutina matutina'}, ...pasos.map((nombre,i) => ({
        id:'h'+i, nombre, padre:'r', orden:i, modo:'check', meta:1, dias:[0,1,2,3,4,5,6],
        horas:i ? [] : ['08:00'], creado:today(), beneficios:[], contras:[],
        lugar:'En el escritorio', minima:'Revisar el primer punto de la lista'
      }))];
      state.log.h0 = {[today()]:'full'};
      save();
    }""")
    p.reload()
    rutina = p.locator('#ag-tablero-hoy [data-rut="r"]')
    rutina.locator('.t[data-exp]').click()
    pasos = rutina.locator('.ag-sub')
    expect(pasos).to_have_count(4)
    expect(pasos.last.locator('.t')).to_contain_text('En el escritorio')
    expect(pasos.last.locator('.t')).to_contain_text('Revisar el primer punto de la lista')
    expect(pasos.locator('.hb-claves:visible, .duracion-nombre:visible, .ag-origen:visible')).to_have_count(0)
    expect(pasos.locator('.ag-mas-fila:visible')).to_have_count(4)
    expect(pasos.locator('.ag-play:visible')).to_have_count(3)
    # Comprueba tanto las horas fijas del paso hecho como los intervalos editables.
    expect(pasos.first.locator('.ag-hora-fija')).to_be_visible()
    expect(pasos.locator('.ag-hora-fila')).to_have_count(3)
    medidas = pasos.evaluate_all("""filas => filas.map(fila => {
      const t = fila.querySelector(':scope > .t');
      const hora = fila.querySelector('.ag-intervalo-corto, :scope > .ag-hora-fija');
      const texto = t.getBoundingClientRect(), tiempo = hora.getBoundingClientRect();
      const caja = fila.getBoundingClientRect();
      const partes = [...t.querySelectorAll('.hb-nombre, small, .hb-claves')];
      const caben = partes.every(el => {
        const rango = document.createRange();
        rango.selectNodeContents(el);
        const limite = el.getBoundingClientRect();
        return [...rango.getClientRects()].every(r => r.left >= texto.left - 1 &&
          r.right <= texto.right + 1 && r.bottom <= limite.bottom + 1);
      });
      return {id:fila.dataset.ref, ancho:texto.width, fila:caja.width, caben,
        horaDebajo:tiempo.top >= texto.bottom - 1,
        sinDesborde:[fila,t,hora].every(el => el.scrollWidth <= el.clientWidth + 1) &&
          caja.left >= 0 && caja.right <= innerWidth + 1 &&
          tiempo.left >= caja.left - 1 && tiempo.right <= caja.right + 1};
    })""")
    assert len(medidas) == 4
    for paso in medidas:
        assert paso['ancho'] >= max(130, paso['fila'] / 2), (ancho, paso)
        assert paso['caben'] and paso['horaDebajo'] and paso['sinDesborde'], (ancho, paso)
    for paso in pasos.all()[1:]:
        expect(paso.locator('.ag-hora-fila')).to_be_hidden()
        paso.locator('.ag-intervalo-corto').click()
        expect(paso.locator('.ag-hora-fila')).to_be_visible()
        expect(paso.locator('.ag-cerrar-hora')).to_be_visible()
        expect(paso.locator('.hb-claves:visible, .ag-quitar-hoy:visible, .ag-pomodoro:visible')).to_have_count(0)
        paso.locator('.ag-cerrar-hora').click()
        expect(paso.locator('.ag-hora-fila')).to_be_hidden()
        paso.locator('.ag-mas-fila').click()
        expect(paso.locator('.hb-claves').filter(has_text='Revisar el primer punto de la lista')).to_be_visible()
        assert paso.evaluate('el => el.scrollWidth <= el.clientWidth + 1')
        paso.locator('.ag-mas-fila').click()
    assert not errores, errores
    print(ancho, 'cuatro pasos legibles con hora aparte', medidas[-1]['ancho'], 'px', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which('chromium'))
        try:
            for ancho in [1280, 768, 390, 320]:
                probar(browser, ancho)
        finally:
            browser.close()
