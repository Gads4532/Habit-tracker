"""Las pestañas conservan cada lectura sin tocar los intentos. Datos y red simulados."""
from pathlib import Path
from shutil import which

from playwright.sync_api import expect, sync_playwright


ROOT = Path(__file__).resolve().parents[1]


def probar(browser, ancho):
    p = browser.new_page(viewport={'width': ancho, 'height': 820}, has_touch=ancho < 600,
                         is_mobile=ancho < 600, color_scheme='dark' if ancho == 390 else 'light',
                         service_workers='block')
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
        window.hechos = {};
        window.abrir = (id,indice=false) => {
            const guia = id === 'D1', nombre = guia ? 'Estadística básica' : 'Cálculo II';
            const tema = guia ? 'Medidas de tendencia central' : 'Integración';
            const name = guia ? 'Media aritmética' : 'Antiderivación';
            const inicio = guia ? 1 : 356, fin = inicio + 3;
            const indiceInicial = {titulo:nombre, inicio, fin,
                grupos:[{nombre:tema, icono:'1', ids:[id]}],
                secciones:[{id, name, start:guia ? 3 : inicio, end:fin,
                    ex:[{n:1, p:inicio+2, x:.2, y:.3}]}]};
            if (guia) indiceInicial.archivos = [
                {archivo:10, tipo:'Teoría', tema, nombre:name, start:1, end:2},
                {archivo:13, tipo:'Guía', tema, nombre:name, start:3, end:4, seccion:id}];
            abrirRevision({nombre, indiceInicial, ejercicioInicial:indice?'':id+'-1', vigente:()=>true,
                marcas:()=>hechos, marcar:k=>{hechos[k]={d:'2026-09-10'}}, salir:()=>{},
                pedir:async k=>{
                    const c = document.createElement('canvas');
                    c.width = 400 + Number(k.slice(1)); c.height = 1800;
                    c.getContext('2d').fillText(k, 30, 60);
                    return c.toDataURL().split(',')[1];
                }});
        };
    }""")
    lector = p.locator('revision-privada')
    ejercicio = lector.get_by_role('tab', name='Ejercicio', exact=True)
    teoria = lector.get_by_role('tab', name='Teoría', exact=True)
    papel = lector.locator('.papel:visible')
    hecho = lector.locator('[data-a=hecho]')

    def pagina(tab, n):
        expect(tab).to_have_attribute('aria-selected', 'true')
        expect(papel.locator('.hoja img')).to_have_js_property('naturalWidth', 400 + n)
        assert lector.locator('main').evaluate('el => el.scrollWidth <= el.clientWidth + 1')
        if tab is teoria:
            expect(hecho).to_be_hidden()
            expect(papel.locator('.marca')).to_be_hidden()
        else:
            expect(hecho).to_have_attribute('aria-pressed', 'false')

    def posicion():
        return papel.evaluate("el => [el.querySelector('.hoja').offsetWidth, el.scrollLeft, el.scrollTop]")

    def ampliar(y):
        lector.locator('[data-a=mas]:visible').click()
        papel.evaluate('(el, y) => el.scrollTo(45, y)', y)
        estado = posicion()
        assert estado[1:] == [45, y]
        return estado

    for seccion, inicio in [('D1', 1), ('5.1', 356)]:
        p.evaluate('id => abrir(id)', seccion)
        pagina(ejercicio, inicio + 2)
        expect(papel.locator('.marca')).to_be_visible()
        lector.locator('[data-a=masPagina]:visible').click()
        pagina(ejercicio, inicio + 3)
        enunciado = ampliar(125)
        teoria.click()
        pagina(teoria, inicio)
        lector.locator('[data-a=masPagina]:visible').click()
        pagina(teoria, inicio + 1)
        lectura = ampliar(237)
        ejercicio.click()
        pagina(ejercicio, inicio + 3)
        assert posicion() == enunciado
        ejercicio.press('ArrowRight')
        pagina(teoria, inicio + 1)
        expect(teoria).to_be_focused()
        assert posicion() == lectura
        teoria.press('ArrowLeft')
        pagina(ejercicio, inicio + 3)
        expect(ejercicio).to_be_focused()
        assert posicion() == enunciado
        assert p.evaluate('hechos') == {}
        lector.locator('[data-a=cerrar]').click()
        expect(lector).to_have_count(0)
    # En Cálculo no hace falta elegir antes un número de ejercicio.
    p.evaluate("abrir('5.1',true)")
    acceso = lector.get_by_role('button', name='Ver teoría', exact=True)
    acceso.click()
    pagina(teoria, 356)
    lector.locator('[data-a=atras]').click()
    lector.locator('[data-tema="0"]').click()
    acceso.press('Enter')
    pagina(teoria, 356)
    expect(lector.locator('.ficha')).to_contain_text('Antiderivación')
    lector.locator('[data-a=atras]').click()
    expect(lector.locator('.cab')).to_contain_text('0 de 1 hechos')
    acceso.click()
    pagina(teoria, 356)
    lector.locator('[data-a=masPagina]').click()
    pagina(teoria, 357)
    ejercicio.click()
    pagina(ejercicio, 358)
    teoria.click()
    pagina(teoria, 357)
    lector.get_by_role('button', name='Abrir libro').click()
    expect(lector.locator('#ri-pag')).to_have_value('357')
    assert p.evaluate('hechos') == {}
    lector.locator('[data-a=cerrar]').click()
    assert not errores, errores
    print(ancho, 'Teoría desde el índice y la sección. Las pestañas conservan página, zoom y posición sin registrar intentos.')
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw, pw.chromium.launch(executable_path=which('chromium')) as browser:
        for ancho in [320, 390, 1280]:
            probar(browser, ancho)
