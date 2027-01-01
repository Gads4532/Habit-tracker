"""Alta y renovación de Notion sin red externa. Ejecutar con python tests/notion-conexion-ui.py."""
import re
import runpy
from pathlib import Path
from shutil import which
from uuid import uuid4

from playwright.sync_api import expect, sync_playwright


soporte = runpy.run_path(str(Path(__file__).with_name("notion-destinos-ui.py")))
TOKEN = "ntn_ficticio_solo_pruebas"
RECHAZADO = "ntn_permiso_caducado"
URL_PAGINA = "https://www.notion.so/Una-pagina-0123456789abcdef0123456789abcdef"


class Proveedor(soporte["Proveedor"]):
    def __init__(self):
        super().__init__(vinculado=False)
        self.conexiones = []
        self.permisos = []

    def responder(self, ruta):
        headers = ruta.request.headers
        permiso = headers.get("x-notion-token")
        if permiso:
            self.permisos.append(permiso)
        if permiso == RECHAZADO:
            return ruta.fulfill(status=401, json={"code": "unauthorized"})
        if headers.get("x-notion-connection") == "connect":
            self.conexiones.append(permiso)
        return super().responder(ruta)


def sin_secreto(pagina):
    assert pagina.evaluate("""token => [localStorage, sessionStorage].every(
        almacen => !JSON.stringify(almacen).includes(token)
    )""", TOKEN), "El permiso quedó en el almacenamiento del navegador"


def panel(pagina):
    expect(pagina.locator("#nw-check")).to_be_visible()
    expect(pagina.locator("#nw-check [data-nwk]")).to_have_count(5)
    expect(pagina.locator("#nt-tok")).to_have_count(0)
    sin_secreto(pagina)


def alta_y_renovacion(browser, ancho):
    proveedor = Proveedor()
    contexto, p, errores = soporte["dispositivo"](browser, ancho, proveedor)
    try:
        enlace = p.locator("#nw-token-link")
        expect(enlace).to_be_visible()
        expect(enlace).to_have_attribute("href", re.compile(r"^https://(www\.)?notion\.so/developers/tokens/?$"))
        campo = p.locator("#nt-tok")
        expect(campo).to_have_attribute("type", "password")
        campo.fill(URL_PAGINA)
        p.locator("#nt-con").click()
        expect(p.locator("#nt-err")).to_be_visible()
        expect(p.locator("#nt-err")).to_have_text(re.compile(r"\S"))
        assert not proveedor.conexiones and not proveedor.permisos

        p.locator("#nw-tipos summary").click()
        p.locator('[data-nta="diario"]').uncheck()
        p.locator("#nw-tipos summary").click()
        campo.fill(TOKEN)
        campo.press("Enter")
        destinos = soporte["listo"](p, proveedor)
        sin_secreto(p)
        p.locator("#nw-auto-cerrar").click()
        p.evaluate("window.cxAbrirNotion()")
        panel(p)
        p.locator("#nt-avz details summary").click()
        expect(p.locator('[data-nta="diario"]')).not_to_be_checked()
        expect(p.locator('[data-nta="estudio"]')).to_be_checked()
        expect(p.locator('[data-nta="emociones"]')).to_have_count(0)
        p.evaluate("""() => {
            const x = {id:'diario-privado', d:dayKey(new Date()), txt:'Solo en la app'};
            state.enfoque.diario.push(x);
            jrEnviarAuto(x);
        }""")
        assert p.evaluate("ntaOpc.lista().length === 0")
        p.locator("#nt-avz details summary").click()
        p.locator('[data-el="diario"]').click()
        filtro = p.locator("#nt-pages input[type=search]")
        filtro.fill("estudio")
        expect(p.locator("#nt-pages [data-pg]:visible")).to_have_count(1)
        filtro.fill("sin coincidencias")
        expect(p.locator("#nt-pages [data-pg]:visible")).to_have_count(0)
        p.locator("#nt-volver").click()
        panel(p)
        assert proveedor.ids_guardados() == destinos
        p.locator("#nw-probar").click()
        expect(p.locator(".nw-st").last).to_have_text("Acceso confirmado", timeout=25000)
        p.locator("#nw-renovar").click()
        expect(campo).to_be_visible()
        expect(campo).to_have_value("")
        campo.fill(RECHAZADO)
        campo.press("Enter")
        expect(p.locator("#nt-err")).to_contain_text("Notion rechazó")
        assert proveedor.ids_guardados() == destinos
        p.locator("#nw-cerrar").click()
        panel(p)

        # Otro dispositivo ya renovó el permiso que aquí figura como rechazado.
        p.locator("#nt-cancel").click()
        p.evaluate("""() => {
            const key = 'rumbo-notion-cuenta:qa';
            const cuenta = JSON.parse(localStorage.getItem(key));
            cuenta.malo = {k: 'secreto', en: Date.now()};
            localStorage.setItem(key, JSON.stringify(cuenta));
        }""")
        proveedor.conexion["version"] = str(uuid4())
        p.evaluate("window.cxAbrirNotion()")
        panel(p)
        p.wait_for_function("""version => {
            const cuenta = JSON.parse(localStorage.getItem('rumbo-notion-cuenta:qa'));
            return cuenta.version === version && !cuenta.malo;
        }""", arg=proveedor.conexion["version"])
        p.locator("#nt-cancel").click()
        p.evaluate("""document.querySelector('.tab[data-view="journal"]').click()""")
        p.locator("#jr-new").click()
        p.locator("#jr-txt").fill("Prueba de guardado local")
        expect(p.locator("#jr-ok")).to_have_text("Guardar")
        expect(p.locator("#jr-manual")).to_be_visible()
        p.locator("#jr-ok").click()
        expect(p.locator("#jr-nt")).to_contain_text("Tú eliges")
        p.evaluate("ntaOpc.correr()")
        assert p.evaluate("state.enfoque.diario.some(x=>x.txt==='Prueba de guardado local'&&!x.notion)")
        assert proveedor.ids_guardados() == destinos and len(proveedor.altas) == 6
        assert proveedor.conexiones == [TOKEN] and set(proveedor.permisos) == {TOKEN, RECHAZADO}
        assert not errores and not proveedor.inesperadas, (errores, proveedor.inesperadas)
    finally:
        contexto.close()


def cambio_de_cuenta(browser, ancho):
    proveedor = Proveedor()
    contexto, p, errores = soporte["dispositivo"](browser, ancho, proveedor)
    try:
        campo = p.locator("#nt-tok")
        campo.fill(TOKEN)
        assert p.evaluate("saveAuth({uid:'qa2', access_token:'prueba2', expires_at: Date.now()+86400000})")
        expect(p.locator("#sheet")).to_be_hidden()
        expect(campo).to_have_value("")
        sin_secreto(p)
        p.evaluate("window.cxAbrirNotion()")
        expect(campo).to_be_visible()
        expect(campo).to_have_value("")
        assert not proveedor.conexiones and not proveedor.permisos
        assert not errores and not proveedor.inesperadas, (errores, proveedor.inesperadas)
    finally:
        contexto.close()


def acceso_directo(browser):
    proveedor = Proveedor()
    ctx = browser.new_context(viewport={"width": 320, "height": 640}, service_workers="block")
    ctx.route("**/*", proveedor.responder)
    p = ctx.new_page()
    try:
        p.goto(soporte["APP"] + "?v=notion")
        expect(p.locator("#nw-entrar")).to_be_visible()
        expect(p.locator("#nw-cuenta")).to_be_visible()
        expect(p.locator("#nt-tok")).to_have_count(0)
        assert not proveedor.conexiones and not proveedor.permisos
    finally:
        ctx.close()


def conexion_parcial(browser):
    proveedor = Proveedor()
    ctx, p, errores = soporte["dispositivo"](browser, 390, proveedor)
    try:
        p.locator("#nw-cerrar").click()
        pagina = proveedor.objeto("page", "Prueba")
        proveedor.conexion = {"connected": True, "version": str(uuid4()),
                              "config": {"diario": {"id": pagina["id"], "t": "Prueba"}}}
        p.locator("#pr-cx").click()
        expect(p.locator("#cx-nt")).to_contain_text("1 de 5 destinos")
        expect(p.locator("#s-nt")).to_have_text("Completar")
        assert not proveedor.altas and not errores
    finally:
        ctx.close()


if __name__ == "__main__":
    with sync_playwright() as pw:
        with pw.chromium.launch(executable_path=which("chromium") or which("chromium-browser")) as browser:
            acceso_directo(browser)
            conexion_parcial(browser)
            for ancho in (360, 1280):
                alta_y_renovacion(browser, ancho)
                cambio_de_cuenta(browser, ancho)
                print(ancho, "alta, renovación y cambio de cuenta OK", flush=True)
