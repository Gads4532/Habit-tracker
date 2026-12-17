"""Registro y aislamiento de cuentas en dos navegadores con Supabase simulado en memoria."""
from pathlib import Path
from shutil import which
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
APP = 'https://app.test/'
ANA = '00000000-0000-4000-8000-000000000001'
LEO = '00000000-0000-4000-8000-000000000002'
CORREO = {ANA: 'ana@example.test', LEO: 'leo@example.test'}
HABITO = {ANA: 'Leer el cuaderno Zafiro', LEO: 'Repasar el tema Cedro'}
INVITADO = 'Dibujar una nube Ámbar'


class Nube:
    def __init__(self):
        self.filas = {}
        self.lecturas = []
        self.errores = []
        self.revision = 0
        self.importar = False

    def responder(self, ruta):
        req = ruta.request
        url = urlsplit(req.url)
        if url.netloc == 'app.test' and url.path == '/' and req.resource_type == 'document':
            return ruta.fulfill(body=HTML, content_type='text/html')
        # Ninguna petición sale del navegador, tampoco las de servicios opcionales.
        if req.method == 'OPTIONS':
            return ruta.fulfill(status=204, headers={'access-control-allow-origin': '*',
                                'access-control-allow-headers': '*', 'access-control-allow-methods': '*'})
        if url.path in ('/auth/v1/signup', '/auth/v1/token'):
            datos = req.post_data_json
            uid = next(k for k, email in CORREO.items() if email == datos['email'])
            return ruta.fulfill(json={
                'access_token': 'sesion-' + uid, 'refresh_token': 'local-' + uid, 'expires_in': 3600,
                'user': {'id': uid, 'email': CORREO[uid],
                         'user_metadata': {'nombre': 'Ana' if uid == ANA else 'Leo'}},
            })
        if url.path == '/auth/v1/logout':
            return ruta.fulfill(status=204)
        if url.path == '/rest/v1/estados':
            uid = req.headers.get('authorization', '').removeprefix('Bearer sesion-')
            if uid not in CORREO:
                self.errores.append('Acceso a estados sin sesión')
                return ruta.fulfill(status=401, json={})
            if req.method == 'GET':
                if parse_qs(url.query).get('user_id') != ['eq.' + uid]:
                    self.errores.append('La consulta no se limita a la cuenta activa')
                    return ruta.fulfill(status=403, json={})
                self.lecturas.append(uid)
            else:
                fila = req.post_data_json
                ajeno = HABITO[LEO if uid == ANA else ANA]
                local_sin_permiso = INVITADO in req.post_data and (not self.importar or uid != LEO)
                if fila['user_id'] != uid or ajeno in req.post_data or local_sin_permiso:
                    self.errores.append('Se intentaron subir datos de otra persona')
                    return ruta.fulfill(status=403, json={})
                self.revision += 1
                fila['updated_at'] = f'2026-12-15T15:00:00.{self.revision:03}Z'
                self.filas[uid] = fila
            return ruta.fulfill(json=[self.filas[uid]] if uid in self.filas else [])
        if url.path.startswith('/rest/v1/'):
            return ruta.fulfill(json=[])
        return ruta.abort()


def abrir(browser, nube, ancho):
    ctx = browser.new_context(viewport={'width': ancho, 'height': 850}, has_touch=ancho < 600,
                              timezone_id='America/Caracas', service_workers='block')
    ctx.route('**/*', nube.responder)
    p = ctx.new_page()
    p.set_default_timeout(15000)
    p.set_default_navigation_timeout(30000)
    p.on('pageerror', lambda e: nube.errores.append(str(e)))
    p.clock.set_fixed_time('2026-12-15T15:00:00Z')
    p.goto(APP)
    return p


def sin_sesion(p):
    expect(p.locator('#acceso-personal')).to_be_visible()
    expect(p.locator('#acceso-crear')).to_be_visible()
    expect(p.locator('#acceso-entrar')).to_be_visible()
    expect(p.locator('#acceso-local')).to_be_visible()
    assert p.evaluate('!auth && !state.nombre && !state.habits.length && !state.tareas.items.length')
    for texto in [*HABITO.values(), *CORREO.values()]:
        assert texto not in p.locator('body').inner_text()


def sincronizada(p, uid):
    p.wait_for_function('uid => auth?.uid === uid && nubeLista && !writing && !dirty && !pending', arg=uid)
    expect(p.locator('#sync')).to_contain_text('Guardado en la nube')


def entrar(p, uid, alta=False, importar=None):
    if importar is None:
        p.locator('#acceso-crear' if alta else '#acceso-entrar').click()
    else:
        p.goto(APP + '?v=inicio')
        p.locator('#ini-perfil > summary').click()
        p.locator('#ini-entrar').click()
        expect(p.locator('#a-importar')).to_be_visible()
        expect(p.locator('#a-importar')).not_to_be_checked()
        if importar:
            p.locator('#a-importar').check()
    if alta:
        p.locator('#a-name').fill('Ana')
    p.locator('#a-email').fill(CORREO[uid])
    p.locator('#a-pass').fill('clave-simulada')
    # La aplicación recarga la página para descartar la memoria del perfil anterior.
    with p.expect_event('domcontentloaded', timeout=30000):
        p.locator('#a-go').click()
    sincronizada(p, uid)
    expect(p.locator('#acceso-personal')).to_be_hidden()
    p.goto(APP + '?v=hoy')
    sincronizada(p, uid)


def salir(p, invitado=False):
    p.goto(APP + '?v=inicio')
    p.locator('#ini-perfil > summary').click()
    with p.expect_event('domcontentloaded', timeout=30000):
        p.locator('#ini-salir').click()
    p.wait_for_function('!auth')
    if not invitado:
        p.goto(APP)
        sin_sesion(p)


def solo_su_habito(p, uid):
    expect(p.locator('#list .habit .name strong')).to_have_text([HABITO[uid]])
    assert p.evaluate('state.habits.map(h => h.nombre)') == [HABITO[uid]]
    ajeno = HABITO[LEO if uid == ANA else ANA]
    assert not p.evaluate('texto => JSON.stringify(state).includes(texto)', ajeno)


def crear_habito(p, uid=None):
    assert p.evaluate('state.habits.length') == 0
    p.locator('#add').click()
    p.locator('#hb-edit-nombre').fill(HABITO[uid] if uid else INVITADO)
    p.locator('#form button[type=submit]').click()
    if not uid:
        expect(p.locator('#list .habit .name strong')).to_have_text([INVITADO])
        return
    solo_su_habito(p, uid)
    sincronizada(p, uid)
    p.reload()
    sincronizada(p, uid)
    solo_su_habito(p, uid)


def probar_recarga(browser):
    nube = Nube()
    p = abrir(browser, nube, 390)
    entrar(p, ANA)
    dialogos = []

    def registrar(dialogo):
        dialogos.append(dialogo.type)
        dialogo.accept()

    p.on('dialog', registrar)
    # La creación real activa la protección de salida del navegador si la app la solicita.
    p.route('**/rest/v1/estados', lambda r: r.fulfill(status=503, json={})
            if r.request.method == 'POST' else r.fallback())
    p.locator('#add').click()
    p.locator('#hb-edit-nombre').fill(HABITO[ANA])
    p.locator('#form button[type=submit]').click()
    p.wait_for_function('pending && !writing')
    assert p.evaluate("""([uid, nombre]) => Object.keys(localStorage).filter(k =>
        localStorage.getItem(k).includes(nombre)).every(k => k.endsWith(':'+uid)) &&
        JSON.parse(localStorage.getItem('habit-tracker-v1:'+uid)).habits[0].nombre === nombre
    """, [ANA, HABITO[ANA]])
    p.unroute('**/rest/v1/estados')
    p.reload()
    assert not dialogos, dialogos
    sincronizada(p, ANA)
    solo_su_habito(p, ANA)
    assert nube.filas[ANA]['data']['habits'][0]['nombre'] == HABITO[ANA]

    # Si el guardado local falla, la sincronización en curso no tapa el aviso interno.
    # Al salir se reintenta la copia local y se recupera incluso sin respuesta del envío.
    p.locator('#add').click()
    p.keyboard.press('Escape')
    p.evaluate("""() => {
        cloudRef.set = () => new Promise(() => {});
        const escribir = Storage.prototype.setItem;
        Storage.prototype.setItem = function(k, valor) {
            if (k === KEY) throw new DOMException('Cuota temporal', 'QuotaExceededError');
            escribir.call(this, k, valor);
        };
        state.tareas.items.push({id:'pendiente',titulo:'Revisar el cuaderno',lista:'inbox'});
        save();
        Storage.prototype.setItem = escribir;
    }""")
    assert p.evaluate('writing && errorGuardarLocal')
    expect(p.locator('#sync.bad')).to_contain_text('No se guardó en este dispositivo')
    p.reload()
    assert not dialogos, dialogos
    sincronizada(p, ANA)
    assert p.evaluate("state.tareas.items.filter(t => t.id === 'pendiente').length") == 1
    assert [t['titulo'] for t in nube.filas[ANA]['data']['tareas']['items']
            if t['id'] == 'pendiente'] == ['Revisar el cuaderno']
    assert not nube.errores, nube.errores
    p.context.close()
    print('Recarga sin diálogos, reintento local y sincronización pendiente', flush=True)


def probar(browser):
    nube = Nube()
    movil = abrir(browser, nube, 390)
    sin_sesion(movil)
    entrar(movil, ANA, alta=True)
    crear_habito(movil, ANA)

    # El enlace común por sí solo no consulta ni descarga la cuenta del primer dispositivo.
    antes = list(nube.lecturas)
    escritorio = abrir(browser, nube, 1280)
    sin_sesion(escritorio)
    assert nube.lecturas == antes
    assert not escritorio.evaluate('texto => JSON.stringify(localStorage).includes(texto)', HABITO[ANA])

    # El acceso explícito sí recupera lo guardado desde el otro dispositivo.
    entrar(escritorio, ANA)
    assert ANA in nube.lecturas[len(antes):]
    solo_su_habito(escritorio, ANA)
    salir(escritorio)
    entrar(escritorio, LEO)
    crear_habito(escritorio, LEO)
    salir(escritorio)
    entrar(escritorio, ANA)
    solo_su_habito(escritorio, ANA)
    for uid in CORREO:
        assert [h['nombre'] for h in nube.filas[uid]['data']['habits']] == [HABITO[uid]]

    # Un invitado puede entrar sin que sus datos locales se importen por defecto.
    invitado = abrir(browser, nube, 390)
    invitado.locator('#acceso-local').click()
    invitado.goto(APP + '?v=hoy')
    crear_habito(invitado)
    entrar(invitado, LEO, importar=False)
    solo_su_habito(invitado, LEO)
    salir(invitado, invitado=True)
    invitado.goto(APP + '?v=hoy')
    expect(invitado.locator('#list .habit .name strong')).to_have_text([INVITADO])
    nube.importar = True
    entrar(invitado, LEO, importar=True)
    assert {h['nombre'] for h in nube.filas[LEO]['data']['habits']} == {INVITADO, HABITO[LEO]}
    assert [h['nombre'] for h in nube.filas[ANA]['data']['habits']] == [HABITO[ANA]]
    assert not nube.errores, nube.errores
    for p in (movil, escritorio, invitado):
        p.context.close()
    print('Enlace común, registro, cambio de cuenta y consentimiento de importación', flush=True)


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which('chromium'))
        try:
            probar_recarga(browser)
            probar(browser)
        finally:
            browser.close()
