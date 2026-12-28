"""Desgloses de Prioridades y navegación de los seis indicadores de Patrones."""
from pathlib import Path
from shutil import which

from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
APP = 'https://app.test/?v=prioridades'
AREA = 'Mi bienestar <img src=x>'
INDICADORES = ('Cuerpo', 'Intelecto', 'Carrera', 'Vida', 'Disciplina', 'Enfoque')


def probar(browser, ancho):
    page = browser.new_page(viewport={'width': ancho, 'height': 844},
                            is_mobile=ancho < 600, has_touch=ancho < 600,
                            timezone_id='America/Caracas', service_workers='block')
    errores = []
    page.on('pageerror', lambda e: errores.append(e.stack))
    page.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
               if r.request.url == APP else r.fulfill(json={}))
    page.set_default_timeout(10000)
    page.add_init_script("localStorage.setItem('habit-solo-local','1')")
    page.clock.set_fixed_time('2026-12-27T15:00:00-04:00')
    page.goto(APP)
    q = page.locator
    expect(q('#pr-progreso .pr-empezar')).to_be_visible()
    assert page.evaluate("""nombre => {
      const inicio='2026-12-01', base={creado:inicio,modo:'check',meta:1,dias:[0,1,2,3,4,5,6],horas:[]};
      state.habits=[
        {...base,id:'pasos',nombre:'Caminar al despertar',cat:'salud'},
        {...base,id:'repaso',nombre:'Resolver ejercicios',cat:'estudio'}
      ];
      state.log={pasos:{[today()]:'full'},repaso:{}};
      state.enfoque.proyectos=[{id:'pr1',nombre:'Equipo de senderismo',prioridad:2,
        paso:'Elegir una ruta',pasos:[],creado:inicio}];
      const salud=(id,t,horizonte,fecha)=>({id,t,inicio,fecha,proposito:{area:5,horizonte},
        cat:'salud',modo:'numero',meta:12,unidad:'km',vinc:[
          {id:id+'-h',tipo:'habito',ref:'pasos'},{id:id+'-p',tipo:'proyecto',ref:'pr1'}]});
      state.enfoque.metas=mtNorm([
        {...salud('m1','Caminar por la montaña','corto','2027-03-01'),
          avances:[{id:'p1',d:today(),n:6}]},
        salud('m2','Correr por el parque','m6','2027-06-01'),
        {id:'m3',t:'Preparar estadística',inicio,fecha:'2027-02-15',cat:'estudio',
          modo:'numero',meta:8,unidad:'sesiones',vinc:[{id:'m3-h',tipo:'habito',ref:'repaso'}]}
      ]);
      if(!PT.write({
        'personal:area:bienestar':{id:'bienestar',nombre,orden:1,metas:[],habitos:['pasos'],
          proposito:'Cuidar la salud',accion:''},
        'personal:propositos':{5:'bienestar'}
      }))return false;
      save();
      return true;
    }""", AREA)
    page.reload()
    panel = q('#pr-progreso')
    ficha = q('#sheet-body')
    detalle = ficha.locator('.pr-desglose')
    grupos = panel.locator('[data-pr-grupo]')
    tramos = panel.locator('.pr-tramos [data-pr-tramo]')
    individuales = panel.locator('[data-pr-individuales]')

    def ver_individuales():
        if individuales.get_attribute('aria-pressed') == 'false':
            individuales.click()
        expect(individuales).to_have_attribute('aria-pressed', 'true')
        expect(panel.locator('[data-pr-indicador]')).to_have_count(6)

    def sin_desborde(el):
        expect(el).to_be_visible()
        assert el.evaluate('e => e.scrollWidth <= e.clientWidth + 1')
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1')

    def comprobar(metas, habitos, proyecto):
        sin_desborde(detalle)
        expect(detalle.locator('img')).to_have_count(0)
        for selector, nombres in (('[data-pr-meta]', metas), ('[data-ph-ver]', habitos),
                                  ('[data-pr-proyecto]', ['Equipo de senderismo'] if proyecto else [])):
            botones = detalle.locator(selector)
            expect(botones).to_have_count(len(nombres))
            for nombre in nombres:
                expect(botones.filter(has_text=nombre)).to_be_visible()

    def cerrar():
        detalle.locator('[data-pr-cerrar]').click()
        expect(detalle).to_be_hidden()

    sin_desborde(panel)
    expect(panel.locator('img[src="x"]')).to_have_count(0)
    expect(individuales).to_have_attribute('aria-pressed', 'false')
    expect(panel.locator('[data-pr-indicador]')).to_have_count(0)
    expect(grupos).to_have_count(2)
    for i in range(2):
        simbolo = grupos.nth(i).locator('svg.pr-simbolo')
        expect(simbolo).to_have_count(1)
        expect(simbolo).to_be_visible()
    grupo = grupos.filter(has_text=AREA)
    expect(grupo).to_be_visible()
    expect(grupos.filter(has_text='Estudio')).to_be_visible()
    # La fase 2 queda fuera. La media de las dos metas de esta fase es (50 + 0) / 2.
    centro = panel.locator('.pr-global')
    expect(centro).to_have_text('25')
    expect(grupo.locator('.pr-media')).to_have_text('50')
    for boton, texto in ((grupo, f'{AREA} · Media 50 de 100'),
                         (centro, 'Fase 1 · Media 25 de 100 · 0 de 2 metas cumplidas')):
        expect(boton).to_have_attribute('title', texto)
        expect(boton).to_have_accessible_name(texto)
    expect(panel.locator('[data-pr-fila-area]').filter(has_text=AREA)).to_contain_text('50%')

    # La misma acción y el mismo proyecto cuentan una sola vez en el área.
    bienestar = ['Caminar por la montaña', 'Correr por el parque']
    estudio = ['Preparar estadística']
    caminar = ['Caminar al despertar']
    repaso = ['Resolver ejercicios']
    grupo.click()
    comprobar(bienestar, caminar, True)
    expect(detalle).to_contain_text(AREA)
    cerrar()
    grupos.filter(has_text='Estudio').click()
    comprobar(estudio, repaso, False)
    detalle.locator('[data-pr-reto-area]').click()
    expect(q('[data-j-elegir]')).to_have_count(1)
    expect(q('[data-j-elegir]')).to_contain_text(repaso[0])
    q('[data-ph-volver]').click()
    comprobar(estudio, repaso, False)
    cerrar()

    panel.locator('[data-pr-analisis]').click()
    analisis = q('.pr-analisis')
    sin_desborde(analisis)
    expect(analisis).to_contain_text(AREA)
    expect(analisis).to_contain_text('Estudio')
    expect(analisis.locator('img[src="x"]')).to_have_count(0)
    page.keyboard.press('Escape')
    expect(analisis).to_be_hidden()

    # Dos áreas distintas en el primer trimestre, solo bienestar en el segundo.
    expect(tramos).to_have_count(4)
    for n in range(1, 5):
        expect(panel.locator(f'.pr-tramos [data-pr-tramo="{n}"]')).to_be_visible()
    panel.locator('.pr-tramos [data-pr-tramo="1"]').click()
    comprobar([bienestar[0], estudio[0]], caminar + repaso, True)
    cerrar()
    panel.locator('.pr-tramos [data-pr-tramo="2"]').click()
    comprobar([bienestar[1]], caminar, True)
    cerrar()

    ver_individuales()
    expect(panel.locator('.pr-widget')).to_have_count(3)
    sin_desborde(panel)
    for ident, texto in (('m1', AREA), ('m2', AREA), ('m3', 'Estudio')):
        expect(panel.locator(f'[data-clave="smart:{ident}"] .pr-area')).to_have_text(texto)
    panel.locator('[data-clave="smart:m1"] .pr-area').click()
    comprobar(bienestar, caminar, True)
    detalle.locator('[data-pr-meta]').filter(has_text=bienestar[1]).click()
    expect(ficha.locator('#mt-f-edit')).to_be_visible()
    expect(ficha.locator('h2').first).to_have_text(bienestar[1])
    ficha.locator('#mt-f-x').click()
    panel.locator('[data-pr-agrupadas]').click()
    expect(grupo).to_be_visible()
    expect(panel.locator('[data-pr-indicador]')).to_have_count(0)

    ver_individuales()
    sin_desborde(panel.locator('.pr-pan'))
    valores = page.evaluate('Object.values(PT.areas())')
    medidos = [v for v in valores if v is not None]
    media = int(sum(medidos) / len(medidos) + 0.5)
    expect(panel.locator('.pr-areas b')).to_have_text(str(media))
    expect(panel.locator('.pr-areas')).to_have_accessible_name(f'Patrones · Áreas de vida · Media {media} de 100')
    for i, nombre in enumerate(INDICADORES):
        indicador = panel.locator(f'[data-pr-indicador="{i}"]')
        expect(indicador).to_contain_text(nombre)
        expect(indicador.locator('svg').first).to_be_visible()
        nota = valores[i]
        texto = f'{nombre} · ' + ('Sin datos' if nota is None else f'Media {nota} de 100')
        expect(indicador).to_have_accessible_name(texto)
        expect(indicador).to_have_attribute('title', texto)
        indicador.click()
        expect(q('#view-patrones')).to_be_visible()
        expect(q('.pt-score')).to_have_text(str(media))
        expect(q('.pt-score')).to_have_accessible_name(f'Áreas de vida · Media {media} de 100')
        for boton in (q(f'.pt-hex[data-area="{i}"]'), q(f'.pt-indicador[data-area="{i}"]')):
            expect(boton).to_have_accessible_name(texto)
            expect(boton).to_have_attribute('title', texto)
        esperado = 'Sin datos' if nota is None else str(nota)
        expect(q(f'.pt-indicador[data-area="{i}"] strong')).to_have_text(esperado)
        expect(q('#pt-explica .pt-line strong').first).to_have_text(esperado)
        sin_desborde(q('#pt-explica'))
        expect(q('#pt-explica')).to_contain_text(nombre)
        page.evaluate('prAmpliar()')
        expect(panel).to_be_visible()
        ver_individuales()
    panel.locator('.pr-areas').click()
    expect(q('#pt-areas')).to_be_visible()
    expect(q('#pt-explica')).to_be_hidden()
    assert not errores, errores
    print(ancho, 'desgloses por área y fase, vínculos sin duplicar y seis indicadores')
    page.close()


if __name__ == '__main__':
    with sync_playwright() as pw, pw.chromium.launch(executable_path=which('chromium')) as browser:
        for ancho in [390, 1280]:
            probar(browser, ancho)
