"""Mide el arranque en Chromium de un HTML autónomo y local en UTF-8."""
import argparse
import gzip
from html.parser import HTMLParser
from pathlib import Path
from shutil import which
from statistics import median

from playwright.sync_api import sync_playwright


class Guiones(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.activo = False
        self.partes = []

    def handle_starttag(self, tag, attrs):
        if tag == 'script':
            a = dict(attrs)
            tipo = (a.get('type') or '').split(';')[0].strip().lower()
            self.activo = 'src' not in a and tipo in (
                '', 'module', 'application/javascript', 'text/javascript',
                'application/ecmascript', 'text/ecmascript')

    def handle_endtag(self, tag):
        if tag == 'script':
            self.activo = False

    def handle_data(self, data):
        if self.activo:
            self.partes.append(data)


def medir(browser, html, url, ventana):
    with browser.new_context(offline=True, service_workers='block', is_mobile=True,
                             has_touch=True, viewport={'width': 390, 'height': 812}) as contexto:
        contexto.route('**/*', lambda r: r.fulfill(body=html, content_type='text/html; charset=utf-8')
                       if r.request.url == url and r.request.is_navigation_request() else r.abort())
        contexto.route_web_socket('**/*', lambda ws: ws.close())
        pagina = contexto.new_page()
        errores = []
        pagina.on('pageerror', lambda e: errores.append(e))
        pagina.add_init_script("""{
            const tareas = []
            const observador = new PerformanceObserver(lote => tareas.push(...lote.getEntries()))
            observador.observe({type:'longtask', buffered:true})
            window.__medirTareas = () => tareas.concat(observador.takeRecords())
        }""")
        pagina.goto(url, wait_until='load')
        resultado = pagina.evaluate("""async ventana => {
            const nav = performance.getEntriesByType('navigation')[0]
            const fin = nav.loadEventEnd + ventana
            await new Promise(resolve => setTimeout(resolve, Math.max(0, fin - performance.now())))
            const tareas = window.__medirTareas().filter(t => t.startTime <= fin)
            function contar(raiz) {
                let n = 0, nodo
                const iter = document.createNodeIterator(raiz)
                while ((nodo = iter.nextNode())) {
                    n++
                    if (nodo.shadowRoot) n += contar(nodo.shadowRoot)
                }
                return n
            }
            return [nav.domContentLoadedEventEnd, nav.loadEventEnd, contar(document),
                    tareas.length, Math.max(0, ...tareas.map(t => t.duration))]
        }""", ventana)
        if errores:
            raise SystemExit(f'Arranque con errores de JavaScript · {len(errores)}')
        return resultado


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('html', type=Path)
    parser.add_argument('--consulta', default='', help='Parámetros sin el signo de interrogación')
    parser.add_argument('--muestras', type=int, default=3)
    parser.add_argument('--ventana', type=int, default=500, help='Milisegundos tras el evento load')
    args = parser.parse_args()
    if args.muestras < 1 or args.ventana < 0:
        parser.error('Usa al menos una muestra y una ventana de duración positiva o cero')
    html = args.html.read_bytes()
    guiones = Guiones()
    guiones.feed(html.decode('utf-8-sig'))
    guiones.close()
    for titulo, datos in [('HTML completo', html), ('JS integrado', ''.join(guiones.partes).encode())]:
        comprimido = gzip.compress(datos, compresslevel=6, mtime=0)
        print(f'{titulo} · {len(datos)} bytes · gzip {len(comprimido)} bytes')
    url = 'https://carga.test/' + ('?' + args.consulta if args.consulta else '')
    with sync_playwright() as pw:
        with pw.chromium.launch(executable_path=which('chromium')) as browser:
            print(f'Chromium {browser.version} · 390 × 812 px · hasta {args.ventana} ms tras load')
            print('Muestra | DOM listo ms | load ms | nodos | tareas largas | mayor tarea larga ms')
            filas = []
            for i in range(args.muestras):
                valores = medir(browser, html, url, args.ventana)
                filas.append(valores)
                print(i + 1, *(f'{x:.1f}' for x in valores), sep=' | ', flush=True)
            print('Mediana', *(f'{median(xs):.1f}' for xs in zip(*filas)), sep=' | ')


if __name__ == '__main__':
    main()
