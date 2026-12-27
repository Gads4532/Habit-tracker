"""Patrones en Android. Sin teléfono, red, permisos ni datos de cuentas reales."""
from pathlib import Path
from runpy import run_path
from shutil import which

from playwright.sync_api import expect, sync_playwright


widgets = run_path(str(Path(__file__).with_name('mis-widgets-ui.py')))
agenda = widgets['agenda']
NUEVOS = ['areas', 'reto', 'medibles', 'evitar', 'diario', 'precision', 'historial', 'anual']
BASE = ['agenda', 'habitos', 'tareas', 'estudio', 'metas', 'meditacion', 'sueno', 'pausa']


def conectar(p):
    widgets['conectar_continuos'](p)
    p.evaluate("""() => {
        OrgAndroid.widgetsPatrones = () => true;
        opActualizarAvisos();
    }""")


def preparar(p):
    agenda['preparar'](p)
    # No se reemplaza el cálculo de las estadísticas. Un día omitido y un día
    # anterior al alta no deben aparecer como faltas.
    assert p.evaluate("""() => {
        const h = state.habits.find(h=>h.id==='h2');
        h.creado='2026-12-26';
        state.log.h2 = {'2026-12-26':'full','2026-12-27':'skip','2026-12-29':'full','2026-12-31':'full'};
        const datos = {
          ['diario:dia:'+today()]:{valor:4,pares:[{p:'Pregunta',r:'Apunte confidencial'}]}
        };
        for (const n of [1,2,3,4]) {
            const id='objetivo-'+n;
            datos['metas:g:'+id]={id,t:'Proyecto confidencial '+n,a:0,b:100,u:'km',area:'cuerpo',
              vinc:[],auto:[],inicio:'2026-12-01',fin:'2027-01-30'};
            datos['metas:p:'+id+':1']={d:today(),v:n*25};
        }
        const ok=PT.write(datos);
        PT.ir('areas');
        return ok;
    }""")


def tipo(p, nombre):
    return p.locator(f'[data-mw-tipo="{nombre}"]')


def verificar_resumen(p):
    datos = p.evaluate('leerAgenda().patrones')
    assert set(datos) == set(NUEVOS + ['fecha']), datos
    assert datos['fecha'] == '2026-12-31'
    assert all(isinstance(v, str) and 0 < len(v) <= 100 for v in datos.values())
    assert datos['diario'] == 'Día registrado'
    assert datos['anual'] == '2026 · Día 365 de 365 · 100 %'
    assert '60 %' in datos['precision'] and '3 de 5' in datos['precision'], datos
    assert datos['historial'].replace(' ', '') == '·✓·×✓×✓', datos
    assert 'confidencial' not in str(datos) and 'objetivo-' not in str(datos)
    assert 'Caminar' not in str(datos) and 'h2' not in str(datos)
    assert p.evaluate("!sessionStorage.agenda.includes('confidencial')")
    assert p.evaluate('!peticiones && !fijadas')
    return datos


def seleccionar(p):
    p.locator('[data-pt-widgets]').tap()
    expect(p.locator('#mw-opciones')).to_be_visible()
    expect(p.locator('#mw-pt')).to_be_hidden()
    expect(p.locator('#mw-fijar')).to_be_hidden()  # minimalist no admite fijar widgets clásicos
    for nombre in BASE + NUEVOS:
        expect(tipo(p, nombre)).to_be_visible()
    for nombre in ['agenda', 'metas'] + NUEVOS:
        tipo(p, nombre).tap()
        expect(tipo(p, nombre)).to_have_attribute('aria-pressed', 'true')
    assert p.evaluate('leerAgenda().widgets') == ['agenda', 'metas'] + NUEVOS
    assert p.evaluate('leerAgenda().patrones.medibles') == '1 de 4 alcanzadas'
    habit = p.locator('#mw-pt-hab')
    expect(habit.locator('option[value="r"]')).to_have_count(0)
    habit.select_option('h2')
    dias = p.locator('#mw-pt-dias')
    expect(dias).to_have_value('14')
    dias.select_option('30')
    assert p.evaluate("leerAgenda().patrones.historial.replaceAll(' ','').length") == 30
    dias.select_option('7')
    objetivos = p.locator('[data-mw-meta]')
    expect(objetivos).to_have_count(4)
    for i in [3, 0, 1]:
        objetivos.nth(i).check()
    expect(objetivos.nth(2)).to_be_disabled()
    resumen = verificar_resumen(p)
    assert resumen['medibles'].split() == 'Meta 1 · 100 % Meta 2 · 25 % Meta 3 · 50 %'.split(), resumen
    objetivos.nth(0).uncheck()
    expect(objetivos.nth(2)).to_be_enabled()
    tipo(p, 'medibles').tap()
    assert p.evaluate("!('medibles' in leerAgenda().patrones)")
    dias.select_option('14')
    dias.select_option('7')
    tipo(p, 'medibles').tap()
    expect(objetivos.nth(3)).to_be_checked()
    assert p.evaluate('!acciones.length')
    widgets['comprobar_ancho'](p)


def accesos(p):
    menu = p.locator('#mw-accesos summary')
    expect(menu).to_contain_text('minimalist phone')
    menu.tap()
    for nombre in BASE + NUEVOS + ['elegidas']:
        acceso = p.locator(f'[data-mw-acceso="{nombre}"]')
        expect(acceso).to_be_enabled()
        expect(acceso).not_to_contain_text('undefined')
    for nombre in ['precision', 'historial', 'anual', 'medibles', 'elegidas']:
        acceso = p.locator(f'[data-mw-acceso="{nombre}"]')
        acceso.tap()
        assert p.evaluate('acciones.at(-1)') == nombre
        expect(acceso).to_be_enabled()  # Hasta que el launcher confirme la colocación.
        p.evaluate('id=>{inicio.fijados.push(id); opEstadoInicio()}', nombre)
        expect(acceso).to_be_disabled()
    assert p.evaluate('!peticiones && !fijadas')
    p.evaluate('Object.assign(inicio,{minimalist:false,widgets:true,fijados:[]});opEstadoInicio()')
    expect(menu).to_have_text('Accesos por apartado')
    expect(p.locator('[data-mw-acceso="anual"]')).to_be_enabled()
    p.locator('#mw-fijar').tap()
    assert p.evaluate('acciones.at(-1)') == 'fijar'
    widgets['comprobar_ancho'](p)


def recargar(p):
    p.reload()
    conectar(p)
    p.evaluate('opAbrirMisWidgets()')
    expect(p.locator('#mw-pt-hab')).to_have_value('h2')
    expect(p.locator('#mw-pt-dias')).to_have_value('7')
    expect(p.locator('[data-mw-meta]:checked')).to_have_count(2)
    p.wait_for_function('leerAgenda()?.patrones?.medibles')
    assert verificar_resumen(p)['medibles'].split() == 'Meta 1 · 100 % Meta 2 · 50 %'.split()
    p.locator('#mw-pt-todas').tap()
    assert p.evaluate('leerAgenda().patrones.medibles') == '1 de 4 alcanzadas'
    expect(p.locator('[data-mw-meta]:checked')).to_have_count(0)
    for nombre in NUEVOS:
        tipo(p, nombre).tap()
    expect(p.locator('#mw-pt')).to_be_hidden()
    assert p.evaluate('leerAgenda().widgets') == ['agenda', 'metas']
    assert p.evaluate('leerAgenda().patrones') == {'fecha': '2026-12-31'}
    for nombre in ['precision', 'historial', 'anual']:
        tipo(p, nombre).tap()
    p.locator('#at-cerrar').tap()


def abrir_destinos(p):
    assert not p.evaluate("opAbrirPatrones('sitio/desconocido')")
    for destino in ['reto', 'metas', 'evitar', 'diario', 'areas']:
        assert p.evaluate('k=>opAbrirPatrones(k)', destino)
        expect(p.locator('#pt-' + destino)).to_be_visible()
        assert p.evaluate('PT.dia() === today()')
        if destino != 'areas':
            p.locator('[data-pt-fecha="-1"]').tap()
            assert p.evaluate('PT.dia()') == '2026-12-30'
    p.goto('https://app.test/?v=patrones&pt=diario')
    expect(p.locator('#pt-diario')).to_be_visible()


def compatibilidad(p):
    p.clock.set_fixed_time('2027-01-01T10:00:00-04:00')
    p.reload()
    conectar(p)
    p.evaluate('opAbrirMisWidgets()')
    p.wait_for_function("leerAgenda()?.patrones?.fecha==='2027-01-01'")
    assert 'Día 1 de 365' in p.evaluate('leerAgenda().patrones.anual')
    assert p.evaluate("PT.widgetDetalles(['anual'],'2024-12-31').anual") == '2024 · Día 366 de 366 · 100 %'
    # La Agenda y sus avisos deben seguir disponibles aunque no se pueda calcular Patrones.
    p.evaluate("() => { PT.telefono=()=>{throw Error('simulado')} }")
    p.locator('#mw-panel').tap()
    assert p.evaluate("acciones.at(-1)==='panel'")
    assert p.evaluate('leerAgenda().widgets') == ['agenda', 'metas']
    assert p.evaluate("!leerAgenda().patrones && leerAgenda().dias.length===7")
    p.reload()
    widgets['conectar_continuos'](p)
    p.evaluate("PT.ir('areas')")
    p.locator('[data-pt-widgets]').tap()
    expect(tipo(p, 'precision')).to_have_count(0)
    expect(tipo(p, 'agenda')).to_have_attribute('aria-pressed', 'true')
    expect(p.locator('#mw-estado')).to_contain_text('Actualiza')
    p.wait_for_function('!leerAgenda()?.patrones && leerAgenda()?.widgets')
    assert p.evaluate('leerAgenda().widgets') == ['agenda', 'metas']
    assert p.evaluate('!peticiones && !acciones.length && !fijadas')
    # La elección local tampoco puede reaparecer en la siguiente cuenta.
    p.locator('#at-cerrar').tap()
    assert p.evaluate("JSON.parse(localStorage.getItem(claveCuenta('pt-widgets'))).habito==='h2'")
    agenda['comprobar_cuentas'](p)
    assert 'objetivo-' not in p.evaluate("sessionStorage.agenda || ''")


if __name__ == '__main__':
    with sync_playwright() as pw, pw.chromium.launch(executable_path=which('chromium')) as browser:
        for ancho in [320, 390]:
            pagina, errores = agenda['abrir'](browser, ancho, permiso=False)
            conectar(pagina)
            preparar(pagina)
            seleccionar(pagina)
            accesos(pagina)
            recargar(pagina)
            abrir_destinos(pagina)
            compatibilidad(pagina)
            assert not errores, errores
            pagina.close()
            print(f'{ancho} px · Patrones, preferencias, widgets, accesos, cambio de fecha y APK anterior')
