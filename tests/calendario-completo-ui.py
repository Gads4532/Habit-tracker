"""Todas las actividades de hoy en las dos vistas del calendario, con navegación y arrastre."""
from pathlib import Path
from shutil import which
from playwright.sync_api import sync_playwright, expect

APP = 'https://app.test/?v='
HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()


def probar(browser, ancho, sin_hora=False):
    movil = ancho < 600
    p = browser.new_page(viewport={'width': ancho, 'height': 850}, service_workers='block',
                         is_mobile=movil, has_touch=movil, timezone_id='America/Caracas')
    p.set_default_timeout(7000)
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url.startswith(APP) else r.fulfill(json={}))
    p.clock.set_fixed_time('2026-12-10T14:00:00Z')
    p.goto(APP + 'agenda')
    p.evaluate("""sinHora => {
      const d = today();
      const r = est.crear({nombre:'Parcial', materiaNombre:'Estadística', temas:['Probabilidad'],
        fecha:dayKey(addDays(new Date(),12)), metaTipo:'ej', metaEj:40, config:{diasAntes:14,ejDia:4}});
      const b = r.plan.find(x => x.tipo==='estudio') || r.plan[0];
      r.plan = [{...b,id:r.id+':s0',d,h:'18:00',min:50,sn:1,tipo:'estudio'}];
      state.habits = [
        {id:'r', rutina:true, nombre:'Rutina de la mañana'},
        ...['Primer paso', 'Segundo paso', 'Tercer paso'].map((nombre,i)=>({
          id:'h'+i, nombre, padre:'r', orden:i, modo:'check', meta:1, dias:[0,1,2,3,4,5,6],
          horas:sinHora ? [] : ['06:20'], duracionesHora:{'06:20':2}, creado:d, beneficios:[], contras:[]
        }))
      ];
      state.log.h2 = {[d]:'full'};
      const a = state.enfoque.agendaHoy;
      a.organizado = Date.now();
      a.items = [
        {id:'madrugada',tipo:'libre',t:'Lectura de madrugada',h:'03:10',min:20,hecho:true},
        {id:'vecina',tipo:'libre',t:'Desayuno',h:'06:34',min:20},
        {id:'noche',tipo:'libre',t:'Preparar la mochila',h:'21:00',min:20},
        {id:'sin',tipo:'libre',t:'Recoger el pedido',h:'',min:15}
      ];
      state.tareas.items.push({id:'extra', titulo:'Encargo con fecha', fecha:d, lista:'inbox', hecha:false});
      state.enfoque.objetivos.push({id:'obj1', t:'Repasar apuntes', fecha:d, hecho:false});
      save();
    }""", sin_hora)
    p.reload()

    def tocar(control):
        control.tap() if movil else control.click()

    def comprobar():
        calendario = p.locator('.agc:visible')
        indice = calendario.locator('.agc-dia')
        expect(indice).to_be_visible()
        expect(indice.locator('summary')).to_contain_text('Día completo')
        filas = indice.locator('.agc-salto')
        expect(filas.first).to_be_hidden()
        expect(calendario.locator('.agc-sc')).to_be_visible()
        es_agenda = calendario.get_attribute('data-agc-ctx') == 'ag'
        cab = calendario.locator('.agc-b .agc-cubierta[data-agc-desplegar="r"]').first
        if es_agenda:
            expect(cab).to_have_attribute('aria-expanded', 'false')
            paso = calendario.locator('.agc-s').filter(has_text='Primer paso').first
            expect(paso).to_be_hidden()
            tocar(cab)
            expect(paso).to_be_visible()
            expect(paso.locator('.agc-tt')).to_have_text('1. Primer paso')
            editar = calendario.locator('.agc-b [data-rutina-editar="r"]').first
            expect(editar).to_be_visible()
            assert paso.bounding_box()['x'] + paso.bounding_box()['width'] <= cab.bounding_box()['x']
            tocar(editar)
            expect(p.locator('#rut-dia-inicio')).to_have_value('06:20')
            p.keyboard.press('Escape')
            expect(p.locator('#sheet')).to_be_hidden()
        tocar(indice.locator('summary'))
        expect(filas.first).to_be_visible()
        if es_agenda:
            grupo = indice.locator('[data-agc-desplegar="r"]')
            expect(grupo).to_have_attribute('aria-expanded', 'true')
            tocar(grupo)
            expect(filas.filter(has_text='Segundo paso')).to_be_hidden()
            expect(paso).to_be_hidden()
            tocar(grupo)
            expect(filas.filter(has_text='Segundo paso')).to_contain_text('2. Segundo paso')
        for nombre in ['Primer paso', 'Segundo paso', 'Tercer paso', 'Preparar la mochila',
                       'Recoger el pedido', 'Lectura de madrugada', 'Encargo con fecha', 'Estudio para Estadística']:
            expect(filas.filter(has_text=nombre)).to_have_count(1)
        expect(filas.filter(has_text='Tercer paso')).to_contain_text('Hecha')
        expect(filas.filter(has_text='Lectura de madrugada')).to_contain_text('3:10 AM–3:30 AM')
        expect(filas.filter(has_text='Estudio para Estadística')).to_contain_text('6:00 PM–6:50 PM')
        expect(filas.filter(has_text='Recoger el pedido')).to_contain_text('Sin hora')
        # Tocar ▶ inicia esa actividad. El texto sigue llevando al bloque.
        def reloj(nombre):
            return indice.locator('.agc-fila').filter(has_text=nombre).locator('[data-ag-play]')

        expect(reloj('Tercer paso')).to_have_count(0)
        expect(reloj('Lectura de madrugada')).to_have_count(0)
        expect(indice.locator('button button')).to_have_count(0)
        ampliadas = {}

        def sumar_cinco(nombre, pausa):
            fila = indice.locator('.agc-fila').filter(has_text=nombre)
            mas = fila.locator('[data-ag-mas]')
            expect(mas).to_be_visible()
            assert fila.evaluate('el => el.scrollWidth <= el.clientWidth+1')
            antes = p.evaluate('window.temp.estado()')
            tocar(mas)
            ahora = p.evaluate('window.temp.estado()')
            assert ahora['id'] == antes['id'] and ahora['quedan'] == antes['quedan'] + 300, ahora
            assert bool(ahora.get('pausa')) == pausa, ahora
            expect(p.locator('#sheet-body')).to_be_hidden()

        for nombre, ref in [('Segundo paso', 'h1'), ('Encargo con fecha', 'extra'),
                            ('Estudio para Estadística', None), ('Recoger el pedido', None),
                            ('Repasar apuntes', 'obj1')]:
            boton = reloj(nombre)
            id = boton.get_attribute('data-ag-play')
            tocar(boton)
            t = p.evaluate('window.temp.estado()')
            assert t and t['id'] == id and not t.get('cad') and not t.get('pausa'), t
            if ref:
                assert t['ref'] == ref
            if nombre == 'Segundo paso':
                assert t['min'] == 2, t
            expect(p.locator('#sheet-body')).to_be_hidden()
            assert indice.evaluate('el => el.scrollWidth <= el.clientWidth+1')
            expect(boton).to_have_attribute('data-estado', 'corre')
            if nombre in ('Recoger el pedido', 'Encargo con fecha', 'Repasar apuntes'):
                sumar_cinco(nombre, pausa=False)
                ampliadas[nombre] = t['min'] + 10
            tocar(boton)
            assert p.evaluate('window.temp.estado().pausa')
            expect(boton).to_have_attribute('data-estado', 'pausa')
            if nombre in ampliadas:
                sumar_cinco(nombre, pausa=True)
            tocar(boton)
            expect(boton).to_have_attribute('data-estado', 'corre')
            assert not p.evaluate('window.temp.estado().pausa')
            if nombre == 'Repasar apuntes':
                p.evaluate('window.temp.ver()')
                expect(p.locator('#tm-ok')).to_have_count(0)
            p.evaluate('window.temp.dejar()')
        # La actividad y los extras (tarea con fecha y objetivo) conservan su duración.
        p.reload()
        expect(filas.first).to_be_hidden()
        tocar(indice.locator('summary'))
        expect(filas.first).to_be_visible()
        if es_agenda:
            expect(cab).to_have_attribute('aria-expanded', 'false')
            expect(filas.filter(has_text='Tercer paso')).to_be_hidden()
            tocar(grupo)
        for nombre, minutos in ampliadas.items():
            expect(filas.filter(has_text=nombre)).to_contain_text(f'{minutos} min')
            tocar(reloj(nombre))
            t = p.evaluate('window.temp.estado()')
            assert t['min'] == minutos and t['quedan'] == minutos * 60, t
            p.evaluate('window.temp.dejar()')
        assert calendario.evaluate('el => el.scrollWidth <= el.clientWidth+1')
        assert filas.evaluate_all('xs => xs.every(el => el.scrollWidth <= el.clientWidth+1)')
        for nombre in ['Preparar la mochila', 'Lectura de madrugada', 'Primer paso', 'Recoger el pedido']:
            b = filas.filter(has_text=nombre)
            tocar(b)
            id = b.get_attribute('data-agc-ir')
            destino = calendario.locator(f'.agc-x[data-open="{id}"],.agc-chip[data-open="{id}"]')
            expect(destino).to_be_focused()
            expect(destino).to_be_in_viewport()
        return filas

    tocar(p.locator('[data-agc-vista=cal]'))
    expect(p.locator('[data-agc-vista="cal"]')).to_have_attribute('aria-pressed', 'true')
    expect(p.locator('#ag-detalles')).to_have_attribute('aria-expanded', 'false')
    if sin_hora:
        calendario = p.locator('.agc:visible')
        control = calendario.locator('.agc-tray [data-agc-desplegar="r"]')
        paso = calendario.locator('.agc-tray .agc-chip').filter(has_text='Segundo paso')
        expect(control).to_have_attribute('aria-expanded','false')
        expect(paso).to_be_hidden()
        tocar(control)
        expect(paso).to_be_visible()
        expect(paso).to_have_text('2. Segundo paso')
        tocar(calendario.locator('.agc-dia summary'))
        tocar(calendario.locator('.agc-dia .agc-salto').filter(has_text='Segundo paso'))
        expect(paso).to_be_focused()
        assert calendario.evaluate('el => el.scrollWidth <= el.clientWidth+1')
        assert not errores, errores
        print(ancho, 'rutina sin hora, salto al paso sin desbordar', flush=True)
        p.close()
        return
    filas = comprobar()
    # La actividad que empieza tras tres pasos de dos minutos no tapa el último paso.
    assert p.locator('.agc').evaluate("""cal => {
      const rutina = cal.querySelector('.agc-b[data-agc-rut]');
      const siguiente = cal.querySelector('.agc-b[data-agc-u="vecina"]');
      return parseFloat(rutina.style.height) >= 54 && rutina.style.left !== siguiente.style.left;
    }""")
    tocar(filas.filter(has_text='Preparar la mochila'))
    bloque = p.locator('[data-agc-u="noche"]')
    expect(bloque).to_have_attribute('data-agc-s', '1260')
    asa = bloque.locator('[data-agc-asa]')
    if not movil:
        a = asa.bounding_box()
        x, y = a['x'] + a['width']/2, a['y'] + a['height']/2
        p.mouse.move(x, y)
        p.mouse.down()
        p.mouse.move(x, y-72, steps=8)
        p.mouse.up()
        expect(bloque).to_have_attribute('data-agc-s', '1230')
        expect(filas.filter(has_text='Preparar la mochila')).to_contain_text('8:30 PM–8:50 PM')
    expect(p.locator('[data-ag-pest="habito"]')).to_be_hidden()
    tocar(p.locator('#ag-detalles'))
    expect(p.locator('#ag-detalles')).to_have_attribute('aria-expanded', 'true')
    tocar(p.locator('.ag-ver-filtros'))
    tocar(p.locator('[data-ag-pest="habito"]'))
    expect(filas.filter(has_text='Encargo con fecha')).to_have_count(0)
    expect(filas.filter(has_text='Segundo paso')).to_have_count(1)
    tocar(p.locator('[data-ag-pest="todo"]'))
    expect(filas.filter(has_text='Encargo con fecha')).to_have_count(1)
    tocar(p.locator('#ag-detalles'))
    expect(p.locator('.ag-ver-filtros')).to_be_hidden()
    p.reload()
    expect(filas.filter(has_text='Estudio para Estadística')).to_have_count(1)
    p.goto(APP + 'caldia')
    filas = comprobar()
    tocar(p.locator('[data-cd-f="habito"]'))
    expect(filas.filter(has_text='Preparar la mochila')).to_have_count(0)
    expect(filas.filter(has_text='Segundo paso')).to_have_count(1)
    tocar(p.locator('[data-cd-f=""]'))
    expect(filas.filter(has_text='Preparar la mochila')).to_have_count(1)
    if ancho == 390:
        # Volver a Calendario después de iniciar el reloj en otra vista.
        boton = '.agc-dia [data-ag-play="noche"]'
        def abrir_vista(nombre):
            tocar(p.locator('#buscar-opciones'))
            campo = p.locator('#buscar-opciones-campo')
            campo.fill(nombre)
            campo.press('Enter')
        abrir_vista('Agenda')
        tocar(p.locator('#view-agenda .agc-dia summary'))
        tocar(p.locator('#view-agenda ' + boton))
        abrir_vista('Calendario')
        expect(p.locator('#view-caldia ' + boton)).to_have_attribute('data-estado', 'corre')
        p.evaluate('window.temp.dejar()')
    tocar(p.locator('[data-cd-ir="1"]'))
    expect(p.locator('#view-caldia .agc-dia [data-ag-play]')).to_have_count(0)
    if ancho == 390:
        # El hábito anterior queda visible aunque le siga una rutina cerrada.
        p.goto(APP + 'agenda')
        p.evaluate("""() => {
          const h=state.habits.find(x=>x.id==='h0');
          state.habits.push({id:'externo',nombre:'Actividad previa',modo:'check',meta:1,
            dias:h.dias,horas:['06:12'],duracionesHora:{'06:12':15},creado:today(),beneficios:[],contras:[]});
          h.despues='externo';
          save();
        }""")
        p.reload()
        anterior = p.locator('.agc-b').filter(has_text='Actividad previa')
        expect(anterior.locator('.agc-tt').first).to_have_text('Actividad previa')
        rutina = p.locator('.agc-b[data-agc-rut="Rutina de la mañana"]')
        expect(rutina).to_have_attribute('data-agc-s','387')
        expect(rutina.locator('.agc-s').first).to_be_hidden()
        tocar(rutina.locator('[data-agc-desplegar]'))
        expect(rutina.locator('.agc-tt')).to_have_text(['1. Primer paso','2. Segundo paso','3. Tercer paso'])
    assert not errores, errores
    print(ancho, 'día completo, estudio, tareas, pasos cortos, saltos y filtros', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which('chromium'))
        try:
            probar(browser, 320, sin_hora=True)
            for ancho in [320,390,1280]:
                probar(browser, ancho)
        finally:
            browser.close()
