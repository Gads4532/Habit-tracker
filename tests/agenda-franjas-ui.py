"""Comprueba la agenda vertical, el arrastre entre franjas y la edición conjunta de horas."""
from pathlib import Path
from shutil import which
from playwright.sync_api import expect, sync_playwright

APP = 'https://app.test/?v=agenda'
HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()


def comprobar_vertical(tablero, ancho):
    franjas = tablero.locator('.ag-franja')
    assert franjas.evaluate_all("xs => xs.map(x => x.getAttribute('aria-label'))") == [
        'Mañana', 'Tarde', 'Noche', 'Sin hora']
    cajas = franjas.evaluate_all('xs => xs.map(x => x.getBoundingClientRect().toJSON())')
    assert all(0 <= c['left'] < c['right'] <= ancho + 1 and c['height'] > 0 for c in cajas), cajas
    assert all(a['bottom'] <= b['top'] and a['left'] == b['left']
               for a, b in zip(cajas, cajas[1:])), cajas
    assert tablero.evaluate('el => el.scrollWidth <= el.clientWidth + 1')


def comprobar_cabecera(p):
    cabecera = p.locator('.ag-cabecera')
    expect(cabecera).to_be_in_viewport(ratio=1)
    assert cabecera.evaluate('el => el.scrollWidth <= el.clientWidth + 1')
    # Hoy da acceso a la agenda real y encabeza la misma fila que las cuatro herramientas.
    hoy = cabecera.locator('.ag-accesos button').first
    expect(hoy).to_have_accessible_name('Hoy')
    expect(hoy).to_have_attribute('aria-pressed', 'true')
    cajas = [hoy.bounding_box()]
    for nombre in ['semana', 'sueno', 'metas', 'opciones']:
        boton = cabecera.locator(f'[aria-controls="ag-util-{nombre}"]')
        expect(boton).to_be_visible()
        expect(boton).to_have_attribute('aria-expanded', 'false')
        expect(p.locator(f'#ag-util-{nombre}')).to_be_hidden()
        cajas.append(boton.bounding_box())
    assert max(b['y'] for b in cajas) < min(b['y'] + b['height'] for b in cajas), cajas
    caja = cabecera.bounding_box()
    agenda = p.locator('.ag-top')
    expect(agenda).to_be_in_viewport()
    assert caja['height'] < 100 and caja['y'] + caja['height'] <= agenda.bounding_box()['y'] + 1, caja


def probar(browser, ancho):
    p = browser.new_page(viewport={'width': ancho, 'height': 820},
                         is_mobile=ancho < 600, has_touch=ancho < 600,
                         timezone_id='America/Caracas', service_workers='block')
    errores = []
    p.on('pageerror', lambda error: errores.append(str(error)))
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url == APP else r.fulfill(json={}))
    p.clock.set_fixed_time('2026-12-07T13:00:00Z')
    p.goto(APP)
    # Un plan solo para mañana y el aviso automático de sueño dejan hoy sin agendar.
    p.evaluate("""() => {
      state.tareas.items.push({id:'solo-manana',titulo:'Salir mañana',fecha:'2026-12-08',
        hora:'10:00',hecha:false,lista:'inbox'});
      save();
    }""")
    p.reload()
    assert 'Tu día no está agendado' in p.evaluate("window.agAlertaHtml('ini-agendar')")
    p.evaluate("""() => {
      const a = state.enfoque.agendaHoy;
      a.ocultos = ['sueno:bajar'];
      a.items = ['00:00','11:59','12:00','18:59','19:00','23:59',''].map((h,i) => ({
        id:'turno'+i, t:i===1?'Journaling del 23/11/2026':'Actividad '+i, tipo:'libre',
        h, hecho:i===3, min:25, ref:'', alta:Date.now()
      }));
      const tareas = state.tareas.items;
      tareas.push({id:'uni',titulo:'Estudio universitario del día',hora:'14:00',hecha:false,lista:'inbox'});
      a.items.push({id:'ag-uni',t:'Estudio universitario del día',tipo:'tarea',ref:'uni',h:'14:00',min:25});
      tareas.push({id:'futura', titulo:'Preparar el informe', fecha:'2026-12-08',hora:'18:59', hecha:false,lista:'inbox'});
      save();
    }""")
    p.reload()
    p.locator('#ag-detalles').click()
    assert not p.evaluate('state.enfoque.agendaHoy.organizado')
    assert p.evaluate("window.agAlertaHtml('ini-agendar') === ''")
    expect(p.locator('#ag-usar-plan')).to_have_count(0)
    lista = p.locator('.ag-lista')
    tablero = lista.locator('.ag-tablero')
    # En la primera pantalla ya se pueden hacer las dos primeras actividades.
    expect(p.locator('#qa-fab')).to_be_hidden()
    for i in [0,1]:
        tarjeta = tablero.locator(f'[data-id=turno{i}]')
        expect(tarjeta).to_be_in_viewport(ratio=1)
        expect(tarjeta.locator('.ag-intervalo-corto')).to_be_visible()
        expect(tarjeta.locator('[data-ag-play]')).to_be_visible()
        expect(tarjeta.locator('[data-ag-pomodoro]')).to_be_hidden()
        expect(tarjeta.locator('[data-horario]')).to_be_hidden()
    comprobar_cabecera(p)
    comprobar_vertical(tablero, ancho)
    fila = lista.locator('[data-id=turno1]')
    for nombre, ids in [('Mañana',[0,1]),('Tarde',[2,3]),('Noche',[4,5]),('Sin hora',[6])]:
        grupo = lista.get_by_role('region',name=nombre,exact=True)
        for i in ids:
            expect(grupo.locator(f'[data-id=turno{i}]')).to_be_visible()
    expect(p.locator('#ag-cartel-dia')).to_be_hidden()
    p.locator('[data-ag-hoy]').click()
    expect(tablero).to_be_focused()
    expect(tablero).to_be_in_viewport()
    p.locator('.ag-menu summary').click()
    dias = p.locator('.ag-menu').get_by_role('button',name='Agendar otros días')
    expect(p.locator('#ag-util-dias')).to_be_hidden()
    dias.click()
    expect(p.locator('#ag-dias [data-agp]').first).to_be_visible()
    p.locator('[data-ag-cerrar-dias]').click()
    expect(p.locator('#ag-util-dias')).to_be_hidden()
    sueno = p.locator('[aria-controls="ag-util-sueno"]')
    sueno.click()
    expect(p.locator('#ag-util-sueno .su-noche')).to_be_visible()
    hoy = p.locator('.ag-accesos').get_by_role('button', name='Hoy', exact=True)
    expect(hoy).to_have_attribute('aria-pressed', 'false')
    hoy.click()
    expect(hoy).to_have_attribute('aria-pressed', 'true')
    expect(p.locator('#ag-util-sueno')).to_be_hidden()
    expect(tablero).to_be_in_viewport()
    inicio = fila.locator('[name=inicio]')
    expect(inicio).to_be_hidden()
    intervalo = fila.locator('.ag-intervalo-corto')
    expect(intervalo).to_contain_text('11:59 AM–12:24 PM')
    fija = lista.locator('[data-id=turno3] time').first
    expect(fija).to_be_visible()
    for hora in [intervalo, fija]:
        assert hora.evaluate('el => parseFloat(getComputedStyle(el).fontSize) >= 15')
        assert hora.evaluate('el => el.scrollWidth <= el.clientWidth + 1')
    intervalo.click()
    for hora in [inicio, fila.locator('[name=fin]')]:
        assert hora.evaluate('el => parseFloat(getComputedStyle(el).fontSize) >= 20')
        assert hora.evaluate('el => el.scrollWidth <= el.clientWidth + 1')
    inicio.fill('10:20')
    expect(fila.locator('[data-mover-franja]')).to_be_hidden()
    # La revisión automática de actividades vencidas no debe descartar la hora en edición.
    # Repetir la de medianoche aunque el temporizador de inicio ya la haya procesado.
    assert p.evaluate("""() => {
        const e = state.enfoque, dia = today(), clave = 'pa:libre:turno0:' + dia;
        delete e.xpPen?.[dia]?.[clave];
        window.agHoy.tarde();
        return !!e.xpPen?.[dia]?.[clave];
    }""")
    expect(inicio).to_have_value('10:20')
    expect(fila.locator('[name=fin]')).to_have_value('10:45')
    fila.get_by_role('button',name='Cancelar').click()
    expect(inicio).to_have_value('11:59')
    expect(fila.locator('[name=fin]')).to_have_value('12:24')
    expect(fila.locator('[data-mover-franja]')).to_be_visible()
    titulo = fila.locator('.ag-tema')
    medidas = titulo.evaluate("""el => {
      const caja = el.getBoundingClientRect(), fila = el.closest('.ag-it').getBoundingClientRect();
      const rango = document.createRange(); rango.selectNodeContents(el);
      return { ancho:caja.width/fila.width, visible:[...rango.getClientRects()].every(r =>
        r.x>=fila.x && r.right<=fila.right+1 && r.bottom<=caja.bottom+1),
        inferior:el.closest('.ag-it').querySelector('.ag-fila-controles').getBoundingClientRect().top>=caja.bottom };
    }""")
    assert medidas['ancho'] > .60 and medidas['visible'] and medidas['inferior'], medidas
    editar = p.get_by_role('button',name='Editar horas',exact=True)
    panel = p.locator('#ag-panel-horas')
    nombre = panel.get_by_label('Hora de Journaling del 23/11/2026',exact=True)
    # El orden manual se conserva dentro de cada franja.
    fila.locator('[data-asa-visual]').press('ArrowUp')
    expect(lista.get_by_role('region',name='Mañana').locator('.ag-it').first).to_have_attribute('data-id','turno1')
    editar.click()
    expect(panel.get_by_label('Hora de Actividad 3',exact=True)).to_have_count(0)
    nombre.fill('19:00')
    panel.get_by_role('button',name='Cancelar').click()
    editar.click()
    expect(nombre).to_have_value('00:00')
    nombre.fill('19:00')
    panel.get_by_label('Hora de Estudio universitario del día').fill('09:05')
    panel.get_by_role('button',name='Guardar horas').click()
    p.reload()
    expect(lista.get_by_role('region', name='Noche').locator('[data-id=turno1]')).to_be_visible()
    expect(lista.get_by_role('region', name='Mañana').locator('[data-id=ag-uni]')).to_be_visible()
    assert p.evaluate("state.tareas.items.find(x=>x.id==='uni').hora==='09:05'")
    filtros = p.locator('.ag-ver-filtros')
    expect(filtros).to_have_attribute('aria-expanded', 'false')
    filtros.click()
    expect(filtros).to_have_attribute('aria-expanded', 'true')
    lista.locator('[data-ag-pest=tarea]').click()
    expect(lista.locator('[data-id=turno1]')).to_have_count(0)
    editar.click()
    expect(nombre).to_have_value('19:00')
    panel.get_by_role('button',name='Cancelar').click()
    # Dos categorías pueden seguir activas al recargar.
    lista.locator('[data-ag-pest=otro]').click()
    p.reload()
    filtros.click()
    for categoria in ['otro', 'tarea']:
        expect(lista.locator(f'[data-ag-pest={categoria}]')).to_have_attribute('aria-pressed','true')
    lista.locator('[data-ag-pest=tarea]').click()
    lista.locator('[data-ag-pest=otro]').click()
    expect(lista.locator('.ag-it')).to_have_count(0)
    comprobar_vertical(tablero, ancho)
    expect(tablero.locator('.ag-destino')).to_have_count(4)
    lista.get_by_role('button',name='Mostrar todo').click()
    expect(lista.locator('[data-id=turno1]')).to_be_visible()
    for nombre in ['Mañana','Tarde','Noche']:
        expect(lista.get_by_role('region',name=nombre)).to_be_visible()
    lista.locator('[data-ag-pest=tarea]').click()
    tarea = lista.locator('[data-id=ag-uni]')
    tarde = lista.get_by_role('region',name='Tarde')
    asa = tarea.locator('[data-asa-visual]')
    asa.evaluate("el => el.scrollIntoView({block:'center'})")
    origen, hueco = asa.bounding_box(), tarde.locator('.ag-destino').bounding_box()
    x, y = origen['x'] + origen['width']/2, origen['y'] + origen['height']/2
    fin = hueco['y'] + hueco['height']/2
    assert 0 < y < fin < 820 and hueco['x'] <= x < hueco['x'] + hueco['width'], (origen, hueco)
    if ancho < 600:
        sesion = p.context.new_cdp_session(p)

        def dedo(tipo, cy=None):
            puntos = [] if cy is None else [{'x': x, 'y': cy}]
            sesion.send('Input.dispatchTouchEvent', {'type': tipo, 'touchPoints': puntos})

        dedo('touchStart', y)
    else:
        p.mouse.move(x, y)
        p.mouse.down()
    tarjeta = p.locator('.ag-tarjeta-arrastre')
    expect(tarjeta).to_contain_text('Estudio universitario del día')
    antes = tarjeta.bounding_box()
    if ancho < 600:
        for paso in range(1, 9):
            dedo('touchMove', y + (fin - y)*paso/8)
    else:
        p.mouse.move(x, fin, steps=8)
    expect(tarjeta).to_contain_text('Tarde · 3:00 PM')
    assert tarjeta.bounding_box()['y'] > antes['y']
    if ancho < 600:
        dedo('touchEnd')
    else:
        p.mouse.up()
    expect(tarjeta).to_have_count(0)
    expect(tarde.locator('[data-id=ag-uni]')).to_be_visible()
    p.reload()
    expect(tarde.locator('[data-id=ag-uni] [name=inicio]')).to_have_value('15:00')
    comprobar_vertical(tablero, ancho)
    expect(lista.get_by_role('region', name='Mañana').locator('.ag-destino')).to_be_visible()
    tarea.locator('.ag-intervalo-corto').click()
    tarea.get_by_role('button',name='Mover',exact=True).click()
    mover = p.locator('#ag-mover-franja')
    mover.get_by_role('button',name='Noche',exact=True).click()
    hora = mover.get_by_label('Hora de inicio')
    hora.fill('10:15')
    mover.get_by_role('button',name='Mover',exact=True).click()
    expect(mover).to_be_visible()
    hora.fill('21:10')
    mover.get_by_role('button',name='Mover',exact=True).click()
    p.reload()
    noche = lista.get_by_role('region',name='Noche')
    expect(noche.locator('[data-id=ag-uni] [name=inicio]')).to_have_value('21:10')
    expect(noche.locator('[data-id=ag-uni] [name=fin]')).to_have_value('21:35')
    p.locator('[aria-controls="ag-util-metas"]').click()
    p.locator('#ag-cs-add').click()
    expect(p.get_by_role('heading',name='Nueva meta de consistencia')).to_be_visible()
    p.keyboard.press('Escape')
    p.locator('[aria-controls="ag-util-opciones"]').click()
    expect(p.locator('#ag-util-metas')).to_be_hidden()
    p.get_by_role('button',name='Notificaciones',exact=True).click()
    expect(p.locator('#av-personal')).to_be_visible()
    p.locator('#av-ajustes').click()
    expect(p.locator('#av-on')).to_be_visible()
    p.locator('#av-ok').click()
    expect(p.locator('#ag-dias [data-agp]')).to_have_count(7)
    p.evaluate("""() => {
      const t = state.enfoque.agendaHoy.fecha, ayer = Date.now() - 86400000;
      state.enfoque.agendaHoy.organizado = 0;
      state.enfoque.agendaDia = {[t]:{on:1,a:ayer,u:ayer}};
      save();
    }""")
    p.reload()
    expect(p.locator('#ag-usar-plan')).to_have_count(0)
    assert p.evaluate("window.agAlertaHtml('ini-agendar') === ''")
    p.locator('[data-agd="1"]').first.click()
    editar.click()
    futura = panel.get_by_label('Hora de Preparar el informe')
    futura.fill('19:00')
    panel.get_by_label('Fin de Preparar el informe').fill('19:43')
    panel.get_by_role('button',name='Confirmar agenda de mañana').click()
    expect(p.locator('.agd-fut [data-ag-confirmada]')).to_be_visible()
    expect(p.locator('.agd-rows').get_by_role('region',name='Noche')).to_contain_text('Preparar el informe')
    assert p.evaluate("state.tareas.items.find(x=>x.id==='futura').hora==='19:00'")
    p.reload()
    assert p.evaluate("state.tareas.items.find(x=>x.id==='futura').min===43")
    assert not errores, errores
    print(ancho,'agenda vertical, arrastre, filtros, edición y día siguiente',flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which('chromium'))
        try:
            for ancho in [320,390,1280]:
                probar(browser, ancho)
        finally:
            browser.close()
