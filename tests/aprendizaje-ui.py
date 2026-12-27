"""Prácticas, versión mínima y tareas en un perfil local con 15 áreas."""
from os import getenv
from pathlib import Path
from shutil import which
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
APP = 'https://app.test/?v=aprendizaje'


def responder(ruta):
    url = urlsplit(ruta.request.url)
    if url.netloc == 'app.test' and url.path == '/' and ruta.request.resource_type == 'document':
        ruta.fulfill(body=HTML, content_type='text/html')
    else:
        ruta.fulfill(json={})


def preparar(page):
    page.add_init_script("localStorage.setItem('habit-solo-local','1')")
    page.clock.set_fixed_time('2026-12-27T15:00:00-04:00')
    page.goto(APP)
    expect(page.locator('#view-aprendizaje')).to_be_visible(timeout=30000)
    assert page.evaluate("""() => {
      const nombres=['Fe','Estudios','Ingresos','Comunicación','Salud','Bienestar',
        'Aprendizaje','Idiomas','Carrera','Relaciones','Autoconocimiento','Finanzas',
        'Productividad','Superación','Crecimiento'];
      const areas=nombres.map((_,i)=>({pp:i+1,personal:'area'+i}));
      const fichas={}, metas=[];
      for(const {pp,personal} of areas){
        const nombre=nombres[pp-1], id='meta'+pp;
        state.enfoque.proposito.areas[pp]={nombre,cambiado:10};
        fichas['personal:area:'+personal]={id:personal,orden:pp,nombre,
          proposito:'Practicar',accion:'Empezar',habitos:[],metas:[]};
        metas.push({id,t:'Progreso de '+nombre,inicio:'2026-12-01',fecha:'2027-03-01',
          proposito:{area:pp,horizonte:'corto'},modo:'numero',meta:20,unidad:'puntos',
          avances:[{id:id+'-a',d:today(),n:4}],
          etapas:[{id:id+'-e',t:'Entregar el resultado',orden:0}],vinc:[]});
      }
      state.enfoque.metas=mtNorm(metas);
      if(!PT.write(fichas) || !PT.put('prioridad:plan',{areas}))return false;
      save();
      return true;
    }""")
    page.reload()
    expect(page.locator('#view-aprendizaje')).to_be_visible(timeout=30000)
    assert page.evaluate("PT.get('prioridad:plan').areas.length") == 15


def resultados(page):
    return page.evaluate("""state.enfoque.metas.map(m=>[m.id,m.hecho,m.meta,
      m.avances.map(a=>[a.id,a.n]),m.etapas.map(e=>[e.id,e.hecho])])""")


def probar(browser, ancho):
    page = browser.new_page(viewport={'width': ancho, 'height': 844},
                            is_mobile=ancho < 600, has_touch=ancho < 600,
                            timezone_id='America/Caracas', service_workers='block')
    errores = []
    page.on('pageerror', lambda e: errores.append(e.stack))
    page.route('**/*', responder)
    page.set_default_timeout(12000)
    preparar(page)
    antes = resultados(page)
    assert len(antes) == 15
    panel = page.locator('#view-aprendizaje')
    fichas = panel.locator('button[data-ap-ficha]')
    buscar = panel.locator('[data-ap-busca]')
    hoja = page.locator('#sheet-body')
    detalle = hoja.locator('.ap-detalle')
    casillas = detalle.locator('input[data-ap-check]')
    nota = detalle.locator('textarea[data-ap-nota]')

    def captura(nombre):
        if ancho == 390 and getenv('CAPTURAS_PRACTICAS'):
            carpeta = Path(getenv('CAPTURAS_PRACTICAS'))
            carpeta.mkdir(parents=True, exist_ok=True)
            page.screenshot(path=carpeta / (nombre + '-390.png'), animations='disabled')

    def sin_desborde(zona):
        expect(zona).to_be_visible()
        assert zona.evaluate('e=>e.scrollWidth<=e.clientWidth+1'), ancho
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'), ancho

    def abrir(numero):
        panel.locator(f'button[data-ap-ficha="{numero}"]').click()
        sin_desborde(detalle)

    def recargar():
        page.reload()
        expect(panel).to_be_visible(timeout=30000)
        assert resultados(page) == antes

    expect(fichas).to_have_count(57)
    assert set(fichas.evaluate_all('els=>els.map(e=>Number(e.dataset.apFicha))')) == set(range(1, 58))
    sin_desborde(panel)
    captura('practicas')
    buscar.fill('páginas')
    expect(panel.locator('button[data-ap-ficha]:visible')).to_have_count(1)
    expect(panel.locator('[data-ap-ficha="1"]')).to_be_visible()
    buscar.fill('paginas')
    expect(panel.locator('button[data-ap-ficha]:visible')).to_have_count(1)
    buscar.fill('')
    filtro = panel.locator('[data-ap-filtro]')
    areas = filtro.locator('option[value^="a"]')
    expect(areas).to_have_count(15)
    for i in range(1, 16):
        filtro.select_option(f'a{i}')
        assert 0 < fichas.count() < 57, (i, ancho)
        sin_desborde(panel)
    filtro.select_option('')
    expect(fichas).to_have_count(57)
    abrir(1)
    expect(casillas).to_have_count(3)
    captura('ficha')
    respuesta = 'Leí dos páginas y expliqué una idea con mis palabras.'
    casillas.first.check()
    detalle.locator('[data-ap-hecho]').click()
    expect(detalle.locator('[role=status]')).to_contain_text('pasos')
    assert not page.evaluate("PT.get('aprendizaje:dia:'+today()+':1').estado")
    nota.fill(respuesta)
    recargar()
    abrir(1)
    expect(casillas.first).to_be_checked()
    expect(casillas.last).not_to_be_checked()
    expect(nota).to_have_value(respuesta)
    for paso in casillas.all():
        paso.check()
    detalle.locator('[data-ap-hecho]').click()
    recargar()
    abrir(1)
    assert page.evaluate("PT.get('aprendizaje:dia:'+today()+':1').estado") == 'hecho'
    assert casillas.evaluate_all('els=>els.length===3 && els.every(e=>e.checked)')
    expect(nota).to_have_value(respuesta)
    page.keyboard.press('Escape')

    # Hacer el mínimo no puede completar una etapa, sumar puntos de la meta
    # ni dar por hechos todos los pasos de la práctica.
    abrir(2)
    expect(nota).to_have_value('')
    detalle.locator('[data-ap-minimo]').click()
    recargar()
    abrir(2)
    assert page.evaluate("PT.get('aprendizaje:dia:'+today()+':2').estado") == 'minimo'
    assert casillas.evaluate_all('els=>els.some(e=>!e.checked)')
    page.keyboard.press('Escape')
    panel.locator('[data-ap-historial]').click()
    expect(hoja.locator('[data-indice]')).to_have_count(2)
    expect(hoja).to_contain_text('Mínimo registrado')
    expect(hoja).to_contain_text('Práctica completada')
    page.keyboard.press('Escape')

    titulo = 'Preparar preguntas sobre la lectura'
    fecha = '2027-01-08'
    abrir(1)
    detalle.locator('[data-ap-tarea]').click()
    sin_desborde(hoja)
    hoja.locator('[data-ap-titulo]').fill(titulo)
    hoja.locator('[data-ap-fecha]').fill(fecha)
    hoja.locator('[data-ap-min]').fill('17')
    pasos = hoja.locator('[data-ap-pasos]')
    lineas = pasos.input_value().splitlines()
    assert len(lineas) == 3
    lineas.append('Anotar dos dudas para la próxima sesión')
    pasos.fill('\n'.join(lineas))
    hoja.locator('[data-ap-guardar-tarea]').click()
    expect(hoja.locator('[data-ap-guardar-tarea]')).to_be_hidden()
    recargar()
    tareas = page.evaluate('t=>state.tareas.items.filter(x=>x.titulo===t)', titulo)
    assert len(tareas) == 1 and tareas[0]['fecha'] == fecha
    assert tareas[0]['detalle'].splitlines() == lineas and not tareas[0]['hecha']
    assert tareas[0]['min'] == 17
    assert page.evaluate("id=>PT.get('aprendizaje:fuente:tarea:'+id)", tareas[0]['id']) == 1
    assert page.evaluate("id=>PT.get('aprendizaje:pasos:'+id)", tareas[0]['id']) == lineas
    abrir(1)
    detalle.locator('[data-ap-tarea]').click()
    hoja.locator('[data-ap-titulo]').fill(titulo)
    hoja.locator('[data-ap-fecha]').fill(fecha)
    hoja.locator('[data-ap-guardar-tarea]').click()
    expect(hoja.locator('[role=status]')).to_contain_text('Ya hay una tarea')
    recargar()
    assert page.evaluate('t=>state.tareas.items.filter(x=>x.titulo===t)', titulo) == tareas
    assert not errores, errores
    print(ancho, '57 prácticas, filtro, recarga, mínimo y tarea sin duplicar')
    page.close()


if __name__ == '__main__':
    with sync_playwright() as pw, pw.chromium.launch(executable_path=which('chromium')) as browser:
        for ancho in [320, 390, 1280]:
            probar(browser, ancho)
