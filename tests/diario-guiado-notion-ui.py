"""Diario guiado en una cuenta y un espacio Notion ficticios, sin tráfico externo."""
import json
from pathlib import Path
from runpy import run_path
from shutil import which
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


soporte = run_path(str(Path(__file__).with_name('notion-destinos-ui.py')))
APP = soporte['APP'] + '?v=journal'
FECHA = '2026-12-15'
BUENA = 'Este agradecimiento privado se queda fuera de la guía.'
RESPUESTA = 'Hoy dejé el teléfono en otra habitación.'
CAMBIO = 'Guardé el teléfono en el cajón antes de empezar.'


def texto(b):
    return ''.join(t['text']['content'] for t in b[b['type']].get('rich_text', []))


class Diario(soporte['Proveedor']):
    def __init__(self, base):
        super().__init__()
        destino = self.objeto('database' if base else 'page', 'Journaling')
        self.padre = {'database_id' if base else 'page_id': destino['id']}
        self.conexion['config']['diario'] = {
            'id': destino['id'], 't': 'Journaling', 'db': base,
            'props': {'title': 'Nombre', 'fecha': 'Fecha'} if base else {},
        }
        self.ajena = self.objeto('page', 'Journaling 15/12/2026', self.padre)['id']
        self.agregar_bloques(self.ajena, [{
            'type': 'paragraph', 'paragraph': {'rich_text': soporte['texto']('Entrada de ChatGPT')},
        }])
        self.ediciones = []

    def responder(self, ruta):
        req = ruta.request
        if '/functions/v1/notion' not in req.url or 'x-notion-connection' in req.headers:
            return super().responder(ruta)
        assert req.headers['authorization'] == 'Bearer prueba'
        path = urlsplit(req.headers.get('x-notion-path', '')).path.strip('/')
        if req.method == 'POST' and path == 'pages':
            assert req.post_data_json['parent'] == self.padre
        if req.method == 'PATCH' and path.startswith('pages/'):
            ident = path.split('/')[1]
            assert ident != self.ajena
            self.ediciones.append(ident)
            fila = self.objetos[ident]
            for k, valor in req.post_data_json['properties'].items():
                fila['properties'][k].update(valor)
            return ruta.fulfill(json=fila)
        if req.method == 'PATCH' and path.startswith('blocks/') and not path.endswith('/children'):
            assert req.post_data_json == {'archived': True}
            for ident, hijos in self.bloques.items():
                for bloque in hijos:
                    if path == 'blocks/' + bloque['id']:
                        assert ident != self.ajena
                        hijos.remove(bloque)
                        return ruta.fulfill(json={**bloque, 'archived': True})
        return super().responder(ruta)

    def comprobar(self, entrada, respuestas):
        pagina = entrada['notion']['id']
        assert pagina != self.ajena and len(self.altas) == 1
        assert soporte['titulo'](self.objetos[self.ajena]) == 'Journaling 15/12/2026'
        assert [texto(b) for b in self.bloques[self.ajena]] == ['Entrada de ChatGPT']
        assert entrada['tipo'] == 'reflexion' and entrada['d'] == FECHA
        fila = self.objetos[pagina]
        if 'database_id' in self.padre:
            props = fila['properties']
            assert props['Fecha']['date']['start'] == FECHA
            assert props['ID app']['rich_text'][0]['text']['content'] == 'j:' + entrada['id']
        titulo = soporte['titulo'](fila)
        guia = entrada['guia']
        assert titulo == f'Diario guiado · {guia["tema"]} · 15/12/2026'
        assert guia['respuestas'] == respuestas
        bloques = self.bloques[pagina]
        assert [texto(b) for b in bloques if b['type'] == 'heading_2'] == [guia['area'] + ' · ' + guia['tema']]
        preguntas = [i for i, b in enumerate(bloques) if b['type'] == 'heading_3']
        assert [texto(bloques[i]) for i in preguntas] == guia['preguntas']
        for i, respuesta in zip(preguntas, respuestas):
            assert bloques[i + 1]['type'] == 'paragraph'
            assert texto(bloques[i + 1]) == respuesta
        assert all(BUENA not in texto(b) for b in bloques)


def probar(browser, ancho, auto):
    nt = Diario(base=auto)
    ctx = browser.new_context(viewport={'width': ancho, 'height': 844}, has_touch=ancho < 600,
                              timezone_id='America/Caracas', service_workers='block')
    espera = []

    def responder(ruta):
        if not espera and ruta.request.headers.get('x-notion-connection') == 'status':
            espera.append(ruta)
        else:
            nt.responder(ruta)

    ctx.route('**/*', responder)
    p = ctx.new_page()
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.clock.install(time='2026-12-15T16:00:00Z')
    sesion = dict(uid='prueba', access_token='prueba', expires_at=4102444800000)
    ajustes = dict(on=True, tipos=dict(diario=auto, gratitud=False, reflexion=False))
    p.add_init_script('localStorage["habit-auth"] = ' + json.dumps(json.dumps(sesion)) +
                      ';localStorage["rumbo-nta-aj:prueba"] = ' + json.dumps(json.dumps(ajustes)))
    if auto:
        # La base ya dispone de la columna que identifica las entradas de esta app.
        base = nt.padre['database_id'].replace('-', '')
        cache = {'dbs': {base: {'p': 'ID app'}}}
        p.add_init_script('localStorage["rumbo-nta:prueba"] = ' + json.dumps(json.dumps(cache)))
    p.set_default_timeout(12000)
    panel = p.locator('#view-journal')
    campo = panel.locator('#jg-respuesta')

    def sin_envio():
        p.clock.fast_forward(25000)
        p.evaluate('window.ntaOpc.correr()')
        assert not p.evaluate("ntaOpc.lista().filter(x => x.tipo === 'diario')")
        assert not nt.altas and not nt.ediciones

    def entrada():
        [x] = p.evaluate('state.enfoque.diario')
        return x

    def abrir():
        p.wait_for_function("JSON.parse(localStorage.getItem('rumbo-notion-cuenta:prueba'))?.config?.diario?.id")
        assert p.evaluate('ntaOpc.aj().tipos.diario') == auto
        p.evaluate('n => { state.enfoque.buenas = [{d:today(), items:[n]}] }', BUENA)

    def envio_terminado(anterior=None):
        expect(panel.locator('#jg-hoy')).to_be_visible(timeout=15000)
        p.wait_for_function('''anterior => {
            const x = state.enfoque.diario[0];
            return x?.notion?.id && x.notion.hash && x.notion.hash !== anterior && !x.notionError;
        }''', arg=anterior)
        assert not errores and not nt.inesperadas, (errores, nt.inesperadas)
        return entrada()

    try:
        # Notion termina de conectar mientras se responde. El botón debe indicar qué se enviará.
        with p.expect_request(lambda r: r.headers.get('x-notion-connection') == 'status'):
            p.goto(APP)
        panel.locator('#jg-hoy').click()
        campo.fill(RESPUESTA)
        nt.responder(espera[0])
        abrir()
        boton = panel.locator('#jg-guardar' if auto else '#jg-enviar')
        expect(boton).to_be_visible()
        expect(boton).to_contain_text('Notion')
        expect(campo).to_have_value(RESPUESTA)
        panel.locator('#jg-volver').click()
        sin_envio()
        panel.locator('#jg-continuar').click()
        expect(campo).to_have_value(RESPUESTA)
        respuestas = [RESPUESTA]
        siguiente = panel.locator('#jg-sig')
        while siguiente.is_visible():
            assert len(respuestas) < 10
            siguiente.click()
            respuestas.append(f'Respuesta {len(respuestas) + 1} de la guía.')
            campo.fill(respuestas[-1])
        assert len(respuestas) >= 2
        panel.locator('#jg-guardar').click()
        if not auto:
            expect(panel.locator('#jg-hoy')).to_be_visible()
            sin_envio()
            local = entrada()
            assert not local.get('notion')
            panel.locator(f'[data-jr="{local["id"]}"]').first.click()
            panel.locator('#jg-enviar').click()
        inicial = envio_terminado()
        nt.comprobar(inicial, respuestas)

        # Una corrección tras volver a abrir el diario actualiza la misma página.
        p.reload()
        abrir()
        panel.locator(f'[data-jr="{inicial["id"]}"]').first.click()
        expect(campo).to_have_value(RESPUESTA)
        campo.fill(CAMBIO)
        p.clock.fast_forward(25000)
        p.evaluate('ntaOpc.correr()')
        assert not nt.ediciones
        nt.comprobar(inicial, respuestas)
        panel.locator('#jg-guardar' if auto else '#jg-enviar').click()
        actual = envio_terminado(inicial['notion']['hash'])
        assert inicial['id'] == actual['id'] and inicial['notion']['id'] == actual['notion']['id']
        # Guardar sin tocar las respuestas no vuelve a escribir en Notion.
        panel.locator(f'[data-jr="{actual["id"]}"]').first.click()
        expect(campo).to_have_value(CAMBIO)
        panel.locator('#jg-guardar' if auto else '#jg-enviar').click()
        expect(panel.locator('#jg-hoy')).to_be_visible()
        p.clock.fast_forward(25000)
        p.evaluate('ntaOpc.correr()')
        nt.comprobar(actual, [CAMBIO, *respuestas[1:]])
        assert nt.ediciones == [actual['notion']['id']]
        assert not errores and not nt.inesperadas, (errores, nt.inesperadas)
        print(ancho, 'envío automático' if auto else 'envío manual',
              'y edición de la misma página sin enviar borradores ni otros registros', flush=True)
    finally:
        ctx.close()


if __name__ == '__main__':
    with sync_playwright() as pw, pw.chromium.launch(executable_path=which('chromium')) as browser:
        probar(browser, 390, True)
        probar(browser, 1280, False)
