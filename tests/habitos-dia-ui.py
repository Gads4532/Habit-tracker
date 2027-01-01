"""Una hora y unos detalles habituales, con excepciones por fecha en Agenda y Hábitos."""
from pathlib import Path
from shutil import which

from playwright.sync_api import expect, sync_playwright


APP = 'https://app.test/?v='
HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
HOY = '2026-12-10'
MANANA = '2026-12-11'


def comprobar_fusion(p):
    # Dos dispositivos editan días distintos. Restaurar un campo o un día
    # debe sobrevivir incluso si después se vuelve a recibir la copia antigua.
    resultado = p.evaluate("""([hoy, manana]) => {
      const a=structuredClone(state), b=structuredClone(state);
      const leer = s => s.habits.find(h=>h.id==='leer');
      hbGuardarDia(leer(a),hoy,{nombre:'Lectura',lugar:'Sala',recompensa:'Una canción'});
      hbGuardarDia(leer(a),hoy,{recompensa:'',lugar:null});
      hbGuardarDia(leer(b),hoy,{minima:'Abrir un libro'});
      hbGuardarDia(leer(b),manana,{lugar:'Biblioteca'});
      leer(a).horarioSemanal={0:{h:'07:20',min:10,en:9},3:{en:15}};
      leer(b).horarioSemanal={1:{h:'11:15',min:20,en:13},3:{h:'15:10',min:18,en:14}};
      b.cambiado+=500;
      const combinado=mergeStates(a,b), h=leer(combinado);
      const valores=[h.nombre,hbParaDia(h,hoy).lugar,hbDatosDia(h,hoy),hbDatosDia(h,manana)];
      const viejo=structuredClone(combinado);
      hbGuardarDia(h,hoy,null);
      viejo.cambiado+=1000;
      const final=leer(mergeStates(combinado,viejo));
      const semana=final.horarioSemanal;
      if (semana[0].h!=='07:20' || semana[1].h!=='11:15' || semana[3].h || semana[3].en!==15)
        throw new Error('Días perdidos o restablecidos incorrectamente al sincronizar');
      return [...valores,hbDatosDia(final,hoy),hbDatosDia(final,manana)];
    }""", [HOY, MANANA])
    assert resultado == ['Leer el temario', 'Casa',
                         {'nombre': 'Lectura', 'recompensa': '', 'minima': 'Abrir un libro'},
                         {'lugar': 'Biblioteca'}, {}, {'lugar': 'Biblioteca'}], resultado


def probar(browser, ancho):
    movil = ancho < 600
    p = browser.new_page(viewport={'width': ancho, 'height': 820}, has_touch=movil,
                         is_mobile=movil, timezone_id='America/Caracas', service_workers='block')
    errores = []
    p.set_default_timeout(5000)
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url.startswith(APP) else r.fulfill(json={}))
    p.clock.install(time=HOY + 'T13:00:00Z')
    p.goto(APP + 'agenda')
    p.evaluate("""() => {
      state.habits=[{id:'leer', nombre:'Leer el temario', accionNombre:'', modo:'check',
        meta:1, creado:'2026-12-01', dias:[0,1,2,3,4,5,6], horas:['10:00'],
        duracionesHora:{'10:00':25}, lugar:'Casa', despuesDe:'desayunar',
        minima:'Leer un título', recompensa:'Un paseo', identidad:'Soy constante',
        beneficios:[], contras:[]}];
      save();
    }""")
    p.reload()
    comprobar_fusion(p)

    def tocar(control):
        control.tap() if movil else control.click()

    editor = p.locator('#ag-hab-hora')
    editar = '[data-ag-editar-habito="leer"]'
    agenda = p.locator('.ag-lista .ag-it').filter(has=p.locator(editar))
    habito = p.locator('#list .habit[data-id=leer]')
    guardar = editor.locator('button[type=submit]')

    def campo(nombre):
        return editor.locator(f'[name={nombre}]')

    def abrir(fila, dia):
        if fila is agenda and not fila.locator(editar).is_visible():
            tocar(fila.locator('.ag-mas-fila'))
        tocar(fila.locator(editar))
        expect(editor.locator('#ag-hab-dia')).to_have_value(dia)
        expect(editor.locator('#ag-hab-elegir')).to_have_value('leer')
        assert editor.evaluate('el => el.scrollWidth <= el.clientWidth + 1')

    def horario(inicio, fin):
        expect(agenda.locator('[name=inicio]')).to_have_value(inicio)
        expect(agenda.locator('[name=fin]')).to_have_value(fin)

    # La edición para hoy no reemplaza los valores normales del hábito.
    horario('10:00', '10:25')
    abrir(agenda, HOY)
    hoy = dict(nombre='Repasar biología', lugar='Aula 2', despuesDe='almorzar',
               minima='Abrir los apuntes', recompensa='Una canción', identidad='Soy estudiante')
    for clave, valor in dict(inicio='15:10', fin='15:50', **hoy).items():
        campo(clave).fill(valor)
    tocar(guardar)
    expect(editor).to_be_hidden()
    p.reload()
    horario('15:10', '15:50')
    expect(agenda.locator('.ag-tema')).to_contain_text(hoy['nombre'])
    expect(agenda.locator('.t')).to_contain_text('Después de almorzar · En Aula 2')
    assert p.evaluate('hbDatosDia(state.habits[0],today())') == hoy
    assert p.evaluate('state.habits[0].horas') == ['10:00']
    assert p.evaluate("d => hbDatosDia(state.habits[0],d)", MANANA) == {}

    # Mañana solo cambia el lugar. Las demás propiedades seguirán heredándose.
    tocar(p.locator('[data-agd="1"]').first)
    futuro = p.locator('.agd-fut')
    expect(futuro).to_contain_text('Leer el temario')
    abrir(futuro, MANANA)
    expect(campo('inicio')).to_have_value('10:00')
    expect(campo('lugar')).to_have_value('Casa')
    campo('lugar').fill('Biblioteca')
    tocar(guardar)
    expect(editor).to_be_hidden()
    expect(futuro.locator('.agm-it .t').filter(has_text='Leer el temario')).to_contain_text('En Biblioteca')
    assert p.evaluate("d => hbDatosDia(state.habits[0],d)", MANANA) == {'lugar': 'Biblioteca'}

    # Desde Hábitos se distingue el horario de hoy del general y se puede
    # cambiar el general sin pisar las excepciones de hoy o de mañana.
    p.goto(APP + 'hoy')
    titulo = habito.locator('.title')
    for texto in [hoy['nombre'], '3:10 PM–3:50 PM', 'Después de almorzar · En Aula 2']:
        expect(titulo).to_contain_text(texto)
    tocar(titulo)
    expect(titulo).to_contain_text('Versión mínima · Abrir los apuntes')
    expect(titulo).to_contain_text('Al terminar · Una canción')
    tocar(habito.locator('.hb-mas-detalle > summary'))
    expect(habito.locator('.hb-mas-detalle')).to_contain_text(hoy['identidad'])
    abrir(habito, HOY)
    tocar(editor.locator('[data-ambito=general]'))
    expect(campo('lugar')).to_have_value('Casa')
    expect(campo('inicio')).to_have_value('10:00')
    for clave, valor in dict(inicio='11:00', fin='11:30', lugar='Estudio', despuesDe='merendar').items():
        campo(clave).fill(valor)
    tocar(guardar)
    expect(editor).to_be_hidden()
    p.goto(APP + 'agenda')
    horario('15:10', '15:50')
    expect(agenda.locator('.t')).to_contain_text('En Aula 2')
    assert p.evaluate('state.habits[0].horas') == ['11:00']
    assert p.evaluate("state.habits[0].duracionesHora['11:00']") == 30
    assert p.evaluate("d => hbParaDia(state.habits[0],d).despuesDe", MANANA) == 'merendar'

    # Volver a lo habitual solo en la fecha elegida.
    abrir(agenda, HOY)
    tocar(editor.locator('[data-restablecer-dia]'))
    expect(editor).to_be_hidden()
    p.reload()
    horario('11:00', '11:30')
    expect(agenda.locator('.t')).to_contain_text('Después de merendar · En Estudio')
    expect(agenda.locator('.ag-tema')).to_contain_text('Leer el temario')
    assert p.evaluate('hbDatosDia(state.habits[0],today())') == {}
    p.clock.set_system_time(MANANA + 'T13:00:00Z')
    p.reload()
    horario('11:00', '11:30')
    expect(agenda.locator('.t')).to_contain_text('Después de merendar · En Biblioteca')
    p.goto(APP + 'hoy')
    expect(titulo).to_contain_text('11:00 AM–11:30 AM')
    expect(titulo).to_contain_text('En Biblioteca')
    assert p.evaluate("state.habits.length===1 && state.habits[0].lugar==='Estudio'")
    assert not errores, errores
    print(ancho, 'horario y detalles por fecha, valores generales, restauración y fusión', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which('chromium'))
        try:
            for ancho in [320, 390, 1280]:
                probar(browser, ancho)
        finally:
            browser.close()
