"""Muestra los vínculos de una tarea y de un hábito dentro de una rutina."""
from pathlib import Path
from shutil import which

from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
URL = 'https://app.test/?v=agenda'


def preparar(p):
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url == URL else r.fulfill(json={}))
    p.clock.set_fixed_time('2026-12-10T13:00:00Z')
    p.goto(URL)
    p.evaluate("""() => {
      const e = state.enfoque, d = today();
      state.habits = [
        {id:'r', rutina:true, nombre:'Antes de clase'},
        ...['Leer un texto', 'Resumir el texto'].map((nombre,i) => ({
          id:'h'+i, nombre, padre:'r', orden:i, modo:'check', meta:1, dias:[0,1,2,3,4,5,6],
          horas:[i ? '10:15' : '10:00'], creado:d, beneficios:[], contras:[]
        }))
      ];
      e.profundas = [{id:'lectura', t:'Comprender los textos', inicio:d, cambiado:Date.now(),
        fases:[{id:'uno', t:'Leer a diario', n:2, refs:['h0']},
               {id:'dos', t:'Identificar ideas', n:3, refs:['h1']}]}];
      e.objetivos = [{id:'practicar', t:'Ensayar cinco veces', metrica:'Ensayos', meta:5,
        unidad:'veces', actual:1, creado:d, fecha:'2026-12-20', avances:[]}];
      e.metas = [{id:'exponer', t:'Preparar la exposición', inicio:d, meta:3,
        vinc:[{id:'v', tipo:'tarea', ref:'guion'}]}];
      state.tareas.items.push({id:'guion', titulo:'Repasar el guion', obj:'practicar',
        hora:'09:00', hecha:false, lista:'inbox'});
      const a = e.agendaHoy;
      a.ocultos = ['sueno:bajar'];
      a.items = [{id:'paso', ref:'guion', t:'Repasar el guion', tipo:'tarea', h:'09:00', min:15}];
      e.ordenVista = {['agenda:'+d]:{ids:['paso'], en:Date.now()}};
      save();
    }""")
    p.reload()
    p.locator('#ag-detalles').click()


def probar(browser, ancho):
    movil = ancho < 600
    p = browser.new_page(viewport={'width': ancho, 'height': 820}, is_mobile=movil,
                         has_touch=movil, timezone_id='America/Caracas', service_workers='block')
    p.set_default_timeout(5000)
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    preparar(p)

    def pulsar(boton):
        if movil:
            boton.tap()
        else:
            boton.click()

    def abrir(boton, titulo, cerrar):
        expect(boton).to_be_visible()
        expect(boton).to_contain_text(titulo)
        pulsar(boton)
        expect(p.locator('#sheet-body h2').first).to_have_text(titulo)
        pulsar(p.locator(cerrar))

    lista = p.locator('.ag-lista')
    tarea = lista.locator('[data-id=paso]')
    rutina = lista.locator('[data-rut=r]')
    hijo = rutina.locator('.ag-sub[data-ref=h0]')
    expect(tarea.locator('.ag-origen')).to_contain_text('Tarea')
    abrir(tarea.locator('[data-ag-meta]'), 'Preparar la exposición', '#mt-f-x')
    abrir(tarea.locator('[data-ag-objetivo]'), 'Ensayar cinco veces', '#ob-close')

    # La ficha de la meta se abre sin desplegar la rutina ni marcarla como hecha.
    expect(rutina.locator('.ag-sub')).to_have_count(0)
    expect(rutina.locator('.ag-origen')).to_contain_text('Rutina')
    # Dos hábitos preexistentes pertenecen a distintas fases de la misma meta.
    # La fase futura del segundo no puede ocultar los avances del primero.
    meta = rutina.locator('[data-mp-ver]')
    expect(meta).to_have_count(1)
    expect(meta).to_contain_text('Fase 1/2')
    expect(meta).to_contain_text('0/2')
    abrir(meta, 'Comprender los textos', '#mp-cerrar')
    expect(rutina.locator('.ag-sub')).to_have_count(0)
    pulsar(rutina.locator('.t[data-exp]').first)
    expect(hijo.locator('.ag-origen')).to_contain_text('Hábito')
    abrir(hijo.locator('[data-mp-ver]'), 'Comprender los textos', '#mp-cerrar')
    futuro = rutina.locator('.ag-sub[data-ref=h1] [data-mp-ver]')
    expect(futuro).to_contain_text('Fase 2/2')
    expect(futuro).to_contain_text('Por empezar')
    pulsar(hijo.locator('[data-chk]'))
    expect(hijo.locator('[data-mp-ver]')).to_contain_text('1/2')
    p.reload()
    expect(meta).to_contain_text('1/2')
    assert lista.evaluate('el => el.scrollWidth <= el.clientWidth + 1'), ancho

    pulsar(p.get_by_role('button', name='Una a una', exact=True))
    tarjeta = p.locator('.ag-una')
    expect(tarjeta.locator('h2')).to_have_text('Repasar el guion')
    expect(tarjeta.locator('.ag-origen')).to_have_text('Tarea')
    abrir(tarjeta.locator('[data-ag-objetivo]'), 'Ensayar cinco veces', '#ob-close')
    expect(tarjeta.locator('[data-ag-meta]')).to_contain_text('Preparar la exposición')

    # En los bloques cortos, el nombre accesible conserva el texto completo.
    pulsar(p.get_by_role('button', name='Calendario', exact=True))
    calendario = p.locator('.agc-vista')
    guion = calendario.locator('[data-agc-it=paso] .agc-x')
    expect(guion).to_be_visible()
    expect(guion.locator('.agc-tt')).to_have_text('Repasar el guion')
    expect(guion.locator('small')).to_contain_text('9:00 AM')
    assert 'Meta · Preparar la exposición' in guion.get_attribute('aria-label')
    assert 'Objetivo SMART · Ensayar cinco veces' in guion.get_attribute('title')
    # El modo completo añade a la hora el texto de los vínculos.
    p.evaluate("localStorage.setItem(claveCuenta('op-vista'), 'completa'); renderAll()")
    for texto in ['Tarea', 'Meta · Preparar la exposición', 'Objetivo SMART · Ensayar cinco veces']:
        expect(guion).to_contain_text(texto)
        assert texto in guion.get_attribute('aria-label')
    lectura = calendario.locator('[data-agc-it] .agc-x').filter(has_text='Leer un texto').first
    expect(lectura).to_contain_text('Hábito · Meta · Comprender los textos')
    assert 'Meta · Comprender los textos' in lectura.get_attribute('aria-label')

    # La clasificación es la misma en la fila de la agenda y en la meta vinculada.
    p.evaluate("""() => {
        Object.assign(state.tareas.items.find(x => x.id === 'guion'),
                      {repite:'diaria',cat:'laboral'});
        save();
    }""")
    pulsar(p.get_by_role('button', name='Lista', exact=True))
    expect(tarea).to_contain_text('Tarea recurrente · Trabajo')
    pulsar(tarea.locator('[data-ag-meta]'))
    expect(p.locator('#sheet-body .mt-v .mp-origen')).to_have_text('Tarea recurrente · Trabajo')
    assert not errores, errores
    print(ancho, 'vínculos de tareas, rutinas y subhábitos en Agenda', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which('chromium'))
        try:
            for ancho in [320, 1280]:
                probar(browser, ancho)
        finally:
            browser.close()
