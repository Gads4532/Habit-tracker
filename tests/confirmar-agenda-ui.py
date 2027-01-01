"""Confirmar una fecha desde la agenda futura en un toque, con o sin editar horas."""
from pathlib import Path
from shutil import which

from playwright.sync_api import expect, sync_playwright


APP = 'https://app.test/?v=agenda'
HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
MANANA = '2026-12-14'
MARTES = '2026-12-15'
MIERCOLES = '2026-12-16'
JUEVES = '2026-12-17'
VIERNES = '2026-12-18'


def preparar(p):
    p.evaluate("""([manana, martes, miercoles, jueves]) => {
        const e = state.enfoque;
        state.habits = [{ id:'leer', nombre:'Leer en la biblioteca', accionNombre:'', modo:'check',
          meta:1, creado:'2026-12-01', dias:[0,1,2,3,5,6], horas:['08:15'],
          duracionesHora:{'08:15':25}, beneficios:[], contras:[] }];
        Object.assign(e.agendaHoy, {organizado:Date.now(), vistos:['habito:leer'],
          items:[{id:'hoy', tipo:'habito', ref:'leer', t:'Leer en la biblioteca',
                  h:'08:15', hf:'08:15', min:25}]});
        const tarea = {lista:'inbox', hecha:false};
        state.tareas.items.push(
          {...tarea, id:'informe', titulo:'Terminar el informe de laboratorio', fecha:manana, hora:'14:30', min:35},
          {...tarea, id:'claves', titulo:'Repasar conceptos', fecha:miercoles, hora:'07:00', min:20},
          {...tarea, id:'resumen', titulo:'Redactar el resumen', fecha:miercoles, min:35},
          {...tarea, id:'guion', titulo:'Preparar el guion', fecha:jueves, min:40});
        e.agendaPlanes[martes] = {fecha:martes, organizado:0, items:[
          {id:'clase', tipo:'libre', t:'Clase de dibujo', h:'17:10', min:45}
        ]};
        save();
    }""", [MANANA, MARTES, MIERCOLES, JUEVES])
    p.reload()


def comprobar_planes(p, martes_listo):
    # Revisar las filas completas detecta altas duplicadas y horas que se hayan
    # aplicado por error a la plantilla del hábito o a otra fecha.
    datos = p.evaluate("""([manana, martes]) => {
        function plan(d) {
          const x = window.planDuraciones(d);
          return [!!x.organizado, x.items.map(it => [it.ref || it.id, it.h, it.min]).sort()];
        }
        const {agendaHoy} = state.enfoque, h = state.habits.find(h=>h.id==='leer');
        const hoy = agendaHoy.items.find(it=>it.ref==='leer');
        return {hoy:[hoy.h,hoy.min], base:[h.horas,h.duracionesHora],
            manana:plan(manana), martes:plan(martes)};
    }""", [MANANA, MARTES])
    martes = [['clase', '17:10', 45]]
    if martes_listo:
        martes.append(['leer', '09:20', 40])
    assert datos == {
        'hoy': ['08:15', 25],
        'base': [['08:15'], {'08:15': 25}],
        'manana': [True, [['informe', '14:30', 35], ['leer', '08:15', 25]]],
        'martes': [martes_listo, martes]
    }, datos


def probar(browser, ancho):
    movil = ancho < 600
    p = browser.new_page(viewport={'width': ancho, 'height': 820}, has_touch=movil,
                         is_mobile=movil, timezone_id='America/Caracas', service_workers='block')
    p.set_default_navigation_timeout(45000)
    p.set_default_timeout(10000)
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))

    def dialogo_inesperado(dialogo):
        errores.append(dialogo.message)
        dialogo.dismiss()

    p.on('dialog', dialogo_inesperado)
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url == APP else r.fulfill(json={}))
    p.clock.set_fixed_time('2026-12-13T14:00:00Z')
    p.goto(APP)
    preparar(p)
    futura = p.locator('.agd-fut')
    confirmar = futura.locator('[data-ag-confirmar]')
    confirmada = futura.locator('[data-ag-confirmada]')
    inicios = futura.locator('[data-ac-inicio]')
    finales = futura.locator('[data-ac-fin]')

    def tocar(control):
        control.tap() if movil else control.click()

    def sin_desbordar(control):
        assert control.evaluate("""el => {
            const caja = el.getBoundingClientRect();
            return caja.left >= -1 && caja.right <= innerWidth+1 && el.scrollWidth <= el.clientWidth+1;
        }"""), (ancho, control)

    def intervalo(inicio, fin):
        valores = inicios.evaluate_all('xs => xs.map(x=>x.value)')
        assert valores.count(inicio) == 1, valores
        indice = valores.index(inicio)
        a, b = inicios.nth(indice), finales.nth(indice)
        expect(b).to_have_value(fin)
        sin_desbordar(a)
        sin_desbordar(b)
        return a, b

    def pendiente(texto):
        expect(confirmar).to_be_visible()
        expect(confirmar).to_contain_text(texto)
        expect(confirmada).to_be_hidden()
        sin_desbordar(futura)
        sin_desbordar(confirmar)

    def lista():
        expect(confirmada).to_be_visible()
        expect(p.locator('dialog[open]')).to_have_count(0)
        sin_desbordar(futura)
        sin_desbordar(confirmada)
        assert not errores, errores

    def vista(nombre):
        boton = futura.locator(f'[data-agc-vista="{nombre}"]')
        tocar(boton)
        expect(boton).to_have_attribute('aria-pressed', 'true')

    def bloque(titulo, hora, minutos):
        h, m = map(int, hora.split(':'))
        bloque = futura.locator(f'.agc-b[data-agc-s="{60*h + m}"] [data-agc-min="{minutos}"]')
        expect(bloque.filter(has_text=titulo)).to_be_visible()
        sin_desbordar(futura)

    def comprobar_dia(fecha, filas):
        plan = p.evaluate("""d => {
            const x = window.planDuraciones(d);
            return [!!x?.organizado, !!x?.descanso, x?.items.map(it=>[it.ref,it.h,it.min]).sort()];
        }""", fecha)
        assert plan == [True, not filas, filas], (fecha, plan)

    # Mañana se puede confirmar tal como está, sin abrir otra pantalla.
    tocar(p.locator('[data-agd="1"]').first)
    pendiente('Confirmar agenda de mañana')
    expect(p.locator('#ag-cartel-dia')).to_be_hidden()
    expect(p.locator('#qa-fab')).to_be_hidden()
    expect(p.locator('#as-todas')).to_be_in_viewport()
    intervalo('08:15', '08:40')
    intervalo('14:30', '15:05')
    tocar(confirmar)
    lista()
    comprobar_planes(p, False)
    p.reload()
    p.evaluate('d => window.agDiaIr(d)', MANANA)
    lista()
    comprobar_planes(p, False)

    # La hora ajustada para el martes solo se guarda al confirmar esa fecha.
    tocar(futura.locator('[data-agd="1"]'))
    pendiente('Confirmar agenda del 15 de diciembre de 2026')
    intervalo('17:10', '17:55')
    inicio, fin = intervalo('08:15', '08:40')
    inicio.fill('09:20')
    fin.fill('')
    tocar(confirmar)
    pendiente('Confirmar agenda del 15 de diciembre de 2026')
    assert not fin.evaluate('el => el.validity.valid')
    comprobar_planes(p, False)
    fin.fill('10:00')
    comprobar_planes(p, False)
    tocar(confirmar)
    lista()
    comprobar_planes(p, True)
    p.reload()

    # Las dos agendas se reabren con su propia duración y sin repetir actividades.
    for fecha in [MARTES, MANANA, MARTES]:
        p.evaluate('d => window.agDiaIr(d)', fecha)
        lista()
        comprobar_planes(p, True)
        expect(futura).to_contain_text('Leer en la biblioteca')
        expect(futura).to_contain_text('Clase de dibujo' if fecha == MARTES else 'Terminar el informe')

    # La propuesta de una tarea sin hora empieza donde termina la tarea de las siete.
    # Editar otra fila y cambiar de vista no guarda el borrador ni lo pierde.
    p.evaluate('d => window.agDiaIr(d)', MIERCOLES)
    pendiente('Confirmar agenda del 16 de diciembre de 2026')
    expect(futura).to_contain_text('Hora sugerida')
    intervalo('07:00', '07:20')
    intervalo('07:20', '07:55')
    inicio, fin = intervalo('08:15', '08:40')
    inicio.fill('10:30')
    fin.fill('11:25')
    vista('cal')
    bloque('Redactar el resumen', '07:20', 35)
    bloque('Leer en la biblioteca', '10:30', 55)
    tocar(futura.locator('.agc-x[data-open]').filter(has_text='Leer en la biblioteca'))
    panel = p.locator('#ag-panel-horas')
    expect(panel.get_by_label('Hora de Leer en la biblioteca')).to_have_value('10:30')
    expect(panel.get_by_label('Fin de Leer en la biblioteca')).to_have_value('11:25')
    tocar(panel.locator('#ac-cancelar'))
    vista('lista')
    intervalo('07:20', '07:55')
    intervalo('10:30', '11:25')
    assert p.evaluate("""d => !window.planDuraciones(d)?.organizado &&
        !state.tareas.items.find(t=>t.id==='resumen').hora""", MIERCOLES)
    tocar(confirmar)
    lista()
    miercoles = [['claves', '07:00', 20], ['leer', '10:30', 55], ['resumen', '07:20', 35]]
    comprobar_dia(MIERCOLES, miercoles)

    # Entrar directamente en Calendario y confirmar la hora sugerida que muestra.
    vista('cal')
    tocar(futura.locator('[data-agd="1"]'))
    pendiente('Confirmar agenda del 17 de diciembre de 2026')
    bloque('Preparar el guion', '07:00', 40)
    bloque('Leer en la biblioteca', '08:15', 25)
    tocar(confirmar)
    lista()
    jueves = [['guion', '07:00', 40], ['leer', '08:15', 25]]
    comprobar_dia(JUEVES, jueves)

    # El viernes no hay tareas ni hábitos y también se puede confirmar de una vez.
    tocar(futura.locator('[data-agd="1"]'))
    pendiente('Confirmar agenda del 18 de diciembre de 2026')
    expect(inicios).to_have_count(0)
    tocar(confirmar)
    lista()
    comprobar_dia(VIERNES, [])
    p.reload()
    for fecha, filas in [(MIERCOLES, miercoles), (JUEVES, jueves), (VIERNES, [])]:
        p.evaluate('d => window.agDiaIr(d)', fecha)
        lista()
        comprobar_dia(fecha, filas)
    comprobar_planes(p, True)
    print(ancho, 'confirmación directa, horas sugeridas, borrador entre vistas, día libre y recarga', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which('chromium'))
        try:
            for ancho in [320, 390, 1280]:
                probar(browser, ancho)
        finally:
            browser.close()
