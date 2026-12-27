"""Vínculos de hábitos en vista compacta. Solo datos ficticios y tráfico local."""
from pathlib import Path
from shutil import which
from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
APP = 'https://app.test/?v='
META = 'Conversar en otro idioma con mis compañeros de clase'


def preparar(p):
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url.startswith(APP) else r.fulfill(json={}))
    p.add_init_script("localStorage.setItem('habit-solo-local','1')")
    p.clock.set_fixed_time('2026-12-27T15:00:00-04:00')
    p.goto(APP + 'hoy')
    p.evaluate("""titulo => {
        const base = {modo:'check', dias:[0,1,2,3,4,5,6], horas:[], creado:today(), icono:'libro'};
        state.habits = [
            {...base,id:'voz',nombre:'Practicar en voz alta'},
            {...base,id:'libre',nombre:'Regar plantas'},
            {...base,id:'rut',nombre:'Taller de conversación',rutina:true},
            {...base,id:'paso',nombre:'Leer un diálogo',padre:'rut'},
            {...base,id:'otro',nombre:'Guardar el libro',padre:'rut'}
        ];
        state.enfoque.profundas = mpNorm([{
            id:'idiomas', t:titulo, inicio:today(), fases:[
                {id:'f1',t:'Pronunciación',refs:['voz','paso'],n:1},
                {id:'f2',t:'Fluidez',refs:['voz','paso'],n:3}
            ]
        }]);
        save();
    }""", META)
    p.reload()


def comprobar(fila, fase=1):
    etiqueta = fila.locator('.hb-meta-fase').first
    expect(etiqueta).to_be_visible()
    expect(etiqueta).to_contain_text(META)
    expect(etiqueta).to_contain_text(f'Fase {fase}/2')
    expect(etiqueta).to_contain_text('Pronunciación' if fase == 1 else 'Fluidez')
    assert etiqueta.evaluate("""e => {
        const r=e.getBoundingClientRect();
        return r.left>=-1 && r.right<=innerWidth+1 && e.scrollWidth<=e.clientWidth+1;
    }"""), etiqueta.inner_text()


def probar(b, ancho):
    p = b.new_page(viewport={'width':ancho,'height':844}, timezone_id='America/Caracas',
                   is_mobile=ancho<600, has_touch=ancho<600, service_workers='block')
    errores = []
    p.on('pageerror', lambda e: errores.append(e.stack))
    preparar(p)
    q = p.locator
    voz = q('#list .title[data-id="voz"]')
    rutina = q('#list .title[data-id="rut"]')
    paso = q('#list .title[data-id="paso"]')
    expect(voz).to_have_attribute('aria-expanded', 'false')
    comprobar(voz)
    expect(q('#list .title[data-id="libre"] .hb-meta-fase')).to_have_count(0)
    expect(rutina).to_have_attribute('aria-expanded', 'false')
    comprobar(rutina)
    rutina.click()
    comprobar(paso)
    expect(q('#list .title[data-id="otro"] .hb-meta-fase')).to_have_count(0)

    p.goto(APP + 'agenda')
    tablero = q('.ag-esencial #ag-tablero-hoy')
    expect(tablero).to_be_visible()
    fila = tablero.locator('.ag-it:not(.ag-rut) > .t').filter(has_text='Practicar en voz alta')
    comprobar(fila)
    expect(tablero.locator('.ag-it > .t').filter(has_text='Regar plantas').locator('.hb-meta-fase')).to_have_count(0)
    grupo = tablero.locator('.ag-rut[data-rut="rut"] > .t')
    expect(grupo).to_have_attribute('aria-expanded', 'false')
    comprobar(grupo)
    grupo.click()
    comprobar(tablero.locator('.ag-sub[data-ref="paso"] > .t'))
    expect(tablero.locator('.ag-sub[data-ref="otro"] .hb-meta-fase')).to_have_count(0)
    assert p.evaluate('Object.keys(state.log).every(k=>!state.log[k]?.[today()])')

    # Completar una sola acción no basta. La segunda fase empieza al día siguiente.
    p.goto(APP + 'hoy')
    q('#list .check[data-id="voz"]').click()
    p.wait_for_function("state.log.voz?.[today()]==='full'")
    rutina.click()
    comprobar(paso)
    q('#list .check[data-id="paso"]').click()
    p.wait_for_function("['voz','paso'].every(id=>state.log[id]?.[today()]==='full')")
    p.clock.set_fixed_time('2026-12-28T15:00:00-04:00')
    p.reload()
    comprobar(voz, 2)
    rutina.click()
    comprobar(paso, 2)
    q('#list [data-hbdia="-1"]').click()
    q('#list .check[data-id="voz"][data-act="hbp-undo"]').click()
    q('#list [data-hbdia="1"]').click()
    comprobar(voz)
    assert not errores, errores
    p.close()
    print(ancho, 'Hábitos y Agenda, fases por prácticas y deshacer')


if __name__ == '__main__':
    with sync_playwright() as pw, pw.chromium.launch(executable_path=which('chromium')) as browser:
        for ancho in [320, 390, 1280]:
            probar(browser, ancho)
