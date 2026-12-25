"""Prueba las pizarras en Chromium, con un proveedor Notion local. Requiere Playwright."""
from base64 import b64encode
from copy import deepcopy
from os import environ
from pathlib import Path
from shutil import which
from urllib.parse import urlsplit
from uuid import uuid4

from playwright.sync_api import sync_playwright


HTML = (Path(__file__).resolve().parents[1] / "index.html").read_text()
APP = "https://app.test/"
DESTINO = str(uuid4())
PIZARRA = {
    "id": "pizarra-prueba", "nombre": "Mapa del proyecto", "creado": 1, "cambiado": 1,
    "els": [
        {"id": "zona", "t": "zona", "x": -240, "y": -110, "w": 470, "h": 360, "c": 2, "txt": "Plan semanal"},
        {"id": "idea", "t": "nota", "x": -130, "y": -6, "w": 118, "h": 78, "c": 0, "angulo": 30, "txt": "Leer primero"},
        {"id": "texto", "t": "texto", "x": -160, "y": 170, "c": 0, "txt": "Fin del plan"},
        {"id": "flecha", "t": "flecha", "x1": 10, "y1": 98, "x2": 120, "y2": 136, "c": 1},
        {"id": "trazo", "t": "trazo", "p": [-20, 200, 15, 220, 32, 180, 51, 194], "c": 3},
    ]
}


def texto_bloque(bloque):
    return "".join(t.get("text", {}).get("content", "") for t in bloque[bloque["type"]].get("rich_text", []))


class Notion:
    def __init__(self):
        self.paginas = {}
        self.bloques = {}
        self.archivos = {}
        self.fallar_subida = False
        self.perder_respuesta = False
        self.intentos = 0
        self.inesperado = []

    def agregar(self, pagina, bloques):
        nuevos = []
        for b in deepcopy(bloques):
            b.update(id=str(uuid4()), archived=False)
            self.bloques[pagina].append(b)
            nuevos.append(b)
        return nuevos

    def responder(self, ruta):
        req = ruta.request
        if req.url == APP:
            return ruta.fulfill(body=HTML, content_type="text/html")
        if "/functions/v1/notion" not in req.url:
            return ruta.fulfill(json=[])
        if req.headers.get("x-notion-connection") == "status":
            return ruta.fulfill(json={"connected": True, "version": "fixture",
                                      "config": {"pageId": DESTINO, "pageTitle": "Ideas"}})
        path = urlsplit(req.headers.get("x-notion-path", "")).path.strip("/")
        if path.startswith("file_uploads/") and path.endswith("/send"):
            self.intentos += 1
            if self.fallar_subida:
                return ruta.fulfill(status=400, json={"object": "error", "message": "Fallo de prueba al subir el PNG"})
            archivo = path.split("/")[1]
            assert archivo in self.archivos and req.headers["content-type"] == "image/png"
            self.archivos[archivo] = req.post_data_buffer
            return ruta.fulfill(json={"id": archivo, "status": "uploaded"})
        datos = req.post_data_json if req.post_data else {}
        if path == "file_uploads" and req.method == "POST":
            assert datos["content_type"] == "image/png" and datos["filename"].endswith(".png")
            assert not datos["filename"].endswith(".png.png")
            archivo = str(uuid4())
            self.archivos[archivo] = None
            return ruta.fulfill(json={"id": archivo, "status": "pending"})
        if path == "pages" and req.method == "POST":
            assert datos["parent"] == {"page_id": DESTINO}
            pagina = str(uuid4())
            self.paginas[pagina] = {"object": "page", "id": pagina, "url": "https://www.notion.so/" + pagina,
                                    "parent": datos["parent"], "properties": datos["properties"]}
            self.bloques[pagina] = []
            self.agregar(pagina, datos.get("children", []))
            return ruta.fulfill(json=self.paginas[pagina])
        partes = path.split("/")
        if len(partes) == 2 and partes[0] == "pages" and partes[1] in self.paginas:
            pg = self.paginas[partes[1]]
            if req.method == "PATCH":
                pg.update(datos)
            return ruta.fulfill(json=pg)
        if len(partes) == 3 and partes[0] == "blocks" and partes[2] == "children":
            pg = partes[1]
            if req.method == "PATCH" and pg in self.paginas:
                items = self.agregar(pg, datos["children"])
                if self.perder_respuesta:
                    self.perder_respuesta = False
                    return ruta.abort()
            else:
                items = deepcopy([b for b in self.bloques.get(pg, []) if not b["archived"]])
                for b in items:
                    if b["type"] == "image" and b["image"].get("type") == "file_upload":
                        archivo = b["image"].pop("file_upload")["id"]
                        b["image"].update(type="file", file={"url": "https://notion.test/" + archivo})
                    for t in b[b["type"]].get("rich_text", b[b["type"]].get("caption", [])):
                        t["plain_text"] = t["text"]["content"]
            return ruta.fulfill(json={"results": items, "has_more": False})
        if len(partes) == 2 and partes[0] == "blocks" and req.method in {"DELETE", "PATCH"}:
            for bloques in self.bloques.values():
                for b in bloques:
                    if b["id"] == partes[1]:
                        b.update(archived=True)
                        return ruta.fulfill(json=b)
        if path == "search":
            return ruta.fulfill(json={"results": [], "has_more": False})
        self.inesperado.append((req.method, path))
        return ruta.fulfill(status=400, json={"message": path})


def esperar(p, condicion, intentos=80):
    for _ in range(intentos):
        if condicion():
            return
        p.clock.run_for(500)
        p.wait_for_timeout(40)
    assert condicion(), "La operación no terminó"


def prueba(browser, ancho):
    proveedor = Notion()
    ctx = browser.new_context(viewport={"width": ancho, "height": 850}, service_workers="block")
    ctx.route("**/*", proveedor.responder)
    p = ctx.new_page()
    errores = []
    p.on("pageerror", lambda e: errores.append(str(e)))
    p.clock.install(time="2026-12-05T16:00:00Z")
    p.goto(APP)
    p.evaluate("""b => {
      saveAuth({uid:'qa',access_token:'prueba',expires_at:Date.now()+86400000});
      state.enfoque.pizarras.push(b);
      document.querySelector('.tabs .tab[data-view="pizarra"]').click();
    }""", PIZARRA)
    p.locator('[data-b="pizarra-prueba"]').click()
    p.locator(".pz-archivo summary").click()
    p.locator("#pz-nt").click()
    vinculo = lambda: p.evaluate("state.enfoque.pizarras[0].notion || null")
    esperar(p, lambda: vinculo() and vinculo().get("hash"))
    ref = vinculo()
    assert len(proveedor.paginas) == 1
    pagina = ref["id"]
    activos = lambda: [b for b in proveedor.bloques[pagina] if not b["archived"]]
    imagen = lambda: next(b for b in activos() if b["type"] == "image")
    arch = imagen()["image"]["file_upload"]["id"]
    datos = proveedor.archivos[arch]
    assert datos.startswith(b"\x89PNG\r\n\x1a\n") and len(datos) < 5 * 1024 * 1024
    contiene = lambda t: any(t in texto_bloque(b) for b in activos())
    assert all(contiene(t) for t in ["Plan semanal", "Leer primero", "Fin del plan"])
    colores = p.evaluate("""async encoded => {
      const bytes=Uint8Array.from(atob(encoded),c=>c.charCodeAt(0));
      const bmp=await createImageBitmap(new Blob([bytes],{type:'image/png'}));
      const lienzo=document.createElement('canvas');lienzo.width=bmp.width;lienzo.height=bmp.height;
      const ctx=lienzo.getContext('2d');ctx.drawImage(bmp,0,0);
      const rgba=ctx.getImageData(0,0,bmp.width,bmp.height).data;
      const pixeles={'ffe066':0,'e03131':0,'2f9e44':0}, filas=[];
      for(let y=0;y<bmp.height;y++){
        let inicio=Infinity,fin=-1;
        for(let x=0;x<bmp.width;x++) {
          const i=(y*bmp.width+x)*4, rgb=((rgba[i]<<16)+(rgba[i+1]<<8)+rgba[i+2]).toString(16);
          if(Object.hasOwn(pixeles,rgb)) pixeles[rgb]++;
          if(rgb==='ffe066'){inicio=Math.min(inicio,x);fin=x;}
        }
        if(fin-inicio>8) filas.push(inicio);
      }
      return {pixeles,giro:Math.max(...filas)-Math.min(...filas),ancho:bmp.width,alto:bmp.height};
    }""", b64encode(datos).decode())
    assert all(n > 5 for n in colores["pixeles"].values()), colores
    assert colores["giro"] >= 15 and min(colores["ancho"], colores["alto"]) > 250, colores
    if ancho > 900 and environ.get("PIZARRA_PNG_MUESTRA"):
        Path(environ["PIZARRA_PNG_MUESTRA"]).write_bytes(datos)

    externo = proveedor.agregar(pagina, [{"type": "paragraph", "paragraph": {
        "rich_text": [{"type": "text", "text": {"content": "Anotación manual del usuario"}}]}}])[0]["id"]
    p.evaluate("state.enfoque.pizarras[0].els.find(e=>e.id==='idea').txt='Ya leí el tema'")
    proveedor.fallar_subida = True
    p.locator(".pz-archivo summary").click()
    p.locator("#pz-nt").click()
    esperar(p, lambda: proveedor.intentos == 2 and p.locator("#pz-nt").is_enabled())
    assert vinculo()["hash"] == ref["hash"] and imagen()["image"]["file_upload"]["id"] == arch
    proveedor.fallar_subida = False
    p.locator(".pz-archivo summary").click()
    p.locator("#pz-nt").click()
    esperar(p, lambda: vinculo()["hash"] != ref["hash"] and not vinculo().get("limpiar"))
    assert len(proveedor.paginas) == 1 and vinculo()["id"] == pagina
    assert contiene("Ya leí el tema") and not contiene("Leer primero")
    assert len([b for b in activos() if b["type"] == "image"]) == 1
    assert any(b["id"] == externo for b in activos())

    # Notion accepted the append, but the client never received its response.
    p.evaluate("state.enfoque.pizarras[0].els.find(e=>e.id==='idea').txt='Nueva revisión'")
    proveedor.perder_respuesta = True
    p.locator(".pz-archivo summary").click()
    p.locator("#pz-nt").click()
    esperar(p, lambda: not proveedor.perder_respuesta and p.locator("#pz-nt").is_enabled())
    p.locator(".pz-archivo summary").click()
    p.locator("#pz-nt").click()
    esperar(p, lambda: p.locator("#pz-nt").is_enabled() and not vinculo().get("limpiar"))
    assert vinculo()["id"] == pagina and len(proveedor.paginas) == 1
    assert [b["type"] for b in activos()].count("image") == 1
    assert sum("Nueva revisión" in texto_bloque(b) for b in activos()) == 1
    assert not contiene("Ya leí el tema") and any(b["id"] == externo for b in activos())

    p.evaluate("""() => {
      state.enfoque.pizarras.push({id:'solo-dibujo',nombre:'Boceto',creado:1,els:[
        {id:'trazo',t:'trazo',p:[-20,-30,10,35,60,-10],c:3}
      ]});
      ntaOpc.lista();
    }""")
    esperar(p, lambda: p.evaluate("!!state.enfoque.pizarras.find(b=>b.id==='solo-dibujo').notion?.hash"), 150)
    assert len(proveedor.paginas) == 2

    # An older export stored only the Notion page ID. If someone moved that page,
    # exporting to the selected destination must leave the moved page untouched.
    pagina_antigua = str(uuid4())
    proveedor.paginas[pagina_antigua] = {"object": "page", "id": pagina_antigua,
                                         "parent": {"page_id": str(uuid4())}, "properties": {}}
    proveedor.bloques[pagina_antigua] = []
    p.evaluate('''id => {
      state.enfoque.pizarras.push({id:'anterior',nombre:'Pizarra anterior',els:[
        {id:'texto',t:'texto',x:10,y:15,c:1,txt:'Notas anteriores'}
      ],notion:{id}});
      document.querySelector('.tabs .tab[data-view="pizarra"]').click();
    }''', pagina_antigua)
    p.locator("#pz-back").click()
    p.locator('[data-b="anterior"]').click()
    p.locator(".pz-archivo summary").click()
    p.locator("#pz-nt").click()
    esperar(p, lambda: p.evaluate("!!state.enfoque.pizarras.find(b=>b.id==='anterior').notion?.hash"))
    assert not proveedor.bloques[pagina_antigua] and not proveedor.paginas[pagina_antigua]["properties"]
    assert len(proveedor.paginas) == 4
    assert not errores and not proveedor.inesperado, (errores, proveedor.inesperado)
    ctx.close()


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which("chromium") or which("google-chrome"))
        for ancho in [1160, 390]:
            prueba(browser, ancho)
            print(f"Pizarra, imagen y reenvío en Notion comprobados a {ancho}px")
        browser.close()
