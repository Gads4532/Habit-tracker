"""Buscador entre materias. Índices, enunciados, páginas, cuenta y red ficticios."""
from base64 import b64encode
import json
from pathlib import Path
from shutil import which
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright


ROOT = Path(__file__).resolve().parents[1]
UID = '00000000-0000-4000-8000-000000000075'


def seccion(ident, nombre, pagina, etiquetas):
    return {'id': ident, 'name': nombre, 'start': pagina, 'end': pagina,
            'ex': [{'n': n, 'p': pagina, 'x': .10, 'y': .12 * n,
                    **({'label': etiqueta} if etiqueta else {})}
                   for n, etiqueta in enumerate(etiquetas, 1)]}


def catalogo():
    def b64(dato):
        return b64encode(json.dumps(dato, ensure_ascii=False).encode()).decode()

    return {
        'demo-calc': {
            'indice': b64({
                'titulo': 'Cálculo aplicado', 'inicio': 12, 'fin': 13,
                'grupos': [{'nombre': 'Integración', 'ids': ['5.1', '5.2']}],
                'secciones': [
                    seccion('5.1', 'Integral indefinida', 12, [None] * 3),
                    seccion('5.2', 'Integración por sustitución', 13, [None] * 3),
                ],
            }),
            'buscador1': b64({'5.1-3': 'Calcula la función de costos marginales.',
                               '5.2-3': 'Calcula el volumen del depósito cilíndrico.'}),
        },
        'demo-est': {
            'indice55': b64({
                'titulo': 'Guías y libro', 'inicio': 25, 'fin': 26,
                'archivos': [
                    {'nombre': 'Práctica de Bayes', 'tipo': 'Guía', 'start': 25, 'end': 25},
                    {'nombre': 'Libro de ejercicios', 'tipo': 'Libro', 'start': 26, 'end': 26},
                ],
                'grupos': [{'nombre': 'Probabilidad', 'ids': ['D4', 'L5.R']}],
                'secciones': [
                    seccion('D4', 'Teorema de Bayes', 25, [None, None]),
                    seccion('L5.R', 'Repaso de distribuciones', 26, ['5-56', '5-57']),
                ],
            }),
            'buscador1': b64({'D4-2': 'Una empresa reparte mercancía en vehículos.',
                               'L5.R-1': 'Se cuentan clientes en una sucursal bancaria.'}),
        },
    }


def probar(browser, ancho):
    p = browser.new_page(viewport={'width': ancho, 'height': 820}, has_touch=True, is_mobile=True,
                         timezone_id='America/Caracas', service_workers='block')
    p.set_default_timeout(30000)
    errores, pedidos, datos = [], [], catalogo()
    p.on('pageerror', lambda e: errores.append(str(e)))
    for curso, paginas in [('demo-calc', (12, 13)), ('demo-est', (25, 26))]:
        for n in paginas:
            datos[curso]['p' + str(n)] = p.evaluate("""n => {
                const c=document.createElement('canvas'), ctx=c.getContext('2d');
                c.width=300+n; c.height=510;
                ctx.fillStyle='white'; ctx.fillRect(0,0,c.width,c.height);
                ctx.fillStyle='black'; ctx.fillText('Página '+n,40,90);
                return c.toDataURL('image/png').split(',')[1];
            }""", n)

    def responder(r):
        url = urlsplit(r.request.url)
        if url.netloc == 'app.test' and url.path == '/':
            return r.fulfill(body=(ROOT / 'index.html').read_bytes(), content_type='text/html')
        if url.netloc == 'app.test' and url.path.endswith('.mjs'):
            modulo = ROOT / url.path[1:]
            if modulo.is_file() and modulo.resolve().is_relative_to(ROOT.resolve()):
                return r.fulfill(body=modulo.read_bytes(), content_type='text/javascript')
        if url.path == '/rest/v1/estudio_material':
            q = parse_qs(url.query)
            assert r.request.headers.get('authorization') == 'Bearer ' + UID
            assert q['user_id'] == ['eq.' + UID]
            curso = q['curso'][0].removeprefix('eq.')
            clave = q['clave'][0].removeprefix('eq.')
            pedidos.append((curso, clave))
            valor = datos[curso].get(clave)
            return r.fulfill(json=[{'contenido': valor}] if valor else [])
        return r.fulfill(json=[] if '/rest/v1/' in url.path else {})

    p.route('**/*', responder)
    p.clock.set_fixed_time('2026-09-10T07:00:00-04:00')
    sesion = json.dumps({'uid': UID, 'access_token': UID, 'expires_at': 4102444800000})
    p.add_init_script('localStorage.setItem("habit-auth",' + json.dumps(sesion) + ')')
    p.goto('https://app.test/?v=estudio')
    p.evaluate("""() => {
        const crear=(nombre,total,hora)=> {
            const r=est.crear({materiaNombre:nombre,nombre:'Práctica de '+nombre,fecha:'2026-09-12',
                metaTipo:'ambas',metaEj:total,meta:{min:80},temas:[{t:'Práctica'}],
                config:{horaPref:hora,minDia:40,bloqueMin:40,vispera:'normal',repasos:false}});
            return {nombre,total,ruta:r.id,mod:Date.now(),hechos:{}};
        };
        state.enfoque.revisionEstudio={
            'demo-calc':crear('Cálculo II',6,'09:00'),
            'demo-est':{...crear('Estadística básica',4,'11:00'),indice:'indice55'}
        };
        save(); renderAll();
    }""")
    campo = p.locator('#be-query')
    lector = p.locator('revision-privada')
    resultados = p.locator('button[data-be-clave][data-be-curso]')

    def cabe():
        expect(campo).to_be_visible()
        assert campo.evaluate("""el => {
            const caja=el.closest('dialog') || el.parentElement;
            return caja.scrollWidth<=caja.clientWidth+1 &&
                   el.getBoundingClientRect().right<=innerWidth+1;
        }"""), ancho

    def entrar(vista):
        p.locator('#view-' + vista + ' button[data-buscar-ejercicios]:visible').first.tap()
        cabe()

    def buscar(texto, curso, clave):
        campo.fill(texto)
        primero = resultados.first
        expect(primero).to_have_attribute('data-be-curso', curso)
        expect(primero).to_have_attribute('data-be-clave', clave)
        assert primero.evaluate('el => el.scrollWidth <= el.clientWidth+1')
        cabe()
        return primero

    def abrir(texto, curso, clave, titulo, pagina, marcar=False):
        buscar(texto, curso, clave).tap()
        expect(lector.locator('header')).to_contain_text(titulo)
        expect(lector.locator('.hoja img').first).to_have_js_property('naturalWidth', 300 + pagina)
        expect(lector.locator('.hoja .marca')).to_be_visible()
        boton = lector.locator('[data-a=hecho]')
        if marcar:
            expect(boton).to_have_attribute('aria-pressed', 'false')
            boton.tap()
            expect(boton).to_have_attribute('aria-pressed', 'true')
        lector.locator('header [data-a=atras]').tap()
        expect(campo).to_have_value(texto)
        cabe()

    def filtro(ident, valor):
        control = p.locator('#be-' + ident)
        if not control.is_visible():
            control.locator('xpath=ancestor::details[1]/summary').tap()
        control.select_option(value=valor)

    # La lupa global lleva el texto a la búsqueda de materiales sin reescribirlo.
    p.locator('#buscar-opciones').tap()
    p.locator('#buscar-opciones-campo').fill('vehiculos')
    p.locator('#buscar-opciones-lista').get_by_text('Buscar en mis ejercicios', exact=True).tap()
    expect(campo).to_have_value('vehiculos')
    expect(resultados.first).to_have_attribute('data-be-clave','D4-2')
    p.locator('#be-cerrar').tap()
    entrar('estudio')
    buscar('deposito cilindrico', 'demo-calc', '5.2-3')
    buscar('vehiculos', 'demo-est', 'D4-2')
    assert all(not clave.startswith('p') for _, clave in pedidos), pedidos
    abrir('calculo 5.1 3', 'demo-calc', '5.1-3', 'Ejercicio 3 · 5.1', 12, True)
    abrir('estadistica bayes 2', 'demo-est', 'D4-2', 'Ejercicio 2 · D4', 25)
    abrir('5-56', 'demo-est', 'L5.R-1', 'Ejercicio 5-56 · L5.R', 26)
    campo.fill('')
    filtro('estado', 'hechos')
    expect(resultados).to_have_count(1)
    expect(resultados.first).to_have_attribute('data-be-clave', '5.1-3')
    filtro('estado', 'pendientes')
    filtro('curso', 'demo-calc')
    opcion = p.locator('#be-tema option').filter(has_text='Integral indefinida').first
    filtro('tema', opcion.get_attribute('value'))
    expect(resultados).to_have_count(2)
    assert set(resultados.evaluate_all('lista=>lista.map(b=>b.dataset.beClave)')) == {'5.1-1', '5.1-2'}
    cabe()
    p.reload()
    p.evaluate("document.querySelector('[data-view=agenda]').click()")
    entrar('agenda')
    buscar('calculo 5.1 3', 'demo-calc', '5.1-3').tap()
    expect(lector.locator('[data-a=hecho]')).to_have_attribute('aria-pressed', 'true')
    assert p.evaluate("""()=>{
        const cursos=state.enfoque.revisionEstudio;
        return Object.keys(cursos['demo-est'].hechos).length===0 &&
            cursos['demo-calc'].hechos['5.1-3'].intentos.length===1;
    }""")
    assert not errores, errores
    print(ancho, 'Búsqueda entre materias, etiquetas, enunciados, filtros, marca y vuelta', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw, pw.chromium.launch(executable_path=which('chromium')) as browser:
        for ancho in [320, 390]:
            probar(browser, ancho)
