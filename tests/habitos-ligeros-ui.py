"""Comprueba la lectura y las acciones de un hábito cerrado y de los pasos de una rutina."""
from pathlib import Path
from shutil import which

from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
APP = 'https://app.test/?v=hoy'


def probar(browser, ancho):
    movil = ancho < 600
    p = browser.new_page(viewport={'width': ancho, 'height': 820}, has_touch=movil,
                         is_mobile=movil, timezone_id='America/Caracas', service_workers='block')
    p.set_default_timeout(5000)
    errores = []
    p.on('pageerror', lambda error: errores.append(str(error)))
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url == APP else r.abort())
    p.clock.set_fixed_time('2026-12-10T13:00:00Z')
    p.goto(APP)
    p.evaluate("""() => {
      const base = {accionNombre:'', modo:'check', meta:1, dias:[0,1,2,3,4,5,6],
        creado:'2026-12-01', beneficios:[], contras:[], identidad:'Soy constante',
        lugar:'la sala', despuesDe:'desayunar', minima:'Abrir el libro', recompensa:'Un paseo'};
      state.habits = [
        {...base, id:'leer', nombre:'Leer el temario', horas:['10:00'], duracionesHora:{'10:00':25}},
        {...base, id:'agua', nombre:'Beber agua', horas:[], tipoMeta:{tipo:'min',n:5,unidad:'vasos'}},
        {...base, id:'reloj', nombre:'Estirar', modo:'tiempo', meta:10, horas:['12:00']},
        {id:'rut', rutina:true, nombre:'Al terminar el día'},
        {...base, id:'paso', padre:'rut', nombre:'Preparar los apuntes de mañana', horas:['19:00']},
        {...base, id:'otro', padre:'rut', nombre:'Guardar los libros', horas:[]}
      ];
      state.celebracion = 'datos';
      save();
    }""")
    p.reload()

    def pulsar(boton):
        boton.tap() if movil else boton.click()

    def comprobar_cerrado(fila, nombre):
        expect(fila.locator('.title')).to_have_attribute('aria-expanded', 'false')
        expect(fila.locator('.name')).to_be_visible()
        expect(fila.locator('.name')).to_have_text(nombre)
        expect(fila.locator('.check')).to_be_visible()
        expect(fila.locator('[data-act=edit]')).to_be_visible()
        expect(fila.locator('.streak, .duracion-nombre, .hb-dia-editar').filter(visible=True)).to_have_count(0)
        texto = fila.inner_text()
        for detalle in ('desayunar', 'la sala', 'Soy constante', 'Abrir el libro', 'Un paseo'):
            assert detalle not in texto, texto
        assert fila.evaluate('e => e.scrollWidth <= e.clientWidth + 1')

    habito = p.locator('#list .habit[data-id=leer]')
    titulo = habito.locator('.title')
    comprobar_cerrado(habito, 'Leer el temario')
    assert '10:00 AM–10:25 AM' in habito.inner_text()
    expect(habito.locator('.asa-visual')).to_be_hidden()
    pulsar(titulo)
    expect(titulo).to_have_attribute('aria-expanded', 'true')
    assert 'Después de desayunar' in habito.inner_text() and 'la sala' in habito.inner_text()
    expect(habito.locator('[data-ag-editar-habito=leer]')).to_be_visible()
    pulsar(habito.locator('.hb-mas-detalle > summary'))
    expect(habito.locator('.chain')).to_be_visible()
    pulsar(titulo)
    comprobar_cerrado(habito, 'Leer el temario')
    pulsar(habito.locator('.check'))
    expect(habito.locator('.check')).to_have_attribute('data-act', 'undo')
    hechos = p.locator('#list .hb-hechos')
    expect(hechos.locator('.habit[data-id=leer]')).to_have_count(1)
    if not hechos.evaluate('e => e.open'):
        pulsar(hechos.locator('summary').first)
    pulsar(habito.locator('.check'))
    expect(habito.locator('.check')).to_have_attribute('data-act', 'full')
    assert not p.evaluate('state.log.leer[today()]')

    pulsar(p.locator('#list .title[data-id=rut]'))
    paso = p.locator('#list .children .habit[data-id=paso]')
    comprobar_cerrado(paso, 'Preparar los apuntes de mañana')
    expect(paso.locator('.hb-paso-num')).to_be_visible()
    pulsar(paso.locator('.title'))
    expect(paso.locator('[data-ag-editar-habito=paso]')).to_be_visible()
    assert 'la sala' in paso.inner_text()
    assert p.evaluate('document.documentElement.scrollWidth <= innerWidth')
    # Se conserva el acceso al cronómetro y al registro manual.
    reloj = p.locator('#list .habit[data-id=reloj]')
    expect(reloj.locator('.check[data-act=timer]')).to_be_visible()
    pulsar(reloj.locator('.title'))
    expect(reloj.locator('.hb-manual')).to_be_visible()
    pulsar(reloj.locator('.title'))
    expect(reloj.locator('.hb-manual')).to_be_hidden()

    # El control de cantidad se despliega en la ficha de hoy. En días pasados
    # no existe ese botón para desplegar, así que se mantiene directamente.
    agua = p.locator('#list .habit[data-id=agua]')
    expect(agua.locator('.hb-mt')).to_be_hidden()
    pulsar(agua.locator('.title'))
    pulsar(agua.locator('[data-hbmt=mas]'))
    expect(agua.locator('.check .pv')).to_have_text('1/5')
    pulsar(agua.locator('.title'))
    expect(agua.locator('.check .pv')).to_have_text('1/5')
    pulsar(p.locator('#list [data-hbdia="-1"]'))
    expect(agua.locator('[data-hbmt=mas]')).to_be_visible()
    pulsar(agua.locator('[data-hbmt=mas]'))
    expect(agua.locator('.cs-stp b')).to_have_text('1')
    assert not errores, errores
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw, pw.chromium.launch(executable_path=which('chromium')) as browser:
        for ancho in (320, 390, 1280):
            probar(browser, ancho)
            print(ancho, 'hábitos, detalles, marcado y pasos de rutina', flush=True)
