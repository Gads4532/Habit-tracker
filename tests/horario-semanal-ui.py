"""Horarios de una rutina por día de semana y excepciones de fecha en Agenda."""
from pathlib import Path
from shutil import which

from playwright.sync_api import expect, sync_playwright


URL = 'https://app.test/?v=agenda'
HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
DIAS = ['lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábado', 'domingo']


def probar(browser, ancho):
    movil = ancho < 600
    p = browser.new_page(viewport={'width': ancho, 'height': 844}, is_mobile=movil,
                         has_touch=movil, timezone_id='America/Caracas', service_workers='block')
    p.set_default_timeout(10000)
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url == URL else r.fulfill(json={}))
    p.clock.set_fixed_time('2026-12-14T10:00:00Z')  # Lunes a las seis.
    p.goto(URL)
    p.evaluate("""() => {
      const paso = (id, nombre, orden, min, dias, horas) => ({
        id, nombre, orden, min, dias, horas, padre:'r', modo:'check', meta:1,
        creado:today(), beneficios:[], contras:[]
      });
      state.habits = [
        {id:'r', rutina:true, nombre:'Rutina matutina'},
        paso('a','Leer',0,10,[0,1,2],['07:00']),
        paso('b','Estirar',1,5,[0,1,2],[]),
        paso('c','Respirar',2,5,[1],[])
      ];
      const a = state.enfoque.agendaHoy;
      a.items = []; a.organizado = Date.now(); a.ocultos = ['sueno:bajar'];
      save();
    }""")
    p.reload()
    p.locator('#ag-detalles').click()
    editor = p.locator('#rut-dia-form')
    semana = p.locator('#rut-semana')
    bloque = p.locator('.ag-tablero [data-rut="r"] .ag-fila-controles [data-horario]').first

    def pulsar(el):
        el.tap() if movil else el.click()

    def abrir_rutina():
        pulsar(p.get_by_role('button', name='Editar horas', exact=True))
        pulsar(p.locator('#ag-panel-horas .rut-dia-lista [data-rutina-editar="r"]'))
        expect(editor).to_be_visible()

    def abrir_semana():
        abrir_rutina()
        pulsar(editor.get_by_role('button', name='Por día de la semana'))
        expect(semana).to_be_visible()

    def fila(i):
        return semana.locator(f'[data-semana-dia="{i}"]')

    def comprobar_horas(el, inicio, fin):
        expect(el.locator('[name=inicio]')).to_have_value(inicio)
        expect(el.locator('[name=fin]')).to_have_value(fin)

    def guardar():
        pulsar(semana.locator('#rut-semana-guardar'))
        expect(semana).to_be_hidden()
        p.reload()

    def comprobar_pasos(fecha, esperados):
        agenda, calendario = p.evaluate("""d => {
          const filas = d === today() ? state.enfoque.agendaHoy.items : agm.filas(d);
          const pasos = filas.filter(x => x.tipo === 'habito').map(x => [x.t,x.h,x.min]);
          const eventos = cdApi.armar(d).E.filter(x => x.tk === 'habito').map(x => [x.t,x.h,x.min]);
          return [pasos, eventos];
        }""", fecha)
        assert sorted(agenda) == sorted(esperados), (fecha, 'Agenda', agenda)
        assert sorted(calendario) == sorted(esperados), (fecha, 'Calendario', calendario)

    # Una cita con hora propia el lunes siguiente debe sobrevivir a la regla semanal.
    abrir_rutina()
    editor.get_by_label('Día de la rutina').fill('2026-12-21')
    editor.locator('#rut-dia-inicio').fill('11:00')
    editor.locator('#rut-dia-fin').fill('11:15')
    pulsar(editor.locator('#rut-dia-guardar'))
    expect(editor).to_be_hidden()
    p.reload()
    abrir_semana()
    expect(semana.locator('[data-semana-dia]')).to_have_count(7)
    for i, dia in enumerate(DIAS):
        expect(fila(i)).to_be_visible()
        assert dia in fila(i).inner_text().lower(), (dia, fila(i).inner_text())
        assert fila(i).evaluate('e=>e.scrollWidth<=e.clientWidth+1'), (ancho, dia)
    assert semana.evaluate('e=>e.scrollWidth<=e.clientWidth+1'), ancho
    for i, inicio, fin in [(0,'08:00','08:25'), (1,'09:05','09:25')]:
        fila(i).locator('[name=inicio]').fill(inicio)
        fila(i).locator('[name=fin]').fill(fin)
    # Un domingo sin actividad se puede añadir con los tres pasos de la rutina.
    pulsar(fila(6).get_by_role('button', name='+ Añadir'))
    fila(6).locator('[name=inicio]').fill('10:30')
    comprobar_horas(fila(6), '10:30', '10:50')
    fila(6).locator('[name=fin]').fill('10:31')
    pulsar(semana.locator('#rut-semana-guardar'))
    expect(semana.get_by_role('alert')).to_contain_text('Domingo')
    comprobar_horas(fila(0), '08:00', '08:25')
    fila(6).locator('[name=fin]').fill('10:50')
    guardar()

    lunes = [['Leer','08:00',10], ['Estirar','08:10',5]]
    martes = [['Leer','09:05',10], ['Estirar','09:15',5], ['Respirar','09:20',5]]
    habitual = [['Leer','07:00',10], ['Estirar','07:10',5]]
    excepcional = [['Leer','11:00',10], ['Estirar','11:10',5]]
    domingo = [['Leer','10:30',10], ['Estirar','10:40',5], ['Respirar','10:45',5]]
    comprobar_horas(bloque, '08:00', '08:25')
    comprobar_pasos('2026-12-14', lunes)
    comprobar_pasos('2026-12-15', martes)
    comprobar_pasos('2026-12-16', habitual)
    comprobar_pasos('2026-12-17', [])
    comprobar_pasos('2026-12-20', domingo)
    comprobar_pasos('2026-12-21', excepcional)
    comprobar_pasos('2026-12-22', martes)
    comprobar_pasos('2026-12-27', domingo)
    comprobar_pasos('2026-12-28', lunes)
    pulsar(p.locator('[data-agd="1"]').first)
    expect(p.locator('.ag-rut-dia .ag-rut-horas')).to_have_text('9:05 AM–9:25 AM')
    pulsar(p.locator('[data-agd="0"]').first)

    # El acceso directo permite restablecer el lunes y quitar el domingo añadido.
    pulsar(p.get_by_role('button', name='Editar horas', exact=True))
    pulsar(p.locator('#ag-panel-horas [data-semana-abrir="r"]'))
    comprobar_horas(fila(0), '08:00', '08:25')
    comprobar_horas(fila(1), '09:05', '09:25')
    comprobar_horas(fila(6), '10:30', '10:50')
    pulsar(fila(0).locator('[data-semana-restablecer]'))
    pulsar(fila(6).get_by_role('button', name='Quitar el domingo'))
    expect(fila(6).get_by_role('button', name='+ Añadir')).to_be_visible()
    guardar()
    comprobar_horas(bloque, '07:00', '07:15')
    comprobar_pasos('2026-12-14', habitual)
    comprobar_pasos('2026-12-20', [])
    comprobar_pasos('2026-12-21', excepcional)
    comprobar_pasos('2026-12-22', martes)
    comprobar_pasos('2026-12-27', [])
    comprobar_pasos('2026-12-28', habitual)
    # Al cambiar de fecha, la agenda de hoy también usa la regla del martes.
    p.clock.set_fixed_time('2026-12-15T10:00:00Z')
    p.reload()
    comprobar_horas(bloque, '09:05', '09:25')
    comprobar_pasos('2026-12-15', martes)
    assert not errores, errores
    print(ancho, 'horario semanal, pasos, intervalos y excepciones por fecha', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        with pw.chromium.launch(executable_path=which('chromium')) as browser:
            for ancho in [320, 390, 1280]:
                probar(browser, ancho)
