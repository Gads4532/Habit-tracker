"""Compara la portada de Prioridades, siempre con un perfil sintético aislado.

python tests/benchmark-prioridades.py
python tests/benchmark-prioridades.py --base 63fd7d4 --repeticiones 20
La referencia es opcional. Se lee solo index.html del commit sin cambiar de rama.
"""
import argparse
from hashlib import sha256
from math import ceil
from pathlib import Path
from platform import machine, system
from shutil import which
from statistics import median
import subprocess

from playwright.sync_api import expect, sync_playwright


ROOT = Path(__file__).resolve().parents[1]
APP = 'https://app.test/?v=prioridades'
PANTALLAS = ((390, 844), (1280, 900))
AREA = 'Salud física'
FASE = 'Fase 2'
HABITOS = ('Meditar', 'Resolver ejercicios', 'Revisar ventas', 'Practicar dicción',
           'Caminar al despertar', 'Respirar despacio', 'Leer un capítulo', 'Practicar dibujo',
           'Preparar el portafolio', 'Llamar a casa', 'Escribir en el diario',
           'Revisar el presupuesto', 'Planificar mañana')
OBJETIVOS = ('Dedicar tiempo a la oración', 'Completar la guía de cálculo', 'Conseguir nuevos clientes',
             'Preparar una exposición', 'Recorrer rutas a pie', 'Descansar mejor',
             'Leer libros de historia', 'Dibujar con perspectiva', 'Publicar trabajos propios',
             'Visitar a mis abuelos', 'Identificar mis valores', 'Crear un fondo de emergencia',
             'Organizar la semana', 'Aprender a nadar', 'Mejorar mi paciencia',
             'Explorar nuevos parques', 'Colaborar con el comedor comunitario')
# Tres plazos desde una misma fecha. Los títulos no contienen la consulta de búsqueda.
METAS = [f'{OBJETIVOS[i % 17]} · tramo {1 + i // 17}' for i in range(47)]
CALENTAMIENTO = 4


def referencia(ref):
    resultado = subprocess.run(['git', 'show', '--end-of-options', f'{ref}:index.html'],
                               cwd=ROOT, capture_output=True)
    if resultado.returncode:
        raise SystemExit(f'No se pudo leer {ref}:index.html. Omite --base para medir solo la versión actual.')
    return resultado.stdout


def preparar(page):
    page.add_init_script("localStorage.setItem('habit-solo-local','1')")
    page.clock.set_fixed_time('2026-12-27T15:00:00-04:00')
    page.goto(APP)
    expect(page.locator('#pr-progreso .pr-empezar')).to_be_visible()
    page.evaluate("""({nombres,titulos}) => {
      const inicio='2026-12-01', plazos=['corto','m6','m9'], fechas=['2027-03-01','2027-06-01','2027-09-01'];
      state.habits=nombres.map((nombre,i)=>({id:'h'+i,nombre,orden:i,modo:'check',meta:1,
        dias:[0,1,2,3,4,5,6],horas:[],creado:inicio}));
      state.log=Object.fromEntries(state.habits.map((h,i)=>[h.id,i%2?{[today()]:'full'}:{}]));
      state.enfoque.metas=mtNorm(titulos.map((t,i)=>{
        const area=i%17, periodo=Math.floor(i/17), id='m'+i;
        const etapas=['Preparar','Practicar','Revisar'].map((accion,j)=>({
          id:id+'-e'+j,t:accion+' mi siguiente paso',hecho:j<i%3,orden:j}));
        return {id,t,inicio,fecha:fechas[periodo],proposito:{area:area+1,horizonte:plazos[periodo]},
          porque:'Mantener el compromiso que elegí esta semana.',modo:'numero',meta:20,unidad:'sesiones',
          avances:[{id:id+'-a',d:today(),n:i%19}],etapas,
          vinc:area<13?[{id:id+'-v',tipo:'habito',ref:'h'+area,etapa:etapas[1].id}]:[]};
      }));
      save();
    }""", {'nombres': HABITOS, 'titulos': METAS})
    page.reload()
    expect(page.locator('#pr-progreso .pr-todas')).to_be_visible()
    datos = page.evaluate("""async () => {
      await document.fonts.ready;
      await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));
      const metas=state.enfoque.metas;
      return [APP_VERSION,metas.length,new Set(metas.map(m=>m.proposito?.area)).size,
              metas.reduce((n,m)=>n+m.etapas.length,0),state.habits.length];
    }""")
    assert datos[1:] == [47, 17, 141, 13], datos
    return datos[0]


def medir(page, repeticiones):
    # El reloj fijo de Playwright solo fija Date. performance.now() sigue midiendo tiempo real.
    return page.evaluate("""async ([warm,n]) => {
      const panel=document.querySelector('#pr-progreso'), scroll=document.querySelector('#contenido-app');
      scroll.scrollTop=0;
      const muestras=[], frame=()=>new Promise(resolve=>requestAnimationFrame(resolve));
      for(let i=0;i<warm+n;i++){
        await frame();
        const t=performance.now();
        window.prPintarMetas();
        const js=performance.now()-t;
        void panel.offsetHeight; // fuerza cálculo de estilos y distribución
        const total=performance.now()-t;
        if(i>=warm)muestras.push([js,total]);
      }
      await frame();
      const contar=s=>panel.querySelectorAll(s).length, caja=panel.getBoundingClientRect();
      const agenda=document.querySelector('#pr-agenda');
      return {agenda:agenda?agenda.getBoundingClientRect().top+scroll.scrollTop:null,
              tarjetas:contar('.pr-widget'),hexagonos:contar('[data-pr-grupo] .pr-hex'),
              alto:caja.height,fin:caja.bottom+scroll.scrollTop,ancho:innerWidth,altoVentana:innerHeight,
              desborde:Math.max(panel.scrollWidth-panel.clientWidth,document.documentElement.scrollWidth-innerWidth),
              muestras};
    }""", [CALENTAMIENTO, repeticiones])


def comparar(rotulo, observados, esperados):
    encontrados = set(observados) & set(esperados)
    print(f'    {rotulo} · coincidencias {len(encontrados)}/{len(esperados)}, '
          f'extras o duplicados {len(observados) - len(encontrados)}')
    assert sorted(observados) == sorted(esperados), (rotulo, observados, esperados)


def rutas(page, agrupado):
    panel = page.locator('#pr-progreso')
    hoja = page.locator('#sheet-body')
    grupo = panel.locator('[data-pr-grupo]').filter(has_text=AREA)

    def iniciar():
        page.evaluate("""() => {
          document.getElementById('contenido-app').scrollTop=0;
          window.pulsacionesPr=0;
        }""")

    def pulsar(boton):
        if page.viewport_size['width'] < 600:
            boton.tap()
        else:
            boton.click()

    def pulsaciones():
        n = page.evaluate('window.pulsacionesPr')
        return f'{n} pulsación' if n == 1 else f'{n} pulsaciones'

    page.evaluate("""() => document.addEventListener('click',e=>{
        if(e.isTrusted)window.pulsacionesPr++;
    },true)""")
    for consulta, esperados in [(AREA, METAS[4::17]), (FASE, METAS[17:34])]:
        iniciar()
        entrada = ''
        if agrupado:
            pulsar(grupo if consulta == AREA else panel.locator('.pr-tramos [data-pr-tramo="2"]'))
            metas = hoja.locator('.pr-desglose [data-pr-meta] strong')
            habitos = hoja.locator('.pr-desglose [data-ph-ver]')
            expect(hoja.locator('.pr-desglose')).to_be_visible()
        else:
            pulsar(panel.locator('.pr-todas'))
            campo = hoja.locator('input[type="search"]')
            if not campo.evaluate('el=>el===document.activeElement'):
                pulsar(campo)
            campo.fill(consulta)
            entrada = f' + escribir «{consulta}» ({len(consulta)} caracteres)'
            metas = hoja.locator('#pr-mis-metas article:visible [data-pr-ficha] strong')
        print(f'  {consulta} · {pulsaciones()}{entrada}')
        comparar('metas', metas.all_text_contents(), esperados)
        if agrupado:
            comparar('hábitos en el desglose', habitos.evaluate_all('xs=>xs.map(x=>x.dataset.phVer)'),
                     ['h4'] if consulta == AREA else [f'h{i}' for i in range(13)])
        else:
            print('    La búsqueda lista metas. Los hábitos se consultan en cada ficha.')
        pulsar(hoja.locator('[data-pr-cerrar]'))
        expect(hoja).to_be_hidden()

    # El acceso a una SMART conocida puede requerir un paso adicional en el mapa.
    iniciar()
    if agrupado:
        pulsar(grupo)
        pulsar(hoja.locator('[data-pr-meta]').filter(has_text=METAS[4]))
    else:
        pulsar(panel.locator('[data-clave="smart:m4"] [data-pr-ficha]'))
    expect(hoja.locator('#mt-f-edit')).to_be_visible()
    comparar(f'Meta concreta en {pulsaciones()}', [hoja.locator('h2').first.inner_text()], [METAS[4]])
    pulsar(hoja.locator('#mt-f-x'))
    expect(hoja).to_be_hidden()

    iniciar()
    if agrupado:
        pulsar(grupo)
        pulsar(hoja.locator('[data-ph-ver="h4"]'))
    else:
        pulsar(panel.locator('[data-clave="smart:m4"] [data-pr-ficha]'))
        pulsar(hoja.locator('[data-mt-v="m4-v"]'))
    expect(hoja.locator('#hs-focus')).to_be_visible()
    comparar(f'Hábito en {pulsaciones()}',
             [hoja.locator('h2').first.inner_text()], [HABITOS[4]])
    page.keyboard.press('Escape')
    expect(hoja).to_be_hidden()
    if agrupado:
        pulsar(panel.locator('[data-pr-individuales]'))
    comparar('metas disponibles en la vista individual',
             panel.locator('.pr-widget [data-pr-ficha] strong').all_text_contents(), METAS)


def probar(browser, etiqueta, contenido, pantalla, repeticiones):
    ancho, alto = pantalla
    page = browser.new_page(viewport={'width': ancho, 'height': alto}, timezone_id='America/Caracas',
                            is_mobile=ancho < 600, has_touch=ancho < 600, service_workers='block',
                            locale='es-ES', color_scheme='light')
    errores = []
    page.on('pageerror', lambda e: errores.append(e.stack))
    page.route('**/*', lambda r: r.fulfill(body=contenido, content_type='text/html')
               if r.request.url == APP else r.fulfill(json={}))
    try:
        version = preparar(page)
        r = medir(page, repeticiones)
        assert [r['ancho'], r['altoVentana']] == [ancho, alto]
        assert r['desborde'] <= 1, r
        assert (r['tarjetas'], r['hexagonos']) in [(47, 0), (0, 17)], r
        print(f"\n{ancho}×{alto} · {etiqueta} · v{version} · HTML {sha256(contenido).hexdigest()[:12]}")
        print(f"  Portada: {r['tarjetas']} tarjetas y {r['hexagonos']} hexágonos de áreas de Propósito.")
        print(f"  Alto del panel: {r['alto']:.0f} px. Final desde arriba: {r['fin']:.0f} px "
              f"({r['fin']/alto:.2f} pantallas). Desborde horizontal: {r['desborde']} px.")
        if r['agenda'] is not None:
            print(f"  Agenda empieza a {r['agenda']:.0f} px del inicio.")
        for nombre, serie in zip(['JS', 'JS + estilos y distribución'], zip(*r['muestras'])):
            assert median(serie) > 0
            print(f'  {nombre}: mediana {median(serie):.2f} ms, p90 {sorted(serie)[ceil(.9*len(serie))-1]:.2f} ms')
        rutas(page, bool(r['hexagonos']))
        assert not errores, errores
        return r
    finally:
        page.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', help='commit que se quiere comparar, por ejemplo 63fd7d4')
    parser.add_argument('--repeticiones', type=int, default=20)
    args = parser.parse_args()
    if args.repeticiones < 1:
        parser.error('Se requiere al menos una repetición.')
    versiones = {'actual': (ROOT / 'index.html').read_bytes()}
    if args.base:
        versiones[args.base] = referencia(args.base)
    with sync_playwright() as pw, pw.chromium.launch(executable_path=which('chromium')) as browser:
        print(f'Chromium {browser.version} sin interfaz, {system()} {machine()}, perfiles aislados sin red.')
        print('27/12/2026, 15:00 Caracas. 47 SMART, 17 áreas, 13 hábitos, 141 etapas y 3 fases.')
        print('Pantallas = distancia hasta el borde inferior de #pr-progreso / altura de la ventana.')
        print('Rutas escogidas desde arriba con destino conocido. Clics o toques reales, sin contar desplazamiento, escritura ni cierre.')
        print(f'prPintarMetas(): {CALENTAMIENTO} rondas de calentamiento + {args.repeticiones} por caso, una por frame.')
        print('Tiempo síncrono sin carga inicial ni pintura de GPU. Las cifras dependen de la máquina.')
        for i, pantalla in enumerate(PANTALLAS):
            orden = list(versiones) if i else list(reversed(versiones))
            datos = {k: probar(browser, k, versiones[k], pantalla, args.repeticiones) for k in orden}
            if args.base:
                base = datos[args.base]['fin']
                print(f"  Cambio en distancia al final: {(datos['actual']['fin']/base - 1)*100:+.1f} %")


if __name__ == '__main__':
    main()
