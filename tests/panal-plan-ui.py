"""El plan enlaza dos catálogos de áreas sin duplicar metas ni ocultar sus acciones."""
from pathlib import Path
from shutil import which

from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
APP = 'https://app.test/?v=prioridades'


def preparar(page):
    page.add_init_script("localStorage.setItem('habit-solo-local','1')")
    page.clock.set_fixed_time('2026-12-27T15:00:00-04:00')
    page.goto(APP)
    expect(page.locator('#pr-progreso .pr-empezar')).to_be_visible(timeout=30000)
    assert page.evaluate("""() => {
      const inicio='2026-12-01', plazos=['corto','m6','m9'];
      const fechas=['2027-03-01','2027-06-01','2027-09-01'];
      const motivo='Motivo reservado para el detalle de la meta. '.repeat(45);
      const areas=Array.from({length:15},(_,i)=>({
        pp:i+1,personal:'id'+(i+1),categoria:'Grupo '+Math.floor(i/4)}));
      state.enfoque.proposito.areas=Object.fromEntries(areas.map(({pp})=>
        [pp,{nombre:'Área de prueba '+pp,frase:motivo, cambiado:10}]));
      state.habits=areas.map(({pp})=>({id:'h'+pp,nombre:'Práctica diaria '+pp,
        creado:inicio,modo:'check',meta:1,dias:[0,1,2,3,4,5,6],horas:[]}));
      state.log=Object.fromEntries(state.habits.map(h=>[h.id,{}]));
      const personales={}, metas=[];
      for(let pp=1;pp<=17;pp++){
        const id='id'+pp, habitos=pp<=15?['h'+pp]:[];
        personales['personal:area:'+id]={id,orden:pp,nombre:'Nombre alternativo '+pp,
          proposito:motivo,accion:motivo,habitos,metas:[]};
        for(let j=0;j<(pp<=15?3:1);j++){
          const mid='m'+pp+'-'+j, titulo='Objetivo '+pp+' · tramo '+(j+1);
          const etapas=['Preparar','Revisar'].map((accion,k)=>({
            id:mid+'-e'+k,t:accion+' el tramo '+(j+1),orden:k}));
          metas.push({id:mid,t:titulo,inicio,fecha:fechas[j],porque:motivo,
            proposito:{area:pp,horizonte:plazos[j]},modo:'numero',meta:20,unidad:'sesiones',
            avances:[{id:mid+'-a',d:today(),n:pp}],etapas,
            vinc:habitos.map(ref=>({id:mid+'-v',tipo:'habito',ref,etapa:etapas[0].id}))});
        }
      }
      state.enfoque.metas=mtNorm(metas);
      if(!PT.write(personales) || !PT.put('prioridad:plan',{areas}))return false;
      save();
      return true;
    }""")
    page.reload()
    expect(page.locator('#pr-progreso .pr-todas')).to_be_visible(timeout=30000)
    assert page.evaluate("""() => [state.enfoque.metas.length, PT.personales().length,
      PT.get('prioridad:plan').areas.length]""") == [47, 17, 15]


def probar(browser, ancho):
    page = browser.new_page(viewport={'width': ancho, 'height': 844},
                            is_mobile=ancho < 600, has_touch=ancho < 600,
                            timezone_id='America/Caracas', service_workers='block')
    errores = []
    page.on('pageerror', lambda e: errores.append(e.stack))
    page.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
               if r.request.url == APP else r.fulfill(json={}))
    page.set_default_timeout(10000)
    preparar(page)
    panel = page.locator('#pr-progreso')
    hexagonos = panel.locator('button.pr-isla[data-pr-grupo]')
    filas = panel.locator('[data-pr-fila-area]')
    practica = page.locator('#sheet-body .pr-practica')

    def sin_desborde(el):
        expect(el).to_be_visible()
        assert el.evaluate('e => e.scrollWidth <= e.clientWidth + 1'), ancho
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1'), ancho

    def comprobar_areas():
        expect(panel.locator('.pr-tit h2')).to_contain_text('45', timeout=30000)
        expect(hexagonos).to_have_count(15)
        expect(filas).to_have_count(15)
        assert panel.locator('.pr-mapa').evaluate('''mapa => {
          const centro = e => {
            const r=e.getBoundingClientRect();
            return [r.x+r.width/2,r.y+r.height/2];
          };
          const c=centro(mapa), p=centro(mapa.querySelector('.pr-global'));
          const hex=[...mapa.querySelectorAll('.pr-isla')];
          const colores=new Set(hex.map(e=>getComputedStyle(e).getPropertyValue('--de')));
          return colores.size===4 && Math.hypot(c[0]-p[0],c[1]-p[1])<1 &&
            hex.every((e,i)=>hex.slice(i+1).every(b=>{
              const a1=centro(e), b1=centro(b);
              const distancia=Math.hypot(a1[0]-b1[0],a1[1]-b1[1]);
              return distancia>(e.offsetWidth+b.offsetWidth)/2+4;
            }));
        }''')
        for lista in (hexagonos, filas):
            assert lista.evaluate_all('els => els.every(e => e.getClientRects().length)')
        # Medir el texto de cada línea, incluso cuando el icono o el porcentaje
        # ocupan más espacio que el elemento del lado opuesto.
        desplazados, distribucion = panel.locator('.pr-bloque').evaluate_all("""grupos => {
          const errores = [], distribucion = [];
          const centro = r => (r.left + r.right) / 2;
          function titulo(el, contenedor) {
            const rango = document.createRange();
            rango.selectNodeContents(el);
            const lineas = [...rango.getClientRects()].filter(r => r.width > 0);
            const x = centro(contenedor.getBoundingClientRect());
            if (!lineas.length || lineas.some(r => Math.abs(centro(r) - x) > 2))
              errores.push([el.textContent, x, lineas.map(centro)]);
          }
          for (const grupo of grupos) {
            const botones = [...grupo.querySelectorAll('[data-pr-fila-area]')];
            if (!botones.length) continue;
            titulo(grupo.querySelector('summary'), grupo);
            const filas = new Map();
            for (const boton of botones) {
              titulo(boton.querySelector('span'), boton);
              const rect = boton.getBoundingClientRect();
              if (!filas.has(rect.top)) filas.set(rect.top, []);
              filas.get(rect.top).push(rect);
            }
            const x = centro(grupo.getBoundingClientRect());
            distribucion.push([...filas.values()].map(fila => fila.length));
            for (const fila of filas.values()) {
              const medio = (fila[0].left + fila.at(-1).right) / 2;
              if (Math.abs(medio - x) > 2)
                errores.push(['Fila de ' + fila.length + ' áreas', x, medio]);
            }
          }
          return [errores, distribucion];
        }""")
        assert not desplazados, (ancho, desplazados)
        if ancho == 1280:
            assert distribucion == [[2, 2], [2, 2], [2, 2], [3]], distribucion
        else:
            assert all(n == 1 for grupo in distribucion for n in grupo), distribucion
        sin_desborde(panel)

    def abrir(boton, reservar=False):
        boton.click()
        sin_desborde(practica)
        for tipo in ('habito', 'tarea', 'evento'):
            expect(practica.locator(f'[data-pa-tipo="{tipo}"]')).to_be_visible()
        selector = practica.locator('[data-pa-meta]')
        expect(selector).to_be_visible()
        expect(selector.locator('option')).to_have_count(3)
        pasos = practica.locator('[data-pa-paso]')
        expect(pasos).to_have_count(2)
        antes = pasos.all_inner_texts()
        indice = selector.evaluate('e => (e.selectedIndex + 1) % e.options.length')
        selector.select_option(index=indice)
        expect(pasos).to_have_count(2)
        assert pasos.all_inner_texts() != antes
        assert 'Motivo reservado' not in practica.inner_text()
        sin_desborde(practica)
        clave = selector.input_value()
        marcar = pasos.first.locator('[data-pa-marcar]')
        expect(marcar).to_have_attribute('aria-checked', 'false')
        for hecho in (True, False):
            marcar.click()
            expect(marcar).to_have_attribute('aria-checked', str(hecho).lower())
            expect(selector).to_have_value(clave)
            assert page.evaluate("""id => state.enfoque.metas.find(m =>
              'smart:'+m.id===id).etapas[0].hecho""", clave) is hecho
        if reservar:
            practica.locator('[data-pa-aprender]').click()
            ficha = page.locator('#sheet-body .ap-detalle')
            sin_desborde(ficha)
            expect(ficha.locator('[data-ap-check]').first).to_be_visible()
            ficha.locator('[data-ap-fijar]').click()
            expect(ficha.locator('[data-ap-fijar]')).to_have_text('Desvincular')
            ficha.locator('[data-ap-volver]').click()
            expect(selector).to_have_value(clave)
            titulo = 'Revisión de la segunda semana'
            practica.locator('[data-pa-bloque]').click()
            page.locator('#bt-e-t').fill(titulo)
            page.locator('#bt-e-dias [data-f="otro"]').click()
            page.locator('#bt-e-f').fill('2027-01-08')
            page.locator('#bt-e-min [data-m="50"]').click()
            page.locator('#bt-e-ok').click()
            expect(page.locator('#bt-e-ok')).to_be_hidden()
            page.reload()
            comprobar_areas()
            # El evento queda en una única meta y conserva el día y la duración.
            assert page.evaluate("""() => state.enfoque.metas.flatMap(m =>
              m.vinc.filter(v => v.tipo==='bt').map(v => {
                const b=state.enfoque.bloquesT.find(b=>b.id===v.ref);
                return ['smart:'+m.id,b.t,b.fecha,b.min];
              }))""") == [[clave, titulo, '2027-01-08', 50]]
            boton.click()
            selector.select_option(value=clave)
            practica.locator('[data-pa-tipo="evento"] [data-pa-fuente]').filter(
                has_text=titulo).click()
            expect(page.locator('#bt-f-edit')).to_be_visible()
            expect(page.locator('#sheet-body')).to_contain_text(titulo)
        page.keyboard.press('Escape')
        expect(practica).to_be_hidden()

    comprobar_areas()
    titulo = panel.locator('.pr-bloque summary').first
    titulo.press('Enter')
    expect(filas.first).to_be_hidden()
    titulo.press('Enter')
    expect(filas.first).to_be_visible()
    panel.locator('.pr-todas').click()
    expect(page.locator('#pr-mis-metas article')).to_have_count(45)
    page.locator('[data-pr-otros]').click()
    expect(page.locator('#pr-mis-metas article')).to_have_count(2)
    page.keyboard.press('Escape')
    abrir(hexagonos.first, reservar=True)
    abrir(filas.last)
    panel.locator('[data-pr-individuales]').click()
    tarjetas = panel.locator('.pr-widget')
    expect(tarjetas).to_have_count(45)
    assert set(tarjetas.evaluate_all("els => els.map(e => e.dataset.clave)")) == {
        f'smart:m{i}-{j}' for i in range(1, 16) for j in range(3)}
    sin_desborde(panel)
    panel.locator('[data-pr-agrupadas]').click()
    comprobar_areas()
    assert page.evaluate('state.enfoque.metas.length') == 47
    assert not errores, errores
    print(ancho, '15 áreas, 45 metas del plan y acciones por meta sin desbordes')
    page.close()


if __name__ == '__main__':
    with sync_playwright() as pw, pw.chromium.launch(executable_path=which('chromium')) as browser:
        for ancho in [320, 390, 1280]:
            probar(browser, ancho)
