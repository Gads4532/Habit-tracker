"""Lector de una sesión y retorno al programa completo, con material ficticio."""
from pathlib import Path
from shutil import which

from playwright.sync_api import expect, sync_playwright


ROOT = Path(__file__).resolve().parents[1]


def probar(browser, ancho):
    p = browser.new_page(viewport={'width': ancho, 'height': 820}, has_touch=True,
                         is_mobile=True, service_workers='block')
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))

    def responder(r):
        if r.request.url == 'https://app.test/':
            return r.fulfill(body='<meta name="viewport" content="width=device-width">', content_type='text/html')
        if r.request.url == 'https://app.test/revision-estudio.mjs':
            return r.fulfill(body=(ROOT / 'revision-estudio.mjs').read_bytes(), content_type='text/javascript')
        return r.abort()

    p.route('**/*', responder)
    p.goto('https://app.test/')
    p.evaluate("""async () => {
        const {abrirRevision} = await import('./revision-estudio.mjs');
        const secciones = ['A','B'].map(id => ({
            id, name:'Operaciones con figuras de diferentes colores', start:1, end:1,
            ex:[1,2,3].map(n => ({n, p:1, x:.2, y:n/5, label:id+'-'+n}))
        }));
        const libro = {inicio:1, fin:1, secciones,
            grupos:[{nombre:'Figuras', detalle:'Práctica', icono:1, ids:['A','B']}]};
        const indice = btoa(String.fromCharCode(...new TextEncoder().encode(JSON.stringify(libro))));
        const c = document.createElement('canvas');
        c.width=320; c.height=520;
        const imagen=c.toDataURL().split(',')[1], marcas={};
        window.abrir = (directo, seleccion) => abrirRevision({
            nombre:'Figuras', tituloSesion:'Sesión de prueba · Formas y colores',
            seleccion, directo, pedir: async clave => clave==='indice' ? indice : imagen,
            vigente:()=>true, salir:()=>{}, marcas:()=>marcas,
            marcar:clave=>{marcas[clave]={d:marcas[clave]?.d?'':'2026-09-10', mod:Date.now()}}
        });
    }""")
    lector = p.locator('revision-privada')
    filas = lector.locator('[data-sesion]')
    asignadas = ['B-3', 'no-existe', 'A-2', 'B-3']

    def abrir(directo, claves=asignadas):
        p.evaluate('([directo, claves]) => abrir(directo, claves)', [directo, claves])

    def cerrar():
        lector.locator('[data-a=cerrar]').click()
        expect(lector).to_have_count(0)

    def cabe():
        for selector in ('dialog', 'main', 'footer'):
            assert lector.locator(selector).evaluate('el => el.scrollWidth <= el.clientWidth + 1'), selector

    def ejercicio(etiqueta):
        expect(lector.locator('header')).to_contain_text('Ejercicio ' + etiqueta)
        expect(lector.locator('.hoja .marca')).to_be_visible()
        cabe()

    abrir(False)
    expect(lector.locator('h1')).to_contain_text('Sesión de prueba')
    expect(filas).to_have_count(2)
    expect(filas.first).to_contain_text('B-3')
    expect(filas.last).to_contain_text('A-2')
    expect(filas.last).to_contain_text('Pendiente')
    cabe()
    teoria = lector.get_by_role('tab', name='Teoría')
    lector.get_by_role('button', name='Ver teoría').click()
    expect(teoria).to_have_attribute('aria-selected', 'true')
    expect(lector.locator('header')).to_contain_text('B-3')
    lector.locator('[data-a=atras]').click()
    expect(filas.first).to_contain_text('Pendiente')
    lector.locator('[data-a=seguir]').click()
    ejercicio('B-3')
    expect(lector.locator('[data-a=prev]')).to_be_disabled()
    lector.locator('[data-a=hecho]').click()
    expect(lector.locator('#ri-progreso')).to_contain_text('1 de 2')
    lector.locator('[data-a=sig]').click()
    ejercicio('A-2')
    expect(lector.locator('[data-a=sig]')).to_be_disabled()
    lector.locator('[data-a=prev]').click()
    ejercicio('B-3')
    lector.locator('[data-a=atras]').click()
    expect(filas.first).to_contain_text('Hecho')
    cerrar()

    abrir('teoria')
    expect(teoria).to_have_attribute('aria-selected', 'true')
    expect(lector.locator('header')).to_contain_text('A-2')
    cerrar()
    abrir(True)
    ejercicio('A-2')
    lector.locator('[data-a=hecho]').click()
    lector.locator('[data-a=sesion]').click()
    expect(lector.locator('[data-a=seguir]')).to_have_count(0)
    cerrar()
    abrir('teoria')
    expect(teoria).to_have_attribute('aria-selected', 'true')
    expect(lector.locator('header')).to_contain_text('B-3')
    cerrar()
    abrir(True)
    expect(filas).to_have_count(2)
    expect(lector.locator('.hero')).to_contain_text('2 de 2')
    expect(lector.locator('[data-a=seguir]')).to_have_count(0)
    lector.locator('[data-a=inicio]').click()
    expect(lector.locator('.hero')).to_contain_text('de 6')
    lector.locator('[data-tema="0"]').click()
    lector.locator('[data-n="1"]').click()
    ejercicio('A-1')
    lector.locator('[data-a=sig]').click()
    ejercicio('A-2')
    expect(lector.locator('[data-a=sig]')).to_be_enabled()
    lector.locator('[data-a=inicio]').click()
    lector.locator('[data-a=sesion]').click()
    filas.first.click()
    ejercicio('B-3')
    lector.locator('[data-a=hecho]').click()
    cerrar()
    abrir(True)
    ejercicio('B-3')
    cerrar()
    abrir(False, [])
    expect(lector.locator('.hero')).to_contain_text('de 6')
    expect(lector.locator('[data-a=sesion]')).to_have_count(0)
    cerrar()
    assert not errores, errores
    print(ancho, 'Sesión, navegación restringida, lista completa y acceso al curso verificados', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw, pw.chromium.launch(executable_path=which('chromium')) as browser:
        for ancho in [320, 390]:
            probar(browser, ancho)
