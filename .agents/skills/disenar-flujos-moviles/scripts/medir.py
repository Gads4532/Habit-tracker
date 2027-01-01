"""Mide un recorrido táctil de una aplicación local de una sola página."""
import argparse
import re
from pathlib import Path
from shutil import which

from playwright.sync_api import Error, expect, sync_playwright


def comprobar_ancho(pagina, ancho):
    exceso = pagina.evaluate("""() => {
        const raiz = document.documentElement
        const caja = document.querySelector('dialog[open]')
        return Math.max(raiz.scrollWidth - innerWidth, raiz.clientWidth - innerWidth,
                        innerWidth - window.visualViewport.width,
                        caja ? caja.scrollWidth - caja.clientWidth : 0)
    }""")
    if exceso > 1 or pagina.evaluate('innerWidth') > ancho + 1:
        raise ValueError('Revisa el ancho de la pantalla y el desplazamiento horizontal')


def medir(browser, html, opciones, ancho):
    url = 'https://movil.test/' + ('?' + opciones.consulta if opciones.consulta else '')
    with browser.new_context(viewport={'width': ancho, 'height': opciones.alto}, is_mobile=True,
                             has_touch=True, offline=True, service_workers='block') as contexto:
        contexto.route('**/*', lambda r: r.fulfill(body=html, content_type='text/html')
                       if r.request.url == url and r.request.is_navigation_request() else r.abort())
        contexto.route_web_socket('**/*', lambda ws: ws.close())
        pagina = contexto.new_page()
        pagina.set_default_timeout(8000)
        errores = []
        pagina.on('pageerror', lambda error: errores.append(error))
        pagina.add_init_script("""addEventListener('pointerdown', () => {
            window.__inicioToque = performance.now()
        }, true)""")
        pagina.goto(url)
        print(f'{ancho} px · Toques previstos {len(opciones.paso)}')
        for i, (origen, resultado) in enumerate(opciones.paso, 1):
            control = pagina.locator(origen)
            destino = pagina.locator(resultado)
            control.wait_for(state='visible')
            comprobar_ancho(pagina, ancho)
            if destino.is_visible():
                raise ValueError(f'El resultado del paso {i} ya está visible')
            caja = control.bounding_box()
            if not caja:
                raise ValueError(f'El control del paso {i} desapareció antes del toque')
            avisos = []
            if min(caja['width'], caja['height']) < 44:
                avisos.append('área menor de 44 × 44 px')
            try:
                expect(control).to_have_accessible_name(re.compile(r'\S'), timeout=250)
            except AssertionError:
                avisos.append('revisar nombre accesible')
            control.tap()
            destino.wait_for(state='visible')
            tiempo = pagina.evaluate("""() => new Promise(resolve => requestAnimationFrame(() =>
                requestAnimationFrame(() => resolve(Math.round(performance.now() - window.__inicioToque)))
            ))""")
            if not isinstance(tiempo, int):
                raise ValueError(f'El paso {i} requiere un resultado dentro de la misma página')
            comprobar_ancho(pagina, ancho)
            print(' · '.join([f'Toque {i}', origen, f'{tiempo} ms', *avisos]))
        if errores:
            raise ValueError(f'Errores de JavaScript durante el recorrido · {len(errores)}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('html', type=Path)
    parser.add_argument('--consulta', default='', help='Parámetros de inicio sin el signo de interrogación')
    parser.add_argument('--paso', action='append', nargs=2, required=True, metavar=('CONTROL', 'RESULTADO'))
    parser.add_argument('--anchos', type=int, nargs='+', default=[320, 390])
    parser.add_argument('--alto', type=int, default=812)
    opciones = parser.parse_args()
    html = opciones.html.read_bytes()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which('chromium'))
        try:
            for ancho in opciones.anchos:
                medir(browser, html, opciones, ancho)
        except (Error, ValueError) as error:
            raise SystemExit(f'{ancho} px · {error}') from error
        finally:
            browser.close()


if __name__ == '__main__':
    main()
