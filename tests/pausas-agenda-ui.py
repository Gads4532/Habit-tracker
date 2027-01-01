"""Quitar de la agenda por días de la semana, un plazo o de forma indefinida."""
from pathlib import Path
from shutil import which

from playwright.sync_api import expect, sync_playwright


URL = 'https://app.test/?v=agenda'
HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()


def probar(browser, ancho):
    movil = ancho < 600
    p = browser.new_page(viewport={'width': ancho, 'height': 780}, is_mobile=movil,
                         has_touch=movil, timezone_id='America/Caracas', service_workers='block')
    errores = []
    p.set_default_timeout(6000)
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url == URL else r.fulfill(json={}))
    p.clock.install(time='2026-12-14T11:00:00Z')  # Lunes, 7:00 AM en Caracas
    p.goto(URL)
    p.evaluate("""() => {
      state.habits = [{id:'r', rutina:true, nombre:'Antes de salir'},
        ...['Preparar mochila','Llenar botella','Revisar llaves','Caminar','Leer'].map((nombre,i) => ({
          id:'h'+i, nombre, padre:i<3 ? 'r' : '', orden:i, modo:'check', meta:1, min:5,
          dias:[0,1,2,3,4,5,6], horas:[['08:00','08:05','08:10','09:00','10:00'][i]],
          creado:today(), beneficios:[], contras:[]
        }))];
      const e = state.enfoque;
      e.agendaHoy.organizado = Date.now();
      e.agendaHoy.ocultos = ['sueno:bajar'];
      const miercoles = '2026-12-16';
      e.agendaPlanes[miercoles] = {fecha:miercoles, organizado:Date.now(), items:[
        {id:'paseo', tipo:'habito', ref:'h3', t:'Caminar', h:'16:20', horaHoy:1, min:5}]};
      save();
    }""")
    p.reload()
    p.locator('#ag-detalles').click()
    lista = p.locator('#ag-tablero-hoy')
    rutina = lista.locator('[data-rut="r"]')
    paso = rutina.locator('.ag-sub[data-ref=h1]')
    caminar = lista.locator('.ag-it').filter(has_text='Caminar')
    leer = lista.locator('.ag-it').filter(has_text='Leer')
    periodo = p.locator('#ag-quitar-periodo')
    deshacer = p.locator('#toast button').filter(has_text='Deshacer')

    def pulsar(el):
        el.tap() if movil else el.click()

    def quitar(fila, alcance):
        controles = fila.locator(':scope > .ag-fila-controles, :scope > .ag-paso-acciones')
        if not controles.locator('.ag-quitar-hoy').is_visible():
            pulsar(controles.locator('.ag-mas-fila'))
        pulsar(controles.locator('.ag-quitar-hoy'))
        expect(periodo).to_be_visible()
        expect(periodo.locator('[name=alcance][value=dia]')).to_be_checked()
        opcion = periodo.locator(f'[name=alcance][value="{alcance}"]')
        pulsar(opcion)
        expect(opcion).to_be_checked()
        if alcance == 'semana':
            for i in range(7):
                dia = periodo.locator(f'[name=dias][value="{i}"]')
                if dia.is_checked() != (i in (0, 2)):
                    pulsar(dia)
        elif alcance == 'cantidad':
            periodo.locator('[name=cantidad]').fill('3')
        assert periodo.evaluate('el => el.scrollWidth <= el.clientWidth + 1')
        pulsar(periodo.locator('[type=submit]'))
        expect(periodo).to_be_hidden()
        expect(fila).to_have_count(0)
        expect(leer).to_be_visible()

    def comprobar_futuro(fecha, ocultos=()):
        refs = p.evaluate("""d => agm.filas(d).filter(x=>x.tipo==='habito').map(x=>x.ref).sort()""", fecha)
        assert refs == [f'h{i}' for i in range(5) if i not in ocultos], (ancho, fecha, refs)

    def reactivar():
        acceso = p.locator('[data-ag-pausas]')
        if not acceso.is_visible():
            pulsar(p.locator('.ag-menu summary'))
        pulsar(acceso)
        gestion = p.locator('#ag-pausas')
        expect(gestion).to_be_visible()
        assert gestion.evaluate('el => el.scrollWidth <= el.clientWidth + 1')
        pulsar(gestion.locator('[data-ag-restaurar]'))
        p.reload()
        expect(leer).to_be_visible()

    # Los lunes y miércoles se omiten cada semana, incluso si ya había un plan.
    comprobar_futuro('2026-12-16')
    quitar(caminar, 'semana')
    p.reload()
    expect(leer).to_be_visible()
    expect(caminar).to_have_count(0)
    comprobar_futuro('2026-12-15')
    comprobar_futuro('2026-12-16', [3])
    comprobar_futuro('2026-12-20')
    comprobar_futuro('2026-12-21', [3])
    comprobar_futuro('2026-12-22')
    comprobar_futuro('2026-12-23', [3])
    reactivar()
    expect(caminar).to_be_visible()
    comprobar_futuro('2026-12-16')
    assert p.evaluate("agm.filas('2026-12-16').find(x=>x.ref==='h3').h") == '16:20'

    # Tres días incluyen hoy. Deshacer restaura todos los pasos inmediatamente.
    quitar(rutina, 'cantidad')
    pulsar(deshacer)
    expect(rutina).to_be_visible()
    comprobar_futuro('2026-12-15')
    quitar(rutina, 'cantidad')
    p.reload()
    expect(caminar).to_be_visible()
    expect(rutina).to_have_count(0)
    comprobar_futuro('2026-12-15', [0, 1, 2])
    comprobar_futuro('2026-12-16', [0, 1, 2])
    comprobar_futuro('2026-12-17')
    pulsar(p.locator('[data-agd="1"]').first)
    expect(p.locator('.agd-fut')).to_contain_text('Caminar')
    expect(p.locator('.agd-fut')).not_to_contain_text('Antes de salir')
    pulsar(p.locator('[data-agd="0"]').first)
    reactivar()
    expect(rutina).to_be_visible()
    comprobar_futuro('2026-12-15')

    # Pausar indefinidamente un paso conserva los demás y el hábito de origen.
    pulsar(rutina.locator(':scope > .t'))
    quitar(paso, 'siempre')
    p.reload()
    pulsar(rutina.locator(':scope > .t'))
    expect(rutina.locator('.ag-sub')).to_have_count(2)
    expect(paso).to_have_count(0)
    comprobar_futuro('2026-12-15', [1])
    comprobar_futuro('2027-01-15', [1])
    reactivar()
    pulsar(rutina.locator(':scope > .t'))
    expect(paso).to_be_visible()
    expect(rutina.locator('.ag-sub')).to_have_count(3)
    comprobar_futuro('2027-01-15')
    assert p.evaluate("""state.habits.length===6 && state.habits.every(h =>
        !h.archivado && !state.log[h.id]?.[today()] && (h.rutina || h.dias.length===7))""")
    # El miércoles ya tenía plan confirmado. Al convertirse en Hoy también debe
    # respetar el plazo y al día siguiente el hábito reaparece automáticamente.
    quitar(caminar, 'cantidad')
    for fecha in ['2026-12-15', '2026-12-16', '2026-12-17']:
        p.clock.set_system_time(fecha + 'T11:00:00Z')
        p.reload()
        expect(leer).to_be_visible()
        assert p.evaluate('today()') == fecha
        if fecha == '2026-12-17':
            expect(caminar).to_be_visible()
        else:
            expect(caminar).to_have_count(0)
    assert not errores, errores
    print(ancho, 'pausas semanales, plazo inclusivo, indefinidas, reactivación y deshacer', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw, pw.chromium.launch(executable_path=which('chromium')) as browser:
        for ancho in [320, 1280]:
            probar(browser, ancho)
