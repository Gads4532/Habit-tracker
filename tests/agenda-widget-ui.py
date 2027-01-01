"""Agenda de Android. Se simulan el teléfono, la cuenta y todo el tráfico."""
from datetime import date, datetime, timedelta
from pathlib import Path
from shutil import which
from urllib.parse import unquote, urlparse

from playwright.sync_api import expect, sync_playwright


ROOT = Path(__file__).resolve().parents[1]
APP = 'https://app.test/?v=agenda'
HTML = (ROOT / 'index.html').read_bytes()
PLAN = (ROOT / 'plan-avisos.mjs').read_bytes()
HOY = date(2026, 12, 31)
CHROME_ANDROID = ('Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 '
                  '(KHTML, like Gecko) Chrome/133.0.0.0 Mobile Safari/537.36')


def responder(r):
    ruta = urlparse(r.request.url)
    if ruta.netloc == 'app.test' and ruta.path == '/':
        return r.fulfill(body=HTML, content_type='text/html')
    if ruta.path == '/plan-avisos.mjs':
        return r.fulfill(body=PLAN, content_type='text/javascript')
    return r.fulfill(json=[] if '/rest/v1/' in ruta.path else {})


def abrir(browser, ancho, permiso=True, *, ua='Android OrgPersonalAndroid/1', puente=True, pwa=False):
    p = browser.new_page(viewport={'width': ancho, 'height': 820}, has_touch=True, is_mobile=True,
                         timezone_id='America/Caracas', service_workers='block',
                         user_agent=ua, color_scheme='dark')
    p.set_default_timeout(7000)
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.route('**/*', responder)
    p.clock.set_fixed_time('2026-12-31T09:00:00-04:00')
    if pwa:
        p.add_init_script("""
            const media = window.matchMedia.bind(window);
            window.matchMedia = query => {
              const lista = media(query);
              if (query.includes('display-mode')) {
                Object.defineProperty(lista, 'matches', {value:query.includes('standalone')});
              }
              return lista;
            };
        """)
    p.add_init_script("""
        window.permiso = %s;
        window.peticiones = 0;
        window.fijadas = 0;
        window.avisos = {};
        window.puentePrueba = {
          agendaTelefono(json) {
            if (!json) sessionStorage.limpiezas = Number(sessionStorage.limpiezas || 0) + 1;
            sessionStorage.agenda = json;
            return true;
          },
          fijarAgenda:() => { fijadas++; return true; },
          avisosPermitidos:() => permiso, canalAgendaPermitido:() => true, canalActividadPermitido:() => true,
          canalSuenoPermitido:() => true, canalDesconexionPermitido:() => true,
          activarAgenda:resumen => { peticiones++; window.canalSolicitado = resumen; },
          activarAvisos:() => { peticiones++; },
          ajustesNotificaciones:canal => { window.ajusteAbierto = canal; return true; },
          avisoExacto:() => true, configurarDesconexion:() => true,
          programarAviso:(id,t,titulo,body) => { avisos[id] = {t,titulo,body}; },
          cancelarAviso:id => { delete avisos[id]; }, avisoDado:() => false
        };
        if (%s) window.OrgAndroid = puentePrueba;
        window.leerAgenda = () => JSON.parse(sessionStorage.agenda || 'null');
    """ % (str(permiso).lower(), str(puente).lower()))
    p.goto(APP)
    return p, errores


def preparar(p):
    p.evaluate("""() => {
      const dias = [0,1,2,3,4,5,6], e = state.enfoque, a = e.agendaHoy;
      state.habits = [{id:'r',rutina:true,nombre:'Preparación'}, ...['Preparar material','Leer','Caminar']
        .map((nombre,i) => ({id:'h'+i,nombre,padre:i<2?'r':'',orden:i,modo:'check',meta:1,dias,
          horas:[['07:00','07:10','13:25'][i]],min:10,sinAviso:i===2,creado:today(),
          minima:'Detalle privado del hábito',beneficios:[],contras:[]}))];
      state.tareas.items.push({id:'informe',titulo:'Enviar informe',fecha:today(),
        hora:'14:15',min:25,lista:'inbox',repite:'diaria',hecha:false});
      e.consistencias = [{id:'lectura',t:'Cerrar la lectura',tipo:'antes',hora:'21:30',
        dias,aviso:false,creado:today()}];
      a.organizado = Date.now();
      a.ocultos = ['sueno:bajar'];
      a.items = [
        {id:'clase',tipo:'libre',t:'Repasar álgebra',cat:'estudio',estL:1,h:'09:45',min:45},
        {id:'arte',tipo:'libre',t:'Dibujar',h:'',min:15},
        {id:'texto',tipo:'libre',t:'Documento extenso ' + 'con detalles '.repeat(40),h:'17:00',min:25},
        {id:'cafe',tipo:'libre',t:'Desayunar',h:'08:00',min:20,hecho:true}
      ];
      e.agendaPlan = {fecha:'2027-01-01',organizado:Date.now(),items:[
        {id:'tren',tipo:'libre',t:'Tomar el tren',h:'06:15',min:30}
      ]};
      save();
      renderAll();
    }""")


def comprobar_dias(p):
    p.wait_for_function("leerAgenda()?.dias[0].filas.some(f => f.titulo.includes('Dibujar'))")
    agenda = p.evaluate('leerAgenda()')
    assert agenda['v'] == 1 and not agenda['panel']
    dias = agenda['dias']
    assert [d['fecha'] for d in dias] == [(HOY + timedelta(days=i)).isoformat() for i in range(7)]
    filas = dias[0]['filas']
    for titulo in ('Preparar material', 'Leer', 'Caminar', 'Enviar informe', 'Repasar álgebra',
                   'Dibujar', 'Desayunar', 'Cerrar la lectura', 'Documento extenso'):
        assert sum(titulo in f['titulo'] for f in filas) == 1, (titulo, filas)
    for d in dias:
        for f in d['filas']:
            assert 0 < len(f['titulo']) <= 256 and 0 < len(f['tipo']) <= 100
            assert type(f['min']) is int and 0 <= f['min'] <= 1440
            assert isinstance(f['hecha'], bool)
    assert not any('Tomar el tren' in f['titulo'] for f in filas)
    assert any('Tomar el tren' in f['titulo'] and f['hora'] == '06:15' for f in dias[1]['filas'])
    assert any('Desayunar' in f['titulo'] and f['hecha'] for f in filas)
    assert any('Dibujar' in f['titulo'] and not f['hora'] for f in filas)
    assert any('Repasar álgebra' in f['titulo'] and f['min'] == 45 for f in filas)
    assert 'Detalle privado' not in p.evaluate('sessionStorage.agenda')
    assert p.evaluate("!peticiones && !fijadas && !Object.keys(avisos).some(k => k.startsWith('agenda|'))")


def comprobar_edicion(p):
    p.locator('#ag-detalles').tap()
    p.locator('[aria-controls="ag-util-opciones"]').tap()
    p.locator('[data-widget-telefono]').tap()
    expect(p.locator('#at-anadir')).to_be_visible()
    p.locator('#at-cerrar').tap()
    p.locator('[data-ag-hoy]').tap()
    p.locator('.ag-ver-filtros').tap()
    p.locator('[data-ag-pest="habito"]').tap()
    expect(p.locator('.ag-tablero [data-id="clase"]')).to_have_count(0)
    p.evaluate("""() => {
      const a = state.enfoque.agendaHoy;
      Object.assign(a.items.find(i => i.id === 'clase'), {h:'10:40', min:55});
      a.items.find(i => i.id === 'arte').hecho = true;
      save();
    }""")
    p.wait_for_function("""() => {
      const filas = leerAgenda().dias[0].filas;
      return filas.some(f => f.titulo.includes('Repasar álgebra') && f.hora === '10:40' && f.min === 55)
          && filas.some(f => f.titulo.includes('Dibujar') && f.hecha);
    }""")
    p.locator('[data-agd="1"]').first.tap()
    expect(p.locator('#ag-detalles')).to_be_hidden()
    p.evaluate('window.opAbrirAgendaHoy()')
    expect(p.locator('#ag-tablero-hoy')).to_be_visible()


def panel(p):
    p.locator('#av-campana').tap()
    if not p.locator('#at-panel').is_visible():
        p.locator('#at-abrir').tap()
    expect(p.locator('#at-panel')).to_be_visible()
    assert p.locator('#at-panel').evaluate('e => e.scrollWidth <= e.clientWidth+1')


def comprobar_acceso(browser):
    # La APK conserva los métodos nativos aunque el navegador omita el sufijo de la app.
    p, errores = abrir(browser, 320, ua=CHROME_ANDROID)
    panel(p)
    expect(p.locator('#at-panel a[href$=".apk"]')).to_be_hidden()
    p.locator('#at-anadir').tap()
    assert p.evaluate('fijadas === 1 && peticiones === 0 && leerAgenda()?.dias.length === 7')
    p.locator('#at-avisos').tap()
    expect(p.locator('#at-personalizar')).to_be_visible()
    p.locator('#at-cerrar').tap()
    p.evaluate('window.opAbrirAgendaTelefono()')
    expect(p.locator('#at-avisos')).to_be_checked()
    expect(p.locator('#at-anadir')).to_be_visible()
    assert not errores, errores
    p.close()

    # El puente llega después del primer render. Reintentar debe conservar el borrador.
    p, errores = abrir(browser, 390, puente=False)
    p.locator('#av-campana').tap()
    p.locator('#av-texto').fill('Recordatorio en curso')
    p.locator('#at-abrir').tap()
    expect(p.locator('#at-panel a[href$=".apk"]')).to_be_hidden()
    expect(p.locator('#at-anadir')).to_be_hidden()
    p.locator('#at-reintentar').tap()
    expect(p.locator('#at-reintentar')).to_be_visible()
    p.evaluate('window.OrgAndroid = puentePrueba')
    p.locator('#at-reintentar').tap()
    p.locator('#at-anadir').tap()
    assert p.evaluate('fijadas === 1 && peticiones === 0')
    p.locator('#at-volver').tap()
    expect(p.locator('#av-texto')).to_have_value('Recordatorio en curso')
    p.evaluate('delete window.OrgAndroid')
    p.locator('#at-abrir').tap()
    expect(p.locator('#at-reintentar')).to_be_visible()
    p.evaluate('window.OrgAndroid = puentePrueba; window.opActualizarAvisos()')
    expect(p.locator('#at-anadir')).to_be_visible()
    expect(p.locator('#at-panel')).to_have_count(1)
    p.locator('#at-volver').tap()
    expect(p.locator('#av-texto')).to_have_value('Recordatorio en curso')
    assert not errores, errores
    p.close()

    # Ni Chrome ni el acceso instalado desde Chrome saben si también está la APK.
    for pwa in (False, True):
        p, errores = abrir(browser, 320, ua=CHROME_ANDROID, puente=False, pwa=pwa)
        if pwa:
            preparar(p)
        panel(p)
        expect(p.locator('#at-panel a[href$=".apk"]')).to_be_hidden()
        expect(p.locator('#at-panel')).to_contain_text('Organización Personal')
        expect(p.locator('#at-panel')).to_contain_text('Widgets')
        expect(p.locator('#at-panel')).to_contain_text('La barra 24/7 y su notificación requieren la app de Android')
        expect(p.locator('#mw-control')).to_have_count(0)
        expect(p.locator('#at-anadir')).to_be_hidden()
        expect(p.locator('#at-ajustes')).to_be_visible()
        enlace = p.locator('#at-abrir-app')
        expect(enlace).to_be_visible()
        inicio, destino = enlace.get_attribute('href').split('S.browser_fallback_url=')
        assert inicio == ('intent://agenda/telefono#Intent;scheme=organizacionpersonal;'
                          'package=io.github.gads4532.organizacion;')
        assert destino.endswith(';end')
        vuelta = unquote(destino[:-4])
        assert vuelta == 'https://gads4532.github.io/Habit-tracker/?v=agenda&avisos=agenda&android=manual'
        if pwa:
            p.locator('#at-personalizar').tap()
            tareas = p.locator('#at-tipos [data-at-tipo="tarea"] select')
            tareas.select_option('-1')
            p.reload()
            panel(p)
            p.locator('#at-personalizar').tap()
            expect(tareas).to_have_value('-1')
            p.locator('#at-volver').tap()
            p.locator('#av-historial').tap()
            expect(p.locator('#av-lista')).to_contain_text('Repasar álgebra')
            expect(p.locator('#av-lista')).not_to_contain_text('Enviar informe')
        else:
            p.locator('#at-ajustes').tap()
            expect(p.locator('#av-app')).to_be_visible()
            # Si el teléfono no resolvió el enlace, la ayuda no debe volver a enviarlo a la app.
            p.goto('https://app.test/?' + urlparse(vuelta).query)
            expect(p.locator('#at-panel')).to_be_visible()
            expect(p.locator('#at-panel')).to_contain_text('Widgets')
            expect(p.locator('#at-abrir-app, #at-panel a[href$=".apk"]')).to_have_count(0)
        assert p.evaluate('!peticiones && !fijadas && !leerAgenda()')
        assert not errores, errores
        p.close()


def comprobar_panel(p):
    panel(p)
    p.locator('#at-anadir').tap()
    assert p.evaluate('fijadas === 1 && peticiones === 0')
    p.locator('#at-visible').tap()
    p.wait_for_function("leerAgenda()?.panel === true")
    assert not p.evaluate("Object.keys(avisos).some(k => k.startsWith('agenda|'))")
    p.locator('#at-avisos').tap()
    p.wait_for_function("Object.values(avisos).some(a => a.body.includes('Enviar informe'))")
    p.reload()
    panel(p)
    for selector in ('#at-visible', '#at-avisos'):
        expect(p.locator(selector)).to_be_checked()
    p.locator('#at-avisos').tap()
    p.wait_for_function("!Object.values(avisos).some(a => a.body.includes('Enviar informe'))")
    assert p.evaluate('leerAgenda().panel')
    p.locator('#at-visible').tap()
    p.wait_for_function("leerAgenda()?.panel === false")
    p.locator('#at-volver').tap()
    expect(p.locator('#av-personal')).to_be_visible()
    p.locator('#av-vuelve').tap()


def comprobar_personalizacion(p):
    preparar(p)
    p.evaluate("""() => {
      state.tareas.items.push({id:'presupuesto',titulo:'Calcular presupuesto',fecha:today(),
        hora:'15:45',min:20,lista:'inbox',hecha:false});
      save();
      renderAll();
    }""")
    p.wait_for_function("leerAgenda()?.dias[0].filas.some(f => f.titulo.includes('Calcular presupuesto'))")
    panel(p)
    p.locator('#at-visible').tap()
    p.wait_for_function('leerAgenda()?.panel')
    widget = p.evaluate('leerAgenda()')
    p.evaluate("""() => {
      OrgAndroid.programarAviso('timer-prueba',Date.now()+900000,'Temporizador','Pausa');
      OrgAndroid.programarAviso('agenda|personal-prueba',Date.now()+1200000,'Personal','Llamar');
    }""")
    otras = p.evaluate("Object.entries(avisos).filter(([id]) => id.endsWith('-prueba'))")

    def comprobar_hora(nombre, hora=None):
        # Comparamos los avisos entregados al puente, incluidos los cambios y cancelaciones.
        esperadas = []
        if hora:
            instante = datetime.fromisoformat(f'{HOY}T{hora}:00-04:00')
            esperadas.append(int(instante.timestamp() * 1000))
        p.wait_for_function("""([nombre, esperadas]) => {
          const horas = Object.values(avisos).filter(a => a.body.includes(nombre)).map(a => a.t);
          return JSON.stringify(horas) === JSON.stringify(esperadas);
        }""", arg=[nombre, esperadas])

    p.locator('#at-avisos').tap()
    comprobar_hora('Calcular presupuesto', '15:45')
    expect(p.locator('#at-sistema')).to_be_visible()
    p.locator('#at-personalizar').tap()
    antes = p.locator('#at-antes')
    tareas = p.locator('#at-tipos [data-at-tipo="tarea"] select')
    elementos = p.locator('#at-elementos [data-at-elemento]')
    presupuesto = elementos.filter(has_text='Calcular presupuesto').locator('select')
    expect(antes).to_be_visible()
    assert p.locator('#at-panel').evaluate('e => e.scrollWidth <= e.clientWidth+1')
    p.locator('#at-ver-elementos').tap()
    expect(presupuesto).to_be_visible()
    expect(elementos).to_have_count(len(widget['dias'][0]['filas']))
    assert p.locator('#at-panel').evaluate('e => e.scrollWidth <= e.clientWidth+1')
    for selector in (antes, tareas, presupuesto):
        opciones = selector.locator('option').evaluate_all('xs => xs.map(x => x.value)')
        assert {'-1', '0', '5', '10', '15', '30', '60'}.issubset(opciones)
    expect(tareas).to_have_value('')
    expect(presupuesto).to_have_value('')
    p.locator('#at-ver-tipos').tap()
    antes.select_option('15')
    comprobar_hora('Calcular presupuesto', '15:30')
    comprobar_hora('Repasar álgebra', '09:30')
    comprobar_hora('Caminar')
    comprobar_hora('Cerrar la lectura')
    tareas.select_option('-1')
    comprobar_hora('Calcular presupuesto')
    comprobar_hora('Enviar informe')
    comprobar_hora('Repasar álgebra', '09:30')
    p.locator('#at-ver-elementos').tap()
    caminar = elementos.filter(has_text='Caminar').locator('select')
    caminar.select_option('0')
    comprobar_hora('Caminar', '13:25')
    caminar.select_option('')
    comprobar_hora('Caminar')
    elementos.filter(has_text='Dibujar').locator('select').select_option('5')
    comprobar_hora('Dibujar')
    presupuesto.select_option('30')
    comprobar_hora('Calcular presupuesto', '15:15')
    comprobar_hora('Enviar informe')
    p.locator('#at-ver-tipos').tap()
    tareas.select_option('10')
    comprobar_hora('Enviar informe', '14:05')
    comprobar_hora('Calcular presupuesto', '15:15')
    p.locator('#at-ver-elementos').tap()
    presupuesto.select_option('-1')
    comprobar_hora('Calcular presupuesto')
    presupuesto.select_option('')
    comprobar_hora('Calcular presupuesto', '15:35')
    p.locator('#at-ver-tipos').tap()
    tareas.select_option('')
    comprobar_hora('Calcular presupuesto', '15:30')
    antes.select_option('-1')
    comprobar_hora('Calcular presupuesto')
    comprobar_hora('Repasar álgebra')
    tareas.select_option('5')
    comprobar_hora('Calcular presupuesto', '15:40')
    p.locator('#at-ver-elementos').tap()
    presupuesto.select_option('60')
    comprobar_hora('Calcular presupuesto', '14:45')
    assert p.evaluate('leerAgenda()') == widget
    assert p.evaluate("Object.entries(avisos).filter(([id]) => id.endsWith('-prueba'))") == otras
    assert not p.evaluate('window.ajusteAbierto || peticiones')
    p.locator('#at-sistema').tap()
    assert p.evaluate("window.ajusteAbierto === 'todos'")
    p.locator('#at-canales summary').tap()
    for canal in ('agenda', 'resumen', 'sueno', 'desconexion', 'temporizador'):
        p.locator(f'[data-at-canal="{canal}"]').tap()
        assert p.evaluate('window.ajusteAbierto') == canal

    p.reload()
    panel(p)
    p.locator('#at-personalizar').tap()
    expect(antes).to_have_value('-1')
    expect(tareas).to_have_value('5')
    p.locator('#at-ver-elementos').tap()
    expect(presupuesto).to_have_value('60')
    comprobar_hora('Calcular presupuesto', '14:45')
    comprobar_hora('Repasar álgebra')
    p.locator('#at-cerrar').tap()
    p.evaluate("""() => {
      state.tareas.items.find(t => t.id === 'presupuesto').hora = '16:20';
      save();
      renderAll();
    }""")
    comprobar_hora('Calcular presupuesto', '15:20')
    p.wait_for_function("""leerAgenda().dias[0].filas.some(f =>
      f.titulo.includes('Calcular presupuesto') && f.hora === '16:20')""")
    panel(p)
    p.locator('#at-avisos').tap()
    comprobar_hora('Calcular presupuesto')
    assert p.evaluate('leerAgenda().panel')


def comprobar_automaticos(p):
    # A las 9, las dos citas de las próximas 24 h son las 12 de hoy y las 7 de mañana.
    p.evaluate("""() => {
      state.habits = [{id:'lectura',nombre:'Leer',modo:'check',meta:1,dias:[0,1,2,3,4,5,6],
        horas:['07:00','12:00'],min:10,creado:today(),beneficios:[],contras:[]}];
      state.enfoque.agendaHoy.organizado = Date.now();
      const personales = [{id:'nota',texto:'Llamar',fecha:today(),hora:'12:00',dias:[],desde:Date.now()}];
      const prefs = {personales,habitos:true,manana:false,agenda:false,planes:false,
        constantes:false,proyectos:false,mediodia:false,noche:false,semana:false};
      localStorage.setItem(claveCuenta('rumbo-avisos'),
        JSON.stringify({on:true,modo:'android',prefs,desde:Date.now()}));
      save();
      renderAll();
    }""")

    def comprobar(*horas):
        esperadas = [int(datetime.fromisoformat(f'{HOY + timedelta(days=i)}T{h}:00-04:00').timestamp() * 1000)
                     for i, h in enumerate(horas)]
        p.wait_for_function("""esperadas => {
          const filas = Object.entries(avisos).filter(([id]) => id.includes('lectura'));
          return filas.length === esperadas.length && esperadas.every(t => filas.some(([,a]) => a.t === t));
        }""", arg=esperadas)
        assert p.evaluate("Object.keys(avisos).filter(id => id.startsWith('agenda|personal-nota|')).length") == 1

    comprobar('12:00', '07:00')
    panel(p)
    p.locator('#at-avisos').tap()
    p.locator('#at-personalizar').tap()
    habitos = p.locator('#at-tipos [data-at-tipo="habito"] select')
    habitos.select_option('15')
    comprobar('11:45', '06:45')
    habitos.select_option('-1')
    comprobar()
    habitos.select_option('0')
    comprobar('12:00', '07:00')


def comprobar_cuentas(p):
    limpiezas = p.evaluate("Number(sessionStorage.limpiezas || 0)")
    p.evaluate("""saveAuth({uid:'00000000-0000-4000-8000-000000000001',
      access_token:'sesion-local',expires_at:4102444800000})""")
    p.wait_for_function("n => Number(sessionStorage.limpiezas) > n && !sessionStorage.agenda.includes('Dibujar')",
                        arg=limpiezas)
    p.evaluate("""() => {
      state.enfoque.agendaHoy.items.push({id:'priv',tipo:'libre',t:'Lectura privada',h:'18:00',min:12});
      save();
    }""")
    p.wait_for_function("sessionStorage.agenda.includes('Lectura privada')")
    limpiezas = p.evaluate("Number(sessionStorage.limpiezas)")
    with p.expect_navigation():
        p.evaluate('signOut()')
    assert p.evaluate("Number(sessionStorage.limpiezas)") > limpiezas
    assert 'Lectura privada' not in p.evaluate("sessionStorage.agenda || ''")


def comprobar_sueno_android(browser):
    p, errores = abrir(browser, 360, permiso=False)
    preparar(p)
    p.evaluate("""() => {
      Object.assign(OrgAndroid, {
        inicioTelefono:()=>JSON.stringify({minimalist:true,widgets:false,accesos:true,fijados:[]}),
        programarAgenda:j=>{window.loteSueno=JSON.parse(j); return true},
        avisosAgendaPendientes:()=>0
      });
      const e = state.enfoque;
      e.horaDormir='00:10';
      e.agendaHoy.ocultos = [];
      e.sueno.avisoOn = true;
      e.sueno.avisoMin = 30;
      save();renderAll();
    }""")
    p.locator('[data-ag-avisos]').tap()
    p.locator('[data-at-vista=sueno]').tap()
    switch = p.locator('#at-progresivo')
    expect(switch).not_to_be_checked()
    assert p.evaluate('peticiones') == 0
    switch.tap()
    assert p.evaluate('peticiones') == 1
    expect(p.locator('#at-sueno-permiso')).to_be_visible()
    p.evaluate("""() => {
      window.permiso=true;
      const cfg=JSON.parse(localStorage.getItem(claveCuenta('rumbo-avisos')));
      Object.assign(cfg,{agendaNativa:true,reglasAgenda:{tipos:{sueno:0}},on:true,modo:'android',
        prefs:{noche:true},desde:Date.now()});
      localStorage.setItem(claveCuenta('rumbo-avisos'),JSON.stringify(cfg));
      opActualizarAvisos();
    }""")
    expect(p.locator('#at-sueno-permiso')).to_be_hidden()
    expect(p.locator('#at-sueno-horas')).to_contain_text('11:40 PM')
    expect(p.locator('#at-sueno-horas')).to_contain_text('12:00 AM')
    expect(p.locator('#at-sueno-horas')).to_contain_text('12:10 AM')

    def horas(primera, segunda, tercera):
        esperadas = [int(datetime.fromisoformat(x + ':00-04:00').timestamp() * 1000)
                     for x in (primera, segunda, tercera)]
        p.wait_for_function("""valores=>['su|bajar','su|previo','su|cama'].every(
          (k,i)=>avisos[k]?.t===valores[i])""",arg=esperadas)

    horas('2026-12-31T23:40','2027-01-01T00:00','2027-01-01T00:10')
    assert p.evaluate('leerAgenda().acostarse') == '00:10'
    p.locator('#at-sueno-min').select_option('60')
    horas('2026-12-31T23:10','2027-01-01T00:00','2027-01-01T00:10')
    assert p.evaluate('leerAgenda().anticipo') == 60
    p.locator('#at-cerrar').tap()
    p.evaluate("""() => {state.enfoque.horaDormir='22:25';save();renderAll();opActualizarAvisos()}""")
    horas('2026-12-31T21:25','2026-12-31T22:15','2026-12-31T22:25')
    p.locator('[data-ag-avisos]').tap()
    p.locator('[data-at-vista=sueno]').tap()
    expect(switch).to_be_checked()
    expect(p.locator('#at-sueno-horas')).to_contain_text('10:25 PM')
    assert p.evaluate("""!loteSueno.some(a => a.texto.includes('Bajar el ritmo')) &&
        !Object.keys(avisos).some(k => k.endsWith('|dormir'))""")
    p.locator('[data-at-vista=avisos]').tap()
    p.locator('#at-personalizar').tap()
    tipo = p.locator('#at-tipos [data-at-tipo="sueno"] select')
    tipo.select_option('-1')
    p.wait_for_function("!['su|bajar','su|previo','su|cama'].some(k=>avisos[k])")
    assert p.evaluate('!leerAgenda().acostarse')
    tipo.select_option('0')
    horas('2026-12-31T21:25','2026-12-31T22:15','2026-12-31T22:25')
    p.locator('[data-at-vista=sueno]').tap()
    switch.tap()
    p.wait_for_function("!avisos['su|previo'] && !avisos['su|cama']")
    assert not errores, errores
    p.close()


def comprobar_inicio_android(browser, ancho):
    p, errores = abrir(browser, ancho)
    preparar(p)
    p.evaluate("""() => {
      window.inicio = {minimalist:true, widgets:false, accesos:true, fijados:[],
        widgetAgenda:false, widgetPausa:false};
      window.acciones = [];
      window.flotante = 'permiso';
      window.admiteTile = true;
      window.admiteAcceso = true;
      Object.assign(OrgAndroid, {
        inicioTelefono:() => JSON.stringify(inicio),
        estadoFlotante:() => flotante,
        anadirAcceso:id => {acciones.push(id); return admiteAcceso},
        anadirAjusteAgenda:() => {acciones.push('tile'); return admiteTile},
        agendaFlotante:ver => acciones.push(ver ? 'activar' : 'quitar'),
        verAgendaRapida:() => acciones.push('ver'),
        fijarPausa:() => {fijadas++; return true}
      });
    }""")
    p.locator('[data-ag-avisos]').tap()
    p.locator('[data-at-vista=widgets]').tap()
    inicio = p.locator('#at-inicio')
    mensaje = p.locator('#at-inicio-mensaje')
    flotante = p.locator('#at-flotante')
    tile = p.locator('#at-tile')

    def cabe():
        assert p.locator('#at-panel, #at-inicio, #at-inicio button').evaluate_all(
            'els => els.every(e => e.scrollWidth <= e.clientWidth+1)')
        assert p.evaluate('document.documentElement.scrollWidth <= innerWidth+1')

    expect(inicio).to_be_visible()
    expect(inicio).to_contain_text('minimalist phone')
    expect(inicio).to_contain_text('filtro de notificaciones')
    for boton in ['#at-anadir', '#at-pausa', '#at-widget-estado']:
        expect(p.locator(boton)).to_be_hidden()
    expect(flotante).to_have_attribute('aria-pressed', 'false')
    assert p.evaluate('!peticiones && !fijadas && !acciones.length')
    cabe()

    # Android devuelve el resultado real al volver del diálogo de colocación.
    for destino in ['agenda', 'meditacion', 'pausa']:
        b = inicio.locator(f'[data-at-acceso="{destino}"]')
        b.tap()
        expect(mensaje).to_contain_text('Confirma')
        expect(b).to_be_enabled()
        p.evaluate('id => {inicio.fijados.push(id); opEstadoInicio()}', destino)
        expect(b).to_be_disabled()
    assert p.evaluate('acciones') == ['agenda','meditacion','pausa']
    assert p.evaluate('leerAgenda().dias[1].filas.some(f => f.titulo === "Tomar el tren")')
    cabe()

    # El permiso para mostrar encima de otras apps se pide solo tras tocar Activar.
    flotante.tap()
    expect(flotante).to_have_attribute('aria-pressed', 'false')
    p.evaluate("flotante = 'activo'; opEstadoInicio()")
    expect(flotante).to_have_attribute('aria-pressed', 'true')
    flotante.tap()
    p.evaluate("flotante = 'apagado'; opEstadoInicio()")
    expect(flotante).to_have_attribute('aria-pressed', 'false')
    tile.tap()
    expect(mensaje).to_contain_text('solicitud')
    p.evaluate('admiteTile = false')
    tile.tap()
    expect(mensaje).to_contain_text('Editar')
    p.locator('#at-vistazo').tap()
    assert p.evaluate('acciones.slice(3)') == ['activar','quitar','tile','tile','ver']
    assert p.evaluate('!peticiones && !fijadas')

    # Cambiar el launcher puede habilitar los widgets y quitar los accesos previos.
    p.evaluate("""() => {
      Object.assign(inicio,{minimalist:false, widgets:true, fijados:[]});
      window.admiteAcceso = false;
      window.opActualizarAvisos();
    }""")
    expect(inicio).not_to_contain_text('minimalist phone')
    expect(p.locator('#at-anadir')).to_be_visible()
    expect(p.locator('#at-pausa')).to_be_visible()
    inicio.locator('[data-at-acceso="agenda"]').tap()
    expect(mensaje).to_contain_text('No se pudo fijar')
    p.evaluate("inicio.accesos = false; flotante = ''; opEstadoInicio()")
    expect(inicio.locator('[data-at-acceso]')).to_have_count(0)
    expect(flotante).to_be_hidden()
    expect(tile).to_be_visible()
    cabe()

    # La vista nativa pide editar el día seleccionado sin desplazar la fecha al cruzar el año.
    p.evaluate("window.opAbrirAgendaDia(1)")
    expect(p.locator('#sheet')).to_be_hidden()
    fecha = p.get_by_role('navigation', name='Días de la semana').locator('[aria-pressed=true]')
    expect(fecha).to_have_attribute('data-agd-fecha', '2027-01-01')
    expect(p.get_by_role('region', name='Mañana', exact=True)).to_contain_text('Tomar el tren')
    p.evaluate("[-1, 0, '1', 2.5, 7].forEach(window.opAbrirAgendaDia)")
    assert p.evaluate('window.agDiaVer()') == '2027-01-01'
    assert not errores, errores
    p.close()


def comprobar_semana_android(browser):
    p, errores = abrir(browser, 390, permiso=False)
    p.evaluate("""() => {
      Object.assign(OrgAndroid, {
        programarAgenda:json => {window.semana = JSON.parse(json); return true},
        avisosAgendaPendientes:() => semana?.length || 0,
        avisosPersonalesPendientes:() => 0,
        widgetAgendaActivo:() => fijadas > 0,
        fijarPausa:() => {window.pausaFijada = true; return true}
      });
    }""")
    preparar(p)
    expect(p.get_by_role('navigation', name='Días de la semana').locator('button')).to_have_count(7)
    p.locator('[data-ag-avisos]').tap()
    expect(p.locator('#at-anadir')).to_be_visible()
    p.locator('#at-anadir').tap()
    p.locator('#at-pausa').tap()
    assert p.evaluate("fijadas === 1 && pausaFijada && !peticiones")
    p.locator('#at-avisos').tap()
    expect(p.locator('#at-permiso')).to_be_visible()
    assert p.evaluate('peticiones === 1')
    p.evaluate('permiso = true; window.opActualizarAvisos()')
    expect(p.locator('#at-situacion')).to_contain_text('próximos 7 días')
    expect(p.locator('#at-widget-estado')).to_contain_text('añadido')
    p.locator('#at-probar').tap()
    assert p.evaluate("avisos['agenda|prueba'].t === Date.now()+10000")
    expect(p.locator('#at-prueba-estado')).to_contain_text('pantalla de inicio')
    assert p.evaluate("""() => {
      const claves = semana.map(a => a.id);
      return claves.length === new Set(claves).size && claves.includes('agenda|2027-01-01|tren') &&
        semana.every(a => a.cuando > Date.now() && !a.texto.includes('Caminar')) &&
        semana.some(a => a.id.startsWith('agenda|2027-01-06|') && a.texto.includes('Preparar material'))
    }"""), p.evaluate('semana')
    p.locator('#at-personalizar').tap()
    p.locator('#at-tipos [data-at-tipo="habito"] select').select_option('-1')
    p.wait_for_function("!semana.some(a => a.texto.includes('Preparar material'))")
    p.locator('#at-cerrar').tap()
    p.evaluate("state.enfoque.agendaPlan.items[0].h = '08:30'; save()")
    p.wait_for_function("""semana.some(a => a.id === 'agenda|2027-01-01|tren'
      && a.cuando === Date.parse('2027-01-01T08:30:00-04:00'))""")
    assert p.evaluate("semana.filter(a => a.id.endsWith('|tren')).length === 1")
    p.locator('[data-ag-meditar]').tap()
    expect(p.locator('#meditacion')).to_be_visible()
    p.locator('#med-cerrar').tap()
    p.locator('[data-ag-avisos]').tap()
    p.locator('#at-avisos').tap()
    p.wait_for_function("semana.length === 0")
    assert p.evaluate("!!avisos['agenda|prueba']")
    assert not errores, errores
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw, pw.chromium.launch(executable_path=which('chromium')) as browser:
        for ancho in [320,390]:
            comprobar_inicio_android(browser, ancho)
        print('minimalist phone, accesos, agenda flotante, ajustes rápidos y edición desde el teléfono')
        comprobar_sueno_android(browser)
        print('Sueño progresivo, permisos, medianoche, cambios de hora y silencio')
        comprobar_semana_android(browser)
        print('Agenda y meditación desde Hoy, dos widgets y avisos de los próximos siete días')
        p, errores = abrir(browser, 320)
        preparar(p)
        comprobar_dias(p)
        comprobar_edicion(p)
        comprobar_panel(p)
        comprobar_cuentas(p)
        assert not errores, errores
        p.close()
        print('Agenda, semana, edición, panel y separación de cuentas en Android simulado')

        p, errores = abrir(browser, 390, permiso=False)
        panel(p)
        p.locator('#at-anadir').tap()
        assert p.evaluate('fijadas === 1 && peticiones === 0')
        p.locator('#at-visible').tap()
        p.wait_for_function('peticiones === 1')
        assert p.evaluate('canalSolicitado === true')
        expect(p.locator('#at-permiso')).to_be_visible()
        expect(p.locator('#at-ayuda')).to_contain_text('permisos')
        p.evaluate('window.permiso = true; window.opActualizarAvisos()')
        expect(p.locator('#at-permiso')).to_be_hidden()
        expect(p.locator('#at-ayuda')).to_be_empty()
        assert p.evaluate('leerAgenda()?.panel && peticiones === 1')
        assert not errores, errores
        p.close()
        print('Añadir el widget no pide permiso de notificaciones')

        p, errores = abrir(browser, 320)
        comprobar_personalizacion(p)
        assert not errores, errores
        p.close()
        print('Anticipo general, por tipo y por actividad, silencio, persistencia y cambio de hora')

        p, errores = abrir(browser, 390)
        comprobar_automaticos(p)
        assert not errores, errores
        p.close()
        print('Sin duplicados ni avisos silenciados de mañana, con el recordatorio personal intacto')

        p, errores = abrir(browser, 320)
        p.goto(APP + '&avisos=agenda')
        expect(p.locator('#at-panel')).to_be_visible()
        p.evaluate('OrgAndroid.fijarAgenda = () => false')
        p.locator('#at-anadir').tap()
        expect(p.locator('#at-estado')).to_contain_text('En Widgets')
        p.locator('#at-volver').tap()
        p.locator('#av-texto').fill('Recordatorio en curso')
        p.locator('#at-abrir').tap()
        p.locator('#at-volver').tap()
        expect(p.locator('#av-texto')).to_have_value('Recordatorio en curso')
        p.evaluate('delete OrgAndroid.agendaTelefono')
        p.locator('#at-abrir').tap()
        expect(p.locator('#at-panel a[href$=".apk"]')).to_be_hidden()
        expect(p.locator('#at-reintentar')).to_be_visible()
        expect(p.locator('#at-avisos')).to_be_visible()
        assert not errores, errores
        p.close()
        print('Enlace directo, colocación manual, borrador y versión anterior')

        comprobar_acceso(browser)
        print('APK sin identificador, conexión tardía, Chrome y acceso desde la pantalla de inicio')
