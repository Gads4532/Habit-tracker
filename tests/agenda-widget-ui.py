"""Agenda de Android. Se simulan el teléfono, la cuenta y todo el tráfico."""
from datetime import date, timedelta
from pathlib import Path
from shutil import which
from urllib.parse import urlparse

from playwright.sync_api import expect, sync_playwright


ROOT = Path(__file__).resolve().parents[1]
APP = 'https://app.test/?v=agenda'
HTML = (ROOT / 'index.html').read_bytes()
PLAN = (ROOT / 'plan-avisos.mjs').read_bytes()
HOY = date(2026, 12, 31)


def responder(r):
    ruta = urlparse(r.request.url)
    if ruta.netloc == 'app.test' and ruta.path == '/':
        return r.fulfill(body=HTML, content_type='text/html')
    if ruta.path == '/plan-avisos.mjs':
        return r.fulfill(body=PLAN, content_type='text/javascript')
    return r.fulfill(json=[] if '/rest/v1/' in ruta.path else {})


def abrir(browser, ancho, permiso=True):
    p = browser.new_page(viewport={'width': ancho, 'height': 820}, has_touch=True, is_mobile=True,
                         timezone_id='America/Caracas', service_workers='block',
                         user_agent='Android OrgPersonalAndroid/1.0', color_scheme='dark')
    p.set_default_timeout(7000)
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.route('**/*', responder)
    p.clock.set_fixed_time('2026-12-31T09:00:00-04:00')
    p.add_init_script("""
        window.permiso = %s;
        window.peticiones = 0;
        window.fijadas = 0;
        window.avisos = {};
        window.OrgAndroid = {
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
          avisoExacto:() => true, configurarDesconexion:() => true,
          programarAviso:(id,t,titulo,body) => { avisos[id] = {t,titulo,body}; },
          cancelarAviso:id => { delete avisos[id]; }, avisoDado:() => false
        };
        window.leerAgenda = () => JSON.parse(sessionStorage.agenda || 'null');
    """ % ('true' if permiso else 'false'))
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
    p.locator('#at-abrir').tap()
    expect(p.locator('#at-panel')).to_be_visible()
    assert p.locator('#at-panel').evaluate('e => e.scrollWidth <= e.clientWidth+1')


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


if __name__ == '__main__':
    with sync_playwright() as pw, pw.chromium.launch(executable_path=which('chromium')) as browser:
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
        expect(p.locator('#at-panel a[href$=".apk"]')).to_be_visible()
        assert not errores, errores
        p.close()
        print('Enlace directo, colocación manual, borrador y versión anterior')
