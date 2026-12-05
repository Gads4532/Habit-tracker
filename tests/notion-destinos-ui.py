"""Prueba la guía real sin cuentas externas. Ejecutar con python tests/notion-destinos-ui.py."""
from copy import deepcopy
from pathlib import Path
from shutil import which
from urllib.parse import urlsplit
from uuid import UUID, uuid4

from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / "index.html").read_text()
APP = "https://app.test/"
TITULOS = {
    "diario": "📓 Journaling", "estudio": "📚 Estudio", "pizarras": "💡 Ideas y pizarras",
    "quiero": "🌱 Quiero desarrollar y hacer", "tareas": "✅ Tareas",
}


def texto(titulo):
    return [{"type": "text", "plain_text": titulo, "text": {"content": titulo}}]


def titulo(item):
    partes = item.get("title", [])
    if not partes:
        partes = next((p["title"] for p in item["properties"].values() if p["type"] == "title"), [])
    return "".join(p.get("plain_text") or p["text"]["content"] for p in partes)


class Proveedor:
    """Simula objetos, permisos y revisiones que se comparten entre los dos navegadores."""
    def __init__(self, vinculado=True):
        self.objetos = {}
        self.archivos = {}
        self.bloques = {}
        self.permite_raiz = True
        self.fallo_busqueda = False
        self.permite_escritura = True
        self.perder_respuesta = None
        self.retener_raiz = False
        self.responder_raiz = None
        self.altas = []
        self.inesperadas = []
        self.conexion = {
            "connected": vinculado, "version": str(uuid4()) if vinculado else None,
            "config": {"ws": "Pruebas", "guia": 2} if vinculado else {},
        }

    def objeto(self, clase, nombre, padre=None, propiedades=None):
        identificador = str(UUID(int=len(self.objetos) + 1))
        if propiedades is None:
            propiedades = {"Nombre": {"title": {}}, "Fecha": {"date": {}}} if clase == "database" else {"title": {"title": texto(nombre)}}
        props = {k: {"id": k, "type": next(iter(v)), **v} for k, v in propiedades.items()}
        obj = {"object": clase, "id": identificador, "url": "https://www.notion.so/" + identificador,
               "parent": padre or {"type": "workspace", "workspace": True}, "properties": props, "archived": False}
        if clase == "database":
            obj["title"] = texto(nombre)
        self.objetos[identificador] = obj
        self.bloques[identificador] = []
        return obj

    def agregar_bloques(self, ident, bloques):
        nuevos = []
        for bloque in deepcopy(bloques):
            bloque.update(object="block", id=str(uuid4()), archived=False)
            self.bloques[ident].append(bloque)
            nuevos.append(bloque)
        return nuevos

    def responder(self, ruta):
        req = ruta.request
        if req.url.startswith(APP):
            return ruta.fulfill(body=HTML, content_type="text/html")
        if "/functions/v1/notion" not in req.url:
            return ruta.fulfill(json=[])
        accion = req.headers.get("x-notion-connection")
        path = urlsplit(req.headers.get("x-notion-path", "")).path.strip("/")
        partes = path.split("/")
        if len(partes) == 3 and partes[0] == "file_uploads" and partes[2] == "send" and req.method == "POST":
            archivo = partes[1]
            assert archivo in self.archivos and req.headers["content-type"] == "image/png"
            contenido = req.post_data_buffer
            assert contenido.startswith(bytes.fromhex("89504e470d0a1a0a"))
            self.archivos[archivo] = contenido
            return ruta.fulfill(json={"id": archivo, "status": "uploaded"})
        datos = req.post_data_json if req.post_data else {}
        if accion:
            if accion != "status":
                if datos.get("version") != self.conexion["version"]:
                    return ruta.fulfill(status=409, json={"code": "conflict"})
                self.conexion = {"connected": True, "config": deepcopy(datos["config"]), "version": str(uuid4())}
            return ruta.fulfill(json=self.conexion)
        metodo = req.method
        if path == "file_uploads" and metodo == "POST":
            assert datos["content_type"] == "image/png" and datos["filename"].endswith(".png")
            ident = str(uuid4())
            self.archivos[ident] = None
            return ruta.fulfill(json={"id": ident, "status": "pending"})
        if path == "users/me":
            return ruta.fulfill(json={"object": "user", "bot": {"workspace_name": "Pruebas"}})
        if path == "search":
            if self.fallo_busqueda:
                return ruta.abort()
            clase = datos.get("filter", {}).get("value")
            consulta = datos.get("query", "").casefold()
            encontrados = [o for o in self.objetos.values()
                           if (not clase or o["object"] == clase) and consulta in titulo(o).casefold()]
            return ruta.fulfill(json={"results": encontrados, "has_more": False})
        if len(partes) == 3 and partes[0] == "blocks" and partes[2] == "children":
            if metodo == "PATCH":
                nuevos = self.agregar_bloques(partes[1], datos["children"])
                return ruta.fulfill(json={"results": nuevos, "has_more": False})
            hijos = [
                {"id": o["id"], "type": "child_" + o["object"], "child_" + o["object"]: {"title": titulo(o)}}
                for o in self.objetos.values() if o["parent"].get("page_id") == partes[1]
            ]
            for bloque in deepcopy(self.bloques.get(partes[1], [])):
                contenido = bloque[bloque["type"]]
                if bloque["type"] == "image" and contenido["type"] == "file_upload":
                    ident = contenido.pop("file_upload")["id"]
                    contenido.update(type="file", file={"url": "https://notion.test/" + ident})
                for t in contenido.get("rich_text", contenido.get("caption", [])):
                    t["plain_text"] = t["text"]["content"]
                hijos.append(bloque)
            return ruta.fulfill(json={"results": hijos, "has_more": False})
        if len(partes) == 3 and partes[2] == "query":
            return ruta.fulfill(json={"results": [], "has_more": False})
        if len(partes) == 2 and partes[0] in ("databases", "data_sources", "pages"):
            obj = self.objetos.get(partes[1])
            if not obj:
                return ruta.fulfill(status=404, json={"object": "error", "code": "object_not_found"})
            return ruta.fulfill(json=obj)
        if metodo == "POST" and path in ("databases", "pages"):
            padre = datos.get("parent", {})
            if not self.permite_escritura:
                return ruta.fulfill(status=403, json={"object": "error", "code": "restricted_resource",
                                                     "message": "Permission to insert content is required."})
            if padre.get("workspace") and not self.permite_raiz:
                return ruta.fulfill(status=400, json={"object": "error", "code": "validation_error",
                                                     "message": "An integration must supply a parent page ID"})
            nombre = "".join(p["text"]["content"] for p in datos.get("title", []))
            obj = self.objeto("database" if path == "databases" else "page", nombre, padre, datos["properties"])
            self.agregar_bloques(obj["id"], datos.get("children", []))
            self.altas.append((titulo(obj), obj["parent"]))
            if self.retener_raiz and padre.get("workspace"):
                self.retener_raiz = False
                self.responder_raiz = lambda: ruta.fulfill(json=obj)
                return
            if self.perder_respuesta == titulo(obj):
                self.perder_respuesta = None
                return ruta.abort()
            return ruta.fulfill(json=obj)
        self.inesperadas.append((metodo, path))
        return ruta.fulfill(status=400, json={"object": "error", "code": "invalid_request"})

    def ids_guardados(self):
        c = self.conexion["config"]
        return {k: c.get("pageId") if k == "pizarras" else c.get(k, {}).get("id") for k in TITULOS}


def dispositivo(browser, ancho, proveedor):
    contexto = browser.new_context(viewport={"width": ancho, "height": 844}, service_workers="block")
    contexto.route("**/*", proveedor.responder)
    pagina = contexto.new_page()
    errores = []
    pagina.on("pageerror", lambda e: errores.append(str(e)))
    pagina.clock.install(time="2026-12-05T16:00:00Z")
    pagina.goto(APP)
    pagina.evaluate("saveAuth({uid: 'qa', access_token: 'prueba', expires_at: Date.now()+86400000})")
    pagina.locator("#pr-cx").click()
    pagina.locator("#s-nt").click()
    return contexto, pagina, errores


def listo(pagina, proveedor):
    expect(pagina.locator('#nw-auto[data-estado="listo"]')).to_be_visible(timeout=65000)
    expect(pagina.locator("[data-nwa-k]")).to_have_count(5)
    pagina.wait_for_function("""() => {
      const c = JSON.parse(localStorage.getItem('rumbo-notion-cuenta:qa'));
      return c && !c.pendiente && c.config.pageId && c.config.tareas?.id;
    }""")
    ids = proveedor.ids_guardados()
    assert len(set(ids.values())) == 5 and all(ids.values()), ids
    assert not proveedor.inesperadas, proveedor.inesperadas
    return ids


def alta(browser, ancho):
    proveedor = Proveedor(vinculado=False)
    ctx, p, errores = dispositivo(browser, ancho, proveedor)
    p.locator("#nt-tok").fill("ntn_ficticio_solo_pruebas")
    p.locator("#nt-con").click()
    ids = listo(p, proveedor)
    raiz = proveedor.conexion["config"]["raiz"]["id"]
    assert len(proveedor.altas) == 6 and all(proveedor.objetos[i]["parent"]["page_id"] == raiz for i in ids.values())
    assert not p.locator("#nw-pags").is_visible()
    ctx.close()
    # Nuevo dispositivo: los destinos ya elegidos provienen de la cuenta.
    ctx, p, errores2 = dispositivo(browser, ancho, proveedor)
    p.wait_for_function("JSON.parse(localStorage.getItem('rumbo-notion-cuenta:qa'))?.config?.tareas?.id")
    assert proveedor.ids_guardados() == ids and len(proveedor.altas) == 6
    assert not errores + errores2, errores + errores2
    ctx.close()


def recuperar_existentes(browser, ancho):
    proveedor = Proveedor()
    prefijados = {}
    proveedor.objeto("database", "Journaling personal 2024")
    raiz = proveedor.objeto("page", "Organización Personal")
    for k, t in TITULOS.items():
        prefijados[k] = proveedor.objeto("page" if k == "pizarras" else "database", t,
                                         {"type": "page_id", "page_id": raiz["id"]})["id"]
    ctx, p, errores = dispositivo(browser, ancho, proveedor)
    assert listo(p, proveedor) == prefijados
    assert not proveedor.altas and not errores, (proveedor.altas, errores)
    enviar_por_tipo(p, proveedor, prefijados)
    assert not errores and not proveedor.inesperadas, (errores, proveedor.inesperadas)
    ctx.close()


def enviar_por_tipo(p, proveedor, ids):
    p.evaluate("""() => {
      const fecha = dayKey(new Date());
      const diario = {id: 'entrada-qa', d: fecha, h: '09:00', tipo: 'diario', txt: 'Diario de prueba', cambiado: 1};
      state.enfoque.diario.push(diario);
      state.enfoque.buenas.push({d: fecha, items: ['Un buen día']});
      state.enfoque.reflexiones.push({id:'reflexion-qa', tipo:'intro', d:fecha, fin:true, r:{txt:'Aprendí algo'}});
      state.enfoque.pizarras.push({id:'pizarra-qa', nombre:'Pizarra de prueba', els:[{id:'nota-qa',t:'nota',txt:'Un dibujo',x:10,y:15,w:120,h:80,c:1}]});
      state.tareas.items.push({id: 'tarea-qa', titulo: 'Tarea de prueba', fecha});
      est.crear({nombre: 'Ruta de prueba', materiaNombre: 'Biología', temas: ['Ecología'], fecha, metaTipo: 'ej', metaEj: 5});
      jrEnviarAuto(diario);
      tdOpc.guardar('Objetivo de prueba', 'hacer');
    }""")
    for fuente in ({"tareaId": "tarea-qa"}, {"nota": {"titulo": "Idea de prueba", "detalle": "Esquema"}}):
        resultado = p.evaluate("src => cxOpc.enviarA('notion', src)", fuente)
        assert not resultado.get("err"), resultado
    p.evaluate("tdOpc.enviar()")
    p.evaluate("ntaOpc.lista()")
    p.clock.fast_forward(25000)
    p.evaluate("ntaOpc.correr()")
    esperados = [("tareas", "Tarea de prueba"), ("pizarras", "Idea de prueba"), ("diario", "Journaling"),
                 ("quiero", "Objetivo de prueba"), ("estudio", "Ruta de prueba"),
                 ("diario", "Agradecimiento"), ("diario", "Reflexión"), ("pizarras", "Pizarra de prueba")]

    def entregados():
        return [sum(nombre.startswith(prefijo) and ids[clave] in (padre.get("database_id"), padre.get("page_id"))
                    for nombre, padre in proveedor.altas) for clave, prefijo in esperados]

    # El final se comprueba por la entrega de estos ejemplos al proveedor, aunque haya otros trabajos en cola.
    p.expose_function("notionEjemplosEntregados", lambda: all(entregados()))
    p.wait_for_function("""async () => {
      await ntaOpc.correr();
      return await notionEjemplosEntregados() && !!state.enfoque.pizarras.find(b => b.id === 'pizarra-qa')?.notion?.hash;
    }""", timeout=60000)
    assert entregados() == [1] * len(esperados), proveedor.altas
    destino = p.evaluate("state.enfoque.pizarras.find(b => b.id === 'pizarra-qa').notion.id")
    imagenes = [bloque["image"] for bloque in proveedor.bloques[destino] if bloque["type"] == "image"]
    assert len(imagenes) == 1 and proveedor.archivos[imagenes[0]["file_upload"]["id"]]



def permiso_y_reintento(browser, ancho):
    proveedor = Proveedor()
    proveedor.permite_raiz = False
    padre = proveedor.objeto("page", "Mi espacio compartido")
    otro = proveedor.objeto("page", "Otra página compartida")
    proveedor.fallo_busqueda = True
    ctx, p, errores = dispositivo(browser, ancho, proveedor)
    expect(p.locator('#nw-auto[data-estado="error"], #nw-auto[data-estado="pendiente"]')).to_be_visible(timeout=70000)
    assert not proveedor.altas
    proveedor.fallo_busqueda = False
    p.locator("#nw-auto-reintentar").click()
    expect(p.locator("#nw-auto-pagina")).to_be_visible(timeout=50000)
    assert not proveedor.altas
    p.locator("#nw-auto-pagina").click()
    p.locator(f'[data-nwpg="{padre["id"]}"]').click()
    ids = listo(p, proveedor)
    assert len(proveedor.altas) == 5
    assert all(proveedor.objetos[i]["parent"].get("page_id") == padre["id"] for i in ids.values())
    assert otro["id"] not in ids.values() and not errores, errores
    ctx.close()


def destinos_ambiguos(browser, ancho):
    proveedor = Proveedor()
    raiz = proveedor.objeto("page", "Organización Personal")
    padre = {"type": "page_id", "page_id": raiz["id"]}
    candidatas = [proveedor.objeto("database", "Tareas", padre) for _ in range(2)]
    ctx, p, errores = dispositivo(browser, ancho, proveedor)
    expect(p.locator('#nw-auto[data-estado="pendiente"]')).to_be_visible(timeout=60000)
    assert not proveedor.ids_guardados()["tareas"] and len(proveedor.altas) == 4
    p.locator("#nw-auto-ajustar").click()
    p.locator("[data-el=tareas]").click()
    p.locator(f'[data-pg="{candidatas[1]["id"]}"]').click()
    p.wait_for_function("""id => {
      const c = JSON.parse(localStorage.getItem('rumbo-notion-cuenta:qa'));
      return !c.pendiente && c.config.tareas?.id === id;
    }""", arg=candidatas[1]["id"])
    assert proveedor.ids_guardados()["tareas"] == candidatas[1]["id"] and len(proveedor.altas) == 4
    assert not errores, errores
    ctx.close()


def sin_permiso_de_escritura(browser, ancho):
    proveedor = Proveedor()
    proveedor.permite_escritura = False
    ctx, p, errores = dispositivo(browser, ancho, proveedor)
    expect(p.locator("#nw-auto-reintentar")).to_be_visible(timeout=60000)
    assert not proveedor.altas and not any(proveedor.ids_guardados().values())
    proveedor.permite_escritura = True
    p.locator("#nw-auto-reintentar").click()
    listo(p, proveedor)
    assert len(proveedor.altas) == 6 and not errores, (proveedor.altas, errores)
    ctx.close()


def respuesta_perdida(browser, ancho):
    # Notion creó Tareas, pero la respuesta se perdió. El segundo intento debe encontrarla.
    proveedor = Proveedor()
    proveedor.perder_respuesta = TITULOS["tareas"]
    ctx, p, errores = dispositivo(browser, ancho, proveedor)
    expect(p.locator('#nw-auto:not([data-estado="preparando"])')).to_be_visible(timeout=65000)
    if p.locator("#nw-auto-reintentar").is_visible():
        p.locator("#nw-auto-reintentar").click()
    listo(p, proveedor)
    assert len(proveedor.altas) == 6 and not errores, (proveedor.altas, errores)
    ctx.close()


def dos_dispositivos(browser, ancho):
    proveedor = Proveedor()
    proveedor.retener_raiz = True
    c1, p1, e1 = dispositivo(browser, ancho, proveedor)
    # Espera la escritura aceptada por el proveedor antes de abrir el segundo dispositivo.
    if proveedor.responder_raiz is None:
        p1.wait_for_event("request", predicate=lambda r: r.headers.get("x-notion-path") == "pages" and r.method == "POST")
    c2, p2, e2 = dispositivo(browser, ancho, proveedor)
    expect(p2.locator('#nw-auto[data-estado="preparando"]')).to_be_visible()
    assert proveedor.conexion["config"]["turnoDestinos"]["id"]
    proveedor.responder_raiz()
    primeros = listo(p1, proveedor)
    assert listo(p2, proveedor) == primeros
    assert len(proveedor.altas) == 6 and not e1 + e2, (proveedor.altas, e1 + e2)
    c1.close()
    c2.close()


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which("chromium") or which("chromium-browser"))
        for ancho in (390, 1280):
            for prueba in (alta, recuperar_existentes, permiso_y_reintento, respuesta_perdida, destinos_ambiguos, sin_permiso_de_escritura, dos_dispositivos):
                prueba(browser, ancho)
                print(ancho, prueba.__name__, "OK", flush=True)
