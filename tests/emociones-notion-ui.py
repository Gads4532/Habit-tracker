"""Envío manual de una emoción y actualización de su bloque en Notion simulado."""
from copy import deepcopy
import json
from pathlib import Path
from shutil import which
from urllib.parse import urlsplit
from uuid import uuid4

from playwright.sync_api import expect, sync_playwright


APP = 'https://app.test/?v=emociones'
HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
CUENTA, DESTINO, PAGINA, BLOQUE = (str(uuid4()) for _ in range(4))
ENLACE = 'https://www.notion.so/' + PAGINA.replace('-', '')
SENTIMIENTO = 'Me frustré al perder los apuntes'
MOTIVO = 'Olvidé guardar el archivo antes de cerrar'
ACCION = 'Buscar una copia de seguridad'
SOLUCION = 'Recuperé la copia del viernes'


def texto(bloque):
    return ''.join(t['text']['content'] for t in bloque['paragraph']['rich_text'])


class Notion:
    def __init__(self, base):
        self.base = base
        self.conexion = dict(connected=True, version=str(uuid4()), config={
            'diario': {'id': DESTINO, 't': 'Journaling de pruebas', 'db': base,
                       'props': {'title': 'Nombre', 'fecha': 'Fecha'} if base else {}},
        })
        self.pagina = None
        self.bloque = None
        self.externo = dict(object='block', id=str(uuid4()), type='paragraph', archived=False,
                            paragraph={'rich_text': [{'type': 'text', 'text': {'content': 'Nota externa'}}]})
        self.escrituras = []
        self.errores = []

    def responder(self, ruta):
        req = ruta.request
        if req.url == APP:
            return ruta.fulfill(body=HTML, content_type='text/html')
        if urlsplit(req.url).path != '/functions/v1/notion':
            return ruta.fulfill(json=[])
        assert req.headers.get('authorization') == 'Bearer simulada'
        if req.headers.get('x-notion-connection') == 'status':
            return ruta.fulfill(json=self.conexion)
        path = urlsplit(req.headers.get('x-notion-path', '')).path
        if req.method != 'GET':
            self.escrituras.append((req.method, path))
        if req.method == 'POST' and path == 'pages':
            d = req.post_data_json
            assert d['parent']['database_id' if self.base else 'page_id'] == DESTINO
            if self.base:
                assert d['properties']['Nombre']['title'][0]['text']['content'].startswith('Emociones')
                assert d['properties']['Fecha']['date']['start'] == '2026-12-15'
            self.pagina = dict(object='page', id=PAGINA, url=ENLACE, parent=d['parent'],
                               properties=d['properties'], archived=False, in_trash=False)
            bloque, = d['children']
            assert bloque['type'] == 'paragraph'
            self.bloque = dict(bloque, id=BLOQUE, object='block', archived=False)
            return ruta.fulfill(json=self.pagina)
        if req.method == 'GET' and path == 'pages/' + PAGINA:
            return ruta.fulfill(json=self.pagina)
        if req.method == 'GET' and path == f'blocks/{PAGINA}/children':
            # Una nota ajena ocupa el primer puesto. Solo se puede modificar el bloque de la app.
            hijos = deepcopy([self.externo, self.bloque])
            for hijo in hijos:
                for t in hijo['paragraph']['rich_text']:
                    t['plain_text'] = t['text']['content']
            return ruta.fulfill(json={'results': hijos, 'has_more': False})
        if req.method == 'PATCH' and path == 'blocks/' + BLOQUE:
            d = req.post_data_json
            assert not d.get('archived') and 'rich_text' in d['paragraph']
            self.bloque.update(d)
            return ruta.fulfill(json=self.bloque)
        self.errores.append((req.method, path))
        return ruta.fulfill(status=400, json={'object': 'error', 'message': 'Petición inesperada'})


def probar(browser, ancho):
    nt = Notion(base=ancho > 850)
    p = browser.new_page(viewport={'width': ancho, 'height': 844}, has_touch=ancho < 600,
                         timezone_id='America/Caracas', service_workers='block', reduced_motion='reduce')
    p.route('**/*', nt.responder)
    p.on('pageerror', lambda e: nt.errores.append(str(e)))
    p.clock.install(time='2026-12-15T16:00:00Z')
    auth = dict(uid=CUENTA, access_token='simulada', expires_at=4102444800000)
    p.add_init_script('localStorage.setItem("habit-auth",' + json.dumps(json.dumps(auth)) + ')')
    p.goto(APP)

    def comprobar_envio_manual():
        # Dejar transcurrir el tiempo de espera del envío automático de Journaling.
        p.clock.fast_forward(25000)
        p.evaluate('window.ntaOpc.correr()')
        assert p.evaluate('window.ntaOpc.lista().length === 0')
        p.locator('[data-emo-notion]').click()
        expect(p.locator('#emo-confirmar-notion')).to_be_visible()

    p.locator('[data-emo-tipo="Tristeza"]').click()
    p.locator('#emo-sentimiento').fill(SENTIMIENTO)
    p.locator('#emo-motivo').fill(MOTIVO)
    p.locator('#emo-accion').fill(ACCION)
    p.locator('#emo-guardar').click()
    comprobar_envio_manual()
    assert nt.escrituras == [], nt.escrituras
    p.locator('#emo-confirmar-notion').click()
    expect(p.locator('#emo-abrir-notion')).to_have_attribute('href', ENLACE, timeout=10000)
    assert all(campo in texto(nt.bloque) for campo in ['Tristeza', SENTIMIENTO, MOTIVO, ACCION])
    assert nt.escrituras == [('POST', 'pages')]

    # Verificar que la relación persiste tras recargar y que editar no reenvía nada.
    p.reload()
    if ancho < 850:
        p.locator('#emo-tab-historial').click()
    p.locator('[data-emo-editar]').click()
    p.locator('#emo-solucion').fill(SOLUCION)
    p.locator('#emo-guardar').click()
    comprobar_envio_manual()
    assert nt.escrituras == [('POST', 'pages')]
    with p.expect_response(lambda r: r.request.headers.get('x-notion-path') == 'blocks/' + BLOQUE,
                           timeout=10000):
        p.locator('#emo-confirmar-notion').click()
    expect(p.locator('#emo-abrir-notion')).to_have_attribute('href', ENLACE)
    assert all(campo in texto(nt.bloque) for campo in ['Tristeza', SENTIMIENTO, MOTIVO, ACCION, SOLUCION])
    assert nt.escrituras == [('POST', 'pages'), ('PATCH', 'blocks/' + BLOQUE)], nt.escrituras
    # Un cambio hecho directamente en Notion debe quedar intacto.
    nt.bloque['paragraph']['rich_text'][0]['text']['content'] = 'Cambio externo'
    p.locator('[data-emo-editar]').click()
    p.locator('#emo-solucion').fill('Nueva solución')
    p.locator('#emo-guardar').click()
    comprobar_envio_manual()
    p.locator('#emo-confirmar-notion').click()
    expect(p.locator('#toast')).to_contain_text('El texto original cambió', timeout=10000)
    assert texto(nt.bloque).startswith('Cambio externo')
    assert len(nt.escrituras) == 2
    assert not nt.errores, nt.errores
    p.close()
    print(ancho, 'envío confirmado, misma página y nota externa intacta', flush=True)


if __name__ == '__main__':
    with sync_playwright() as pw:
        with pw.chromium.launch(executable_path=which('chromium')) as browser:
            for ancho in (390, 1366):
                probar(browser, ancho)
