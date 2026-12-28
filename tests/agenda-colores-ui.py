"""Verifica que el color y la etiqueta de cada actividad acompañen a su fila."""
from pathlib import Path
from shutil import which

from playwright.sync_api import expect, sync_playwright


URL = 'https://app.test/?v=agenda'
HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
TIPOS = {
    'Caminar': 'Hábito',
    'Antes de salir': 'Rutina',
    'Ordenar la mesa': 'Tarea',
    'Regar la planta': 'Tarea recurrente',
    'Preparar presupuesto': 'Tarea · Trabajo',
    'Estudio para Geometría': 'Estudio',
    'Visita al museo': 'Actividad',
}


def preparar(p):
    p.goto(URL)
    p.evaluate("""() => {
      const todos = [0,1,2,3,4,5,6];
      state.habits = [{id:'r', rutina:true, nombre:'Antes de salir'},
        ...['Revisar mochila','Llenar botella','Caminar'].map((nombre,i) => ({
          id:'h'+i, nombre, padre:i<2 ? 'r' : '', orden:i, modo:'check', meta:1, dias:todos,
          horas:[['08:00','08:15','09:00'][i]], creado:today(), beneficios:[], contras:[]
        }))];
      const a = state.enfoque.agendaHoy;
      a.ocultos = ['sueno:bajar'];
      a.items = [{id:'museo', tipo:'libre', t:'Visita al museo', h:'16:30', min:35}];
      for (const [id, titulo, hora, opciones] of [
          ['mesa','Ordenar la mesa','10:00',{}],
          ['regar','Regar la planta','10:30',{repite:'diaria'}],
          ['presupuesto','Preparar presupuesto','11:00',{cat:'laboral'}],
          ['apuntes','Imprimir apuntes','11:30',{cat:'estudio'}]]) {
        state.tareas.items.push({id, titulo, hora, hecha:false, lista:'inbox', ...opciones});
        a.items.push({id:'fila-'+id, ref:id, t:titulo, tipo:'tarea', h:hora, min:20});
      }
      const ruta = est.crear({materiaNombre:'Geometría', fecha:dayKey(addDays(new Date(),10)),
        metaTipo:'ej', minEjSesion:4});
      const bloque = ruta.plan.find(x => x.tipo === 'estudio');
      ruta.plan = [bloque];
      bloque.d = today();
      bloque.h = '15:00';
      save();
    }""")
    p.reload()
    p.locator('#ag-detalles').click()
    p.locator('#ag-add').click()
    p.locator('#aa-tipos').select_option('estudio')
    expect(p.locator("#ae-libre")).to_be_visible()
    p.locator('#ae-t').fill('Repasar integrales')
    p.locator('#ae-h').fill('14:10')
    p.locator('#ae-fin').fill('14:55')
    p.locator('#ae-ok').click()


def colores(lista):
    filas = lista.locator('.ag-it')
    expect(filas.filter(has_text='Repasar integrales')).to_be_visible()
    resultados = {}
    estudio = {'Imprimir apuntes': 'Tarea · Estudio', 'Repasar integrales': 'Actividad · Estudio'}
    for nombre, etiqueta in {**TIPOS, **estudio}.items():
        fila = filas.filter(has_text=nombre)
        expect(fila).to_contain_text(etiqueta)
        expect(fila.locator('.ag-origen').first).to_have_text(etiqueta.split(' · ')[0])
        datos = fila.evaluate("""el => {
          const css = getComputedStyle(el);
          return [el.dataset.agColor, css.getPropertyValue('--ag-color').trim(), css.backgroundColor,
                  css.borderInlineStartColor, parseFloat(css.borderInlineStartWidth)];
        }""")
        assert all(datos) and datos[2] != 'rgba(0, 0, 0, 0)', (nombre, datos)
        resultados[nombre] = datos
    # La tarea y la actividad de estudio comparten área con la sesión, con matices propios.
    assert resultados['Preparar presupuesto'][0] == 'trabajo'
    for nombre in [*estudio, 'Estudio para Geometría']:
        assert resultados[nombre][0] == 'estudio'
    for indice in (1, 2, 3):
        assert len({resultados[n][indice] for n in TIPOS}) == len(TIPOS), resultados
    assert lista.evaluate('el => el.scrollWidth <= el.clientWidth + 1')
    return resultados


def probar(browser, ancho, tema):
    p = browser.new_page(viewport={'width': ancho, 'height': 844}, color_scheme=tema,
                         has_touch=ancho < 600, is_mobile=ancho < 600,
                         timezone_id='America/Caracas', service_workers='block')
    p.set_default_timeout(6000)
    errores = []
    p.on('pageerror', lambda error: errores.append(str(error)))
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url == URL else r.fulfill(json={}))
    p.clock.set_fixed_time('2026-12-10T13:00:00Z')
    # Caminar está programado a las 9, la hora simulada en Caracas.
    # El aviso puede aparecer antes de tocar Detalles según la velocidad de carga.
    p.add_locator_handler(p.locator('#av-banda'), lambda: p.locator('#av-cerrar').click())
    preparar(p)
    lista = p.locator('.ag-tablero')
    inicial = colores(lista)
    # Las tres vistas permanecen visibles entre la fecha y las herramientas.
    barra = p.locator('.ag-simple .ag-top')
    assert barra.evaluate('el => el.scrollWidth <= el.clientWidth + 1')
    for grupo in [('.agd-hnav', '#ag-add'),
                  ('[data-agc-vista=lista]', '[data-agc-vista=una]', '[data-agc-vista=cal]'),
                  ('.ag-editar-horas', '.ag-ver-metas', '.ag-ver-filtros', '.ag-menu summary')]:
        cajas = [barra.locator(s).bounding_box() for s in grupo]
        assert all(c and c['height'] >= 44 for c in cajas), cajas
        assert max(c['y'] for c in cajas) < min(c['y'] + c['height'] for c in cajas), cajas
        assert all(a['x'] + a['width'] <= b['x'] + 1 for a, b in zip(cajas, cajas[1:])), cajas
    for texto in ['Caminar', 'Ordenar la mesa']:
        actividad = lista.locator('.ag-it').filter(has_text=texto)
        assert actividad.bounding_box()['height'] <= 92
        for control in ['.ag-box', '.ag-intervalo-corto', '[data-asa-visual]', '[data-ag-play]', '.ag-mas-fila']:
            boton = actividad.locator(control)
            expect(boton).to_be_visible()
            assert boton.bounding_box()['height'] >= 44
    tarea = lista.locator('[data-id=fila-presupuesto]')
    tarea.locator('.ag-intervalo-corto').click()
    tarea.get_by_role('button', name='Mover', exact=True).click()
    mover = p.locator('#ag-mover-franja')
    mover.get_by_role('button', name='Noche', exact=True).click()
    mover.get_by_label('Hora de inicio').fill('20:20')
    mover.get_by_role('button', name='Mover', exact=True).click()
    noche = lista.get_by_role('region', name='Noche')
    expect(noche).to_contain_text('Preparar presupuesto')
    assert colores(lista) == inicial
    p.reload()
    expect(noche).to_contain_text('Preparar presupuesto')
    assert colores(lista) == inicial
    rutina = lista.locator('[data-rut="r"]')
    rutina.locator('.t[data-exp]').first.click()
    pasos = rutina.locator('.ag-sub[data-ag-color="habito"]')
    expect(pasos).to_have_count(2)
    bandas = pasos.evaluate_all('xs => xs.map(el => getComputedStyle(el).borderInlineStartColor)')
    assert len(set(bandas + [inicial['Antes de salir'][3]])) == 3, bandas
    assert lista.evaluate('el => el.scrollWidth <= el.clientWidth + 1')
    assert not errores, errores
    print(ancho, tema, 'colores y etiquetas tras mover y recargar', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which('chromium'))
        try:
            for ancho, tema in [(320, 'light'), (390, 'dark'), (1280, 'light'), (1280, 'dark')]:
                probar(browser, ancho, tema)
        finally:
            browser.close()
