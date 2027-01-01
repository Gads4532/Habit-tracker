"""Crear desde Agenda, Rápido y Calendario. Perfil de prueba sin red."""
from pathlib import Path
from shutil import which
from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
URL = 'https://app.test/?v=agenda'


def probar(browser, ancho):
    p = browser.new_page(viewport={'width': ancho, 'height': 850}, timezone_id='America/Caracas',
                         is_mobile=ancho < 600, has_touch=ancho < 600, service_workers='block')
    p.set_default_timeout(6500)
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.add_init_script("localStorage.setItem('habit-solo-local','1')")
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url == URL else r.fulfill(json={}))
    p.clock.set_fixed_time('2026-12-05T08:30:00-04:00')
    p.goto(URL)
    p.evaluate("""() => {
        state.enfoque.horaPredeterminada='10:00';
        state.habits=[];
        Object.assign(state.enfoque.agendaHoy,{organizado:Date.now(),ocultos:['sueno:bajar'],
            items:[{id:'prev',t:'Reserva',tipo:'libre',min:45,h:'10:00'}]});
        save();renderAll();
    }""")
    p.reload()
    q = p.locator
    q('#ag-detalles').click()
    q('#ag-add').click()
    q('#aa-nueva > summary').click()
    expect(q('#aa-nueva')).to_contain_text('Automática desde las 10')
    q('#at-n').fill('Revisar el borrador')
    q('#aa-crear').click()
    expect(q('#sheet')).to_be_hidden()
    q('#ag-add').click()
    q('#aa-tipos').select_option('estudio')
    q('#ae-t').fill('Repasar derivadas')
    q('#ae-ok').click()
    expect(q('#sheet')).to_be_hidden()
    q('.ag-menu summary').click()
    q('#ag-anadir-rapido').click()
    q('#qa-in').fill('Comprar el cuaderno')
    q('[data-qc=tipo]').click()
    q('[data-qa-elegir=tarea]').click()
    expect(q('[data-qc=hora]')).to_contain_text('Automática desde las 10')
    q('#qa-ok').click()
    expect(q('#ag-confirmar-hora')).not_to_be_visible()
    expect(q('#sheet')).to_be_hidden()
    p.evaluate("cdApi.agregar()")
    q('[data-cda-k=libre]').click()
    q('#cda-t').fill('Ordenar mis apuntes')
    q('#cda-sin').click()
    q('#cda-ok').click()
    expect(q('#sheet')).to_be_hidden()
    p.reload()
    filas = p.evaluate("""state.enfoque.agendaHoy.items.filter(x=>['Reserva','Revisar el borrador',
        'Repasar derivadas','Comprar el cuaderno','Ordenar mis apuntes'].includes(x.t))
        .map(x=>[x.h,x.min,x.t]).sort()""")
    assert len(filas) == 5 and filas[0] == ['10:00', 45, 'Reserva'], filas
    fin = 600
    for hora, minutos, nombre in filas:
        hh, mm = map(int, hora.split(':'))
        assert hh*60 + mm >= fin, (nombre, filas)
        fin = hh*60 + mm + minutos
    p.clock.set_fixed_time('2026-12-05T23:59:00-04:00')
    if not q('#ag-add').is_visible():
        q('#ag-detalles').click()
    q('#ag-add').click()
    q('#aa-tipos').select_option('libre')
    q('#al-n').fill('Revisar el día')
    q('#aa-ok').click()
    expect(q('#al-err')).to_contain_text('No queda hueco')
    expect(q('#al-h')).to_be_focused()
    assert not p.evaluate("state.enfoque.agendaHoy.items.some(x=>x.t==='Revisar el día')")
    assert not errores, errores
    print(ancho, 'Hora automática en altas y reserva previa conservada', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw, pw.chromium.launch(executable_path=which('chromium')) as browser:
        for ancho in [390, 1280]:
            probar(browser, ancho)
