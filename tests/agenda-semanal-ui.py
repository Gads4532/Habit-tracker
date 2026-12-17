"""El domingo propone preparar del lunes al domingo siguientes en hora de Caracas."""
from datetime import date, timedelta
from pathlib import Path
from shutil import which

from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
URL = 'https://app.test/?v='
SEMANA = [f'2026-12-{d}' for d in range(14, 21)]
SIGUIENTE = [f'2026-12-{d}' for d in range(21, 28)]
CAMBIO_ANO = ['2026-12-28', '2026-12-29', '2026-12-30', '2026-12-31',
              '2027-01-01', '2027-01-02', '2027-01-03']


def preparar_seis_dias(p):
    # Lunes y martes ya están organizados. Los cuatro días siguientes tienen
    # actividades automáticas o con fecha, todavía pendientes de revisar.
    p.evaluate("""dias => {
        const e = state.enfoque;
        e.agendaPlan = {fecha:dias[0], organizado:Date.now(), items:[
            {id:'clase', tipo:'libre', t:'Clase de dibujo', h:'09:30', min:45}]};
        e.agendaPlanes[dias[1]] = {fecha:dias[1], organizado:Date.now(), items:[],
            prios:[{id:'prio', t:'Repasar apuntes'}]};
        state.habits.push({id:'leer', nombre:'Leer diez páginas', creado:today(), modo:'check',
            meta:1, dias:[2], horas:['08:30'], beneficios:[], contras:[]});
        dias.slice(3, 6).forEach((fecha, i) => state.tareas.items.push({
            id:'ejercicio-'+i, titulo:'Ejercicio '+i, fecha, lista:'inbox', hecha:false
        }));
        save();
    }""", SEMANA)


def comprobar_existentes(p):
    elementos = p.evaluate("""dias => {
        const planes = state.enfoque.agendaPlanes;
        return {
            clase:planes[dias[0]].items.map(x => [x.id, x.t, x.h, x.min]),
            prioridades:planes[dias[1]].prios.map(x => [x.id, x.t]),
            tareas:state.tareas.items.filter(x => x.id.startsWith('ejercicio-'))
                .map(x => [x.id, x.fecha]).sort()
        };
    }""", SEMANA)
    assert elementos == {
        'clase': [['clase', 'Clase de dibujo', '09:30', 45]],
        'prioridades': [['prio', 'Repasar apuntes']],
        'tareas': [[f'ejercicio-{i}', fecha] for i, fecha in enumerate(SEMANA[3:6])]
    }, elementos


def probar(browser, ancho):
    movil = ancho < 600
    p = browser.new_page(viewport={'width': ancho, 'height': 820}, is_mobile=movil,
                         has_touch=movil, timezone_id='America/Caracas', service_workers='block')
    p.set_default_navigation_timeout(30000)
    p.set_default_timeout(10000)
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url.startswith(URL) else r.fulfill(json={}))

    def pulsar(boton):
        if movil:
            boton.tap()
        else:
            boton.click()

    aviso = p.locator('section.ag-semana-aviso')
    mas_dias = p.locator('.ag-mas-dias [data-ag-semana]')
    plan = p.locator('#as-plan')
    progreso = plan.locator('#as-progreso')

    def mostrar_semana(hechos):
        boton = p.locator('[aria-controls="ag-util-semana"][aria-expanded="false"]')
        if boton.is_visible():
            expect(boton).to_contain_text(f'{hechos}/7')
            pulsar(boton)

    def comprobar_periodo(dias, hechos):
        expect(plan).to_be_visible()
        expect(progreso).to_contain_text(f'{hechos}/{len(dias)}')
        fechas = plan.locator('[data-as-dia]').evaluate_all('xs => xs.map(x => x.dataset.asDia)')
        assert fechas == dias, fechas
        assert p.locator('#sheet-body').evaluate('el => el.scrollWidth <= el.clientWidth + 1'), ancho

    def abrir(dias, hechos):
        mostrar_semana(hechos)
        expect(aviso).to_be_visible()
        pulsar(aviso.locator('[data-ag-semana]'))
        comprobar_periodo(dias, hechos)

    def elegir(dia):
        pulsar(plan.locator(f'[data-as-dia="{dia}"]'))

    p.clock.set_fixed_time('2026-12-13T14:00:00Z')
    p.goto(URL + 'prioridades')
    expect(p.locator('#view-prioridades')).to_be_visible()
    abrir(SEMANA, 0)
    pulsar(p.locator('#as-cerrar'))
    preparar_seis_dias(p)
    p.goto(URL + 'agenda')
    pulsar(p.locator('#ag-detalles'))
    expect(p.locator('.ag-lista')).to_be_visible()
    abrir(SEMANA, 2)
    pulsar(plan.locator('#as-siguiente'))
    comprobar_periodo(SIGUIENTE, 0)
    pulsar(plan.locator('#as-anterior'))
    comprobar_periodo(SEMANA, 2)
    elegir(SEMANA[0])
    expect(plan).to_contain_text('Clase de dibujo')
    elegir(SEMANA[2])
    expect(plan).to_contain_text('Leer diez páginas')
    pulsar(plan.locator('#as-base'))
    expect(progreso).to_contain_text('6/7')
    comprobar_existentes(p)
    p.reload()
    abrir(SEMANA, 6)

    # Añadir una tarea real guarda su fecha, pero aún falta confirmar el día.
    elegir(SEMANA[-1])
    titulo = 'Ensayar la exposición'
    plan.locator('#as-tarea').fill(titulo)
    plan.locator('#as-hora').fill('16:40')
    pulsar(plan.locator('#as-agregar'))
    expect(plan).to_contain_text(titulo)
    expect(progreso).to_contain_text('6/7')
    p.reload()
    abrir(SEMANA, 6)
    elegir(SEMANA[-1])
    expect(plan).to_contain_text(titulo)
    pulsar(plan.locator('#as-confirmar'))
    p.reload()
    mostrar_semana(7)
    expect(aviso).to_have_count(0)
    pulsar(mas_dias)
    comprobar_periodo(SEMANA, 7)
    pulsar(p.locator('#as-cerrar'))
    comprobar_existentes(p)
    tareas = p.evaluate("""titulo => state.tareas.items.filter(x => x.titulo === titulo)
        .map(x => [x.fecha, x.hora, x.hecha])""", titulo)
    assert tareas == [[SEMANA[-1], '16:40', False]], tareas
    p.goto(URL + 'prioridades')
    expect(aviso).to_have_count(0)

    # El último domingo del año prepara hasta el 3 de enero. El día libre se
    # conserva incluso cuando en UTC ya es lunes pero en Caracas aún es domingo.
    p.clock.set_fixed_time('2026-12-27T14:00:00Z')
    p.goto(URL + 'inicio')
    abrir(CAMBIO_ANO, 0)
    elegir('2027-01-01')
    pulsar(plan.locator('#as-libre'))
    expect(progreso).to_contain_text('1/7')
    p.clock.set_fixed_time('2026-12-28T03:59:00Z')
    p.goto(URL + 'agenda')
    abrir(CAMBIO_ANO, 1)
    assert not p.evaluate("state.tareas.items.some(x => x.fecha === '2027-01-01')")
    p.clock.set_fixed_time('2026-12-28T04:01:00Z')
    p.reload()
    mostrar_semana(1)
    expect(aviso).to_have_count(0)
    pulsar(mas_dias)
    semana = CAMBIO_ANO[1:] + ['2027-01-04']
    comprobar_periodo(semana, 1)
    # Una sola actividad en tres fechas no consecutivas, sin crear tareas.
    actividad = 'Taller de guitarra'
    destinos = [semana[0], semana[4], semana[6]]
    elegir(destinos[0])
    plan.locator('#as-tarea').fill(actividad)
    plan.locator('#as-tipo').select_option('libre')
    plan.locator('#as-hora').fill('15:10')
    plan.locator('#as-min').fill('35')
    pulsar(plan.locator('#as-form summary'))
    for d in destinos[1:]:
        pulsar(plan.locator(f'.as-repetir input[value="{d}"]'))
    pulsar(plan.locator('#as-agregar'))
    for d in destinos:
        elegir(d)
        expect(plan.locator('li').filter(has_text=actividad)).to_have_count(1)
        pulsar(plan.locator('#as-confirmar'))
    comprobar_periodo(semana, 4)

    # El límite es de 60 días, con un último tramo de solo cuatro días.
    siguiente = plan.locator('#as-siguiente')
    anterior = plan.locator('#as-anterior')
    expect(anterior).to_be_disabled()
    dias = [(date(2026, 12, 28) + timedelta(days=n)).isoformat() for n in range(1, 61)]
    for i in range(7, 60, 7):
        pulsar(siguiente)
        comprobar_periodo(dias[i:i+7], 0)
    expect(siguiente).to_be_disabled()
    for _ in range(8):
        pulsar(anterior)
    comprobar_periodo(semana, 4)
    expect(anterior).to_be_disabled()
    p.goto(URL + 'prioridades')
    expect(aviso).to_have_count(0)
    actividades = p.evaluate("""titulo => Object.entries(state.enfoque.agendaPlanes).flatMap(
        ([dia, plan]) => plan.items.filter(x => x.t === titulo).map(x => [dia,x.tipo,x.h,x.min])
    ).sort()""", actividad)
    assert actividades == [[d, 'libre', '15:10', 35] for d in destinos], actividades
    assert not p.evaluate('t => state.tareas.items.some(x => x.titulo === t)', actividad)

    # La actividad llega una sola vez a la agenda y con su duración original.
    for d in destinos:
        p.clock.set_fixed_time(d + 'T14:00:00Z')
        p.goto(URL + 'agenda')
        expect(p.locator('.ag-lista .ag-it').filter(has_text=actividad)).to_have_count(1)
        filas = p.evaluate("""t => state.enfoque.agendaHoy.items.filter(x => x.t === t)
            .map(x => [x.tipo, x.h, x.min])""", actividad)
        assert filas == [['libre', '15:10', 35]], (d, filas)
    assert not errores, errores
    print(ancho, 'aviso dominical, revisión, tareas por fecha y cambio de año', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which('chromium'))
        try:
            for ancho in [320, 1280]:
                probar(browser, ancho)
        finally:
            browser.close()
