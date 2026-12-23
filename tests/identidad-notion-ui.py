"""Alta y edición de una identidad en una cuenta ficticia. Se simula todo el tráfico."""
import json
from pathlib import Path
import runpy
from shutil import which
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


soporte = runpy.run_path(str(Path(__file__).with_name("notion-destinos-ui.py")))
TITULO = "Cómo me identifico"
ACTUA = "Cómo actúa esa persona"
CLAVE = "ID de la app"


def texto(fila, campo):
    tipo = "title" if campo == TITULO else "rich_text"
    return "".join(p["text"]["content"] for p in fila["properties"][campo][tipo])


def destino(req):
    return urlsplit(req.headers.get("x-notion-path", "")).path.strip("/")


class Proveedor(soporte["Proveedor"]):
    def __init__(self):
        super().__init__()
        raiz = self.objeto("page", "Espacio de prueba")
        padre = {"type": "page_id", "page_id": raiz["id"]}
        diario = self.objeto("database", "Journaling", padre)
        identidad = self.objeto("database", "Identidad", padre, {
            TITULO: {"title": {}}, ACTUA: {"rich_text": {}}, CLAVE: {"rich_text": {}},
        })
        self.conexion["config"]["diario"] = {"id": diario["id"], "t": "Journaling", "db": True}
        self.base = identidad["id"]
        self.consultas = []
        self.ediciones = []
        self.fallar = False

    def filas(self):
        return [obj for obj in self.objetos.values() if obj["parent"].get("database_id") == self.base]

    def responder(self, ruta):
        req = ruta.request
        if "/functions/v1/notion" not in req.url or "x-notion-connection" in req.headers:
            return super().responder(ruta)
        assert req.headers.get("authorization") == "Bearer prueba"
        assert "x-notion-token" not in req.headers
        path = destino(req)
        if req.method == "POST" and path == f"databases/{self.base}/query":
            assert self.conexion["config"].get("turnoDestinos")
            filtro = req.post_data_json["filter"]
            assert filtro["property"] == CLAVE
            clave = filtro["rich_text"]["equals"]
            self.consultas.append(clave)
            if self.fallar:
                return ruta.fulfill(status=400, json={"object": "error", "code": "validation_error",
                                                      "message": "Consulta de prueba rechazada"})
            filas = [f for f in self.filas() if texto(f, CLAVE) == clave]
            return ruta.fulfill(json={"object": "list", "results": filas, "has_more": False})
        if req.method == "POST" and path == "pages":
            assert self.conexion["config"].get("turnoDestinos")
            assert req.post_data_json["parent"]["database_id"] == self.base
            assert self.consultas, "Debe comprobar la clave antes de crear una fila"
        if req.method == "PATCH" and path.startswith("pages/"):
            assert self.conexion["config"].get("turnoDestinos")
            ident = path.split("/")[1]
            fila = self.objetos[ident]
            assert fila in self.filas()
            for campo, valor in req.post_data_json["properties"].items():
                fila["properties"][campo].update(valor)
            self.ediciones.append(ident)
            return ruta.fulfill(json=fila)
        return super().responder(ruta)


def enviar(p, proveedor, boton):
    # Esperar hasta que el puente confirme la liberación del turno entre dispositivos.
    def liberado(respuesta):
        req = respuesta.request
        return (req.headers.get("x-notion-connection") == "update" and respuesta.ok
                and "turnoDestinos" not in req.post_data_json["config"])

    with p.expect_response(liberado, timeout=25000):
        boton.click()
    assert "turnoDestinos" not in proveedor.conexion["config"]
    p.wait_for_function("""version => {
        const c = JSON.parse(localStorage.getItem('rumbo-notion-cuenta:qa'));
        return c?.version === version && !c.config.turnoDestinos;
    }""", arg=proveedor.conexion["version"])


def probar(browser, ancho):
    proveedor = Proveedor()
    ctx = browser.new_context(viewport={"width": ancho, "height": 810}, service_workers="block",
                              timezone_id="America/Caracas")
    ctx.route("**/*", proveedor.responder)
    p = ctx.new_page()
    errores = []
    p.on("pageerror", lambda e: errores.append(str(e)))
    sesion = json.dumps({"uid": "qa", "access_token": "prueba", "expires_at": 4102444800000})
    p.add_init_script('localStorage.setItem("habit-auth",' + json.dumps(sesion) + ')')
    try:
        p.goto(soporte["APP"] + "?v=identidad")
        p.wait_for_function("""() => JSON.parse(localStorage.getItem('rumbo-notion-cuenta:qa'))
            ?.config?.diario?.id""")
        p.locator("#idn-nueva").click()
        hoja = p.locator("#sheet-body")
        expect(hoja).to_contain_text(TITULO)
        expect(hoja).to_contain_text(ACTUA)
        t, a = p.locator("#idc-t"), p.locator("textarea#idc-actua")
        titulo, conducta = "Lector de prueba", "Leo un cuento antes de cenar."
        guardar = p.locator("#idc-ok")
        for nombre, descripcion in [("  ", conducta), (titulo, "  ")]:
            t.fill(nombre)
            a.fill(descripcion)
            if guardar.is_enabled():
                guardar.click()
            expect(a).to_be_visible()
            assert p.evaluate("!state.enfoque.identidades?.length")
            assert not proveedor.altas and not proveedor.consultas
        a.fill(conducta)
        proveedor.fallar = ancho == 360
        enviar(p, proveedor, guardar)
        if proveedor.fallar:
            local, = p.evaluate("state.enfoque.identidades")
            assert local["actua"] == conducta and not (local.get("notion") or {}).get("id")
            assert not proveedor.altas and not proveedor.filas()
            assert proveedor.consultas == [local["id"]]
            if p.locator("#idf-x").is_visible():
                p.locator("#idf-x").click()
            proveedor.fallar = False
            enviar(p, proveedor, p.locator("#view-identidad button[data-idn-reintento]"))
        p.wait_for_function("() => state.enfoque.identidades[0]?.notion?.id", timeout=25000)
        ident, = p.evaluate("state.enfoque.identidades")
        fila, = proveedor.filas()
        assert ident["notion"]["id"] == fila["id"]
        assert proveedor.consultas == [ident["id"]] * (2 if ancho == 360 else 1)
        assert texto(fila, TITULO) == ident["t"] == titulo
        assert texto(fila, ACTUA) == ident["actua"] == conducta
        assert texto(fila, CLAVE) == ident["id"]

        p.reload()
        p.locator(f'#view-identidad [data-ver="{ident["id"]}"]').click()
        expect(p.locator("#idf-t")).to_have_value(titulo)
        expect(p.locator("textarea#idf-actua")).to_have_value(conducta)
        assert p.evaluate("state.enfoque.identidades[0].notion.id") == fila["id"]
        nuevo, detalle = "Lector curioso", "Comparo dos cuentos y anoto sus diferencias."
        p.locator("#idf-t").fill(nuevo)
        p.locator("#idf-actua").fill(detalle)
        enviar(p, proveedor, p.locator("#idf-ok"))
        editada, = p.evaluate("state.enfoque.identidades")
        assert editada["id"] == ident["id"] and editada["notion"]["id"] == fila["id"]
        assert texto(fila, TITULO) == editada["t"] == nuevo
        assert texto(fila, ACTUA) == editada["actua"] == detalle
        assert texto(fila, CLAVE) == ident["id"]
        assert proveedor.ediciones == [fila["id"]]
        assert len(proveedor.altas) == 1 and proveedor.filas() == [fila]
        assert not errores and not proveedor.inesperadas, (errores, proveedor.inesperadas)
        print(ancho, "Identidad, validación, alta en Notion y edición sin duplicados", flush=True)
    finally:
        ctx.close()


if __name__ == "__main__":
    with sync_playwright() as pw:
        with pw.chromium.launch(executable_path=which("chromium") or which("chromium-browser")) as browser:
            for ancho in (360, 1280):
                probar(browser, ancho)
