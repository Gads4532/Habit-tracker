"""Prueba la hoja real de agenda contra cambios paginados de Google Tasks."""
from pathlib import Path
from shutil import which
from urllib.parse import urlsplit, parse_qs

from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / "index.html").read_bytes()
APP = "https://app.test/?v=agenda"


def probar(browser, ancho):
    ctx = browser.new_context(viewport={"width":ancho, "height":844}, service_workers="block")
    p = ctx.new_page()
    errores, escrituras = [], []
    p.on("pageerror", lambda e: errores.append(str(e)))
    modo = "inicial"
    def api(r):
        ruta = urlsplit(r.request.url)
        if r.request.url == APP:
            return r.fulfill(body=HTML, content_type="text/html")
        if ruta.hostname != "tasks.googleapis.com":
            return r.fulfill(json={})
        if modo == "fallo":
            return r.fulfill(status=503, json={"error":"no disponible"})
        pagina = parse_qs(ruta.query).get("pageToken", [""])[0]
        if r.request.method != "GET":
            escrituras.append((ruta.path,r.request.post_data_json))
            return r.fulfill(json={})
        if ruta.path.endswith("/@me/lists"):
            if pagina == "otra/lista+":
                return r.fulfill(json={"items":[{"id":"dos","title":"Universidad"},{"id":"tres","title":"Personal"}]})
            return r.fulfill(json={"items":[{"id":"uno","title":"Journaling"}],"nextPageToken":"otra/lista+"})
        if ruta.path.endswith("/tres/tasks"):
            return r.fulfill(json={"items":[]})
        if ruta.path.endswith("/dos/tasks"):
            return r.fulfill(json={"items":[{"id":"movida","title":"Mover entre listas"}]})
        assert ruta.path.endswith("/uno/tasks")
        if pagina == "otra/tarea+":
            return r.fulfill(json={"items":[{"id":"ultima","title":"Tarea de la segunda página","due":"2031-12-30T00:00:00Z"}]})
        items = [{"id":"t"+str(i),"title":"Pendiente "+str(i)} for i in range(25)]
        items.extend([{"id":"cambia","title":"Nombre de Google" if modo=="inicial" else "Nombre más reciente"},
                      {"id":"hecha","title":"Ya completada","status":"completed"}])
        if modo == "inicial":
            items.append({"id":"borrable","title":"Por eliminar"})
        return r.fulfill(json={"items":items, "nextPageToken":"otra/tarea+"})

    ctx.route("**/*",api)
    p.goto(APP)
    p.evaluate("""() => {
      const T = state.tareas;
      T.listas = [{id:'inbox',gid:'uno',nombre:'Journaling',gsnap:'Journaling'}];
      T.items = ['cambia','hecha','borrada','movida'].map(gid => {
        const x={gid,id:'local-'+gid,lista:'inbox',titulo:'Título guardado '+gid,hecha:false,detalle:'',fecha:''};
        x.gsnap=gSnap(x); return x;
      });
      T.items[1].detalle='Nota editada aquí';
      gSetCfg({clientId:G_CLIENT,ok:true,token:'prueba',exp:Date.now()+3600000});
    }""")
    p.locator("#ag-add").click()
    expect(p.locator("#aa-tipos")).to_have_value("libre")
    p.locator("#aa-tipos").select_option("tarea")
    filas = p.locator("#aa-tareas")
    expect(p.locator("#aa-tareas-sync")).to_contain_text("Última actualización")
    # Las listas se ven de entrada, incluso las vacías. La paginación es de Google.
    listas = filas.locator("details.aa-lista[data-lista]")
    diario = listas.filter(has=p.locator("summary",has_text="Journaling"))
    uni = listas.filter(has=p.locator("summary",has_text="Universidad"))
    personal = listas.filter(has=p.locator("summary",has_text="Personal"))
    expect(listas).to_have_count(3)
    for lista, cantidad in [(diario,28), (uni,1), (personal,0)]:
        expect(lista.locator(":scope > summary")).to_be_visible()
        expect(lista.locator(":scope > summary small")).to_have_text(str(cantidad))
        expect(lista.locator(".row[data-x]")).to_have_count(cantidad)
        expect(lista).to_have_js_property("open",True)
    # Columnas simultáneas, incluso en móvil. Dentro de cada una las tareas
    # siguen apiladas debajo de su encabezado, sin invadir la siguiente lista.
    assert listas.evaluate_all("""listas => {
      const cajas = listas.map(l=>l.getBoundingClientRect());
      return listas.every((l,i) => {
        const c = cajas[i], cab = l.querySelector('summary').getBoundingClientRect();
        const filas = [...l.querySelectorAll('.row[data-x]')].map(e=>e.getBoundingClientRect());
        return c.width>0 && Math.abs(c.top-cajas[0].top)<1 && (!i || c.left>=cajas[i-1].right-1) &&
          filas.every((r,j)=>r.height>0 && r.left>=c.left-1 && r.right<=c.right+1 &&
            r.top>=(j ? filas[j-1].bottom : cab.bottom)-1);
      });
    }""")
    expect(p.locator("#aa-mas")).to_have_count(0)
    movida = uni.locator('[data-x="local-movida"]')
    expect(movida).to_be_visible()
    nombre = diario.get_by_text("Nombre de Google",exact=True)
    expect(nombre).to_be_visible()
    completadas = diario.locator(".aa-completadas")
    hecha = diario.locator(".aa-hecha")
    expect(completadas).to_have_attribute("aria-expanded","false")
    completadas.click()
    expect(completadas).to_have_attribute("aria-expanded","true")
    expect(hecha).to_contain_text("Ya completada")
    expect(hecha.locator("[data-x]")).to_have_count(0)
    expect(diario.locator(".row[data-x]")).to_have_count(28)
    completadas.click()
    expect(hecha).to_be_hidden()
    diario.locator(":scope > summary").click()
    expect(nombre).to_be_hidden()
    expect(movida).to_be_visible()
    diario.locator(":scope > summary").click()
    expect(nombre).to_be_visible()
    uni.locator(":scope > summary").click()
    expect(movida).to_be_hidden()
    expect(nombre).to_be_visible()
    expect(personal).to_have_js_property("open",True)
    buscar = p.locator("#aa-buscar")
    buscar.fill("segunda pagina")
    expect(diario.get_by_text("Tarea de la segunda página",exact=True)).to_be_visible()
    buscar.fill("Universidad")
    expect(buscar).to_be_focused()
    expect(uni).to_have_js_property("open",True)
    expect(filas.locator("[data-x]")).to_have_count(1)
    expect(movida).to_be_visible()
    expect(movida).not_to_contain_text("Universidad")
    buscar.fill("")
    expect(diario).to_have_js_property("open",True)
    expect(uni).to_have_js_property("open",False)
    expect(filas.locator("[data-x]")).to_have_count(29)
    expect(diario.get_by_text("Tarea de la segunda página",exact=True)).to_be_visible()
    assert escrituras == [("/tasks/v1/lists/uno/tasks/hecha",{"notes":"Nota editada aquí"})], escrituras
    assert p.evaluate("state.tareas.items.find(x=>x.gid==='hecha').hecha")
    expect(filas.locator('[data-x="local-hecha"],[data-x="local-borrada"]')).to_have_count(0)
    p.get_by_text("+ Crear una tarea",exact=True).click()
    borrador = p.locator("#at-n")
    borrador.fill("Conservar este borrador")
    modo = "cambio"
    # Entra por el mismo ciclo periódico mientras la persona escribe en la hoja.
    p.evaluate("gVivoUlt=0")
    expect(filas.get_by_text("Nombre más reciente",exact=True)).to_be_visible(timeout=12000)
    expect(filas.get_by_text("Por eliminar",exact=True)).to_have_count(0)
    expect(diario.locator("summary")).to_contain_text("27")
    expect(diario).to_have_js_property("open",True)
    expect(uni).to_have_js_property("open",False)
    expect(personal.locator("summary")).to_be_visible()
    expect(personal).to_have_js_property("open",True)
    expect(borrador).to_have_value("Conservar este borrador")
    expect(borrador).to_be_focused()
    modo = "fallo"
    p.locator("#aa-actualizar").click()
    expect(p.locator("#aa-tareas-sync")).to_contain_text("copia guardada")
    expect(filas.get_by_text("Nombre más reciente",exact=True)).to_be_visible(timeout=12000)
    modo = "cambio"
    p.locator("#aa-actualizar").click()
    expect(p.locator("#aa-tareas-sync")).to_contain_text("Última actualización")
    filas.get_by_text("Nombre más reciente",exact=True).click()
    hora = p.locator("#ag-hora-elegida")
    expect(hora).to_be_visible()
    guardar_hora = p.locator("#ag-confirmar-hora [type=submit]")
    guardar_hora.click()
    assert hora.evaluate("e=>e.validity.valueMissing")
    hora.fill("09:20")
    guardar_hora.click()
    p.wait_for_function("state.enfoque.agendaHoy.items.some(x=>x.ref==='local-cambia' && x.t==='Nombre más reciente')")
    p.reload()
    assert p.evaluate("state.enfoque.agendaHoy.items.some(x=>x.ref==='local-cambia' && x.h==='09:20') && !state.tareas.items.some(x=>x.gid==='borrada')")
    assert not errores, errores
    print(ancho, "columnas, plegado, búsqueda, sincronización, borrador, error/reintento y recarga",flush=True)
    ctx.close()


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which("chromium"))
        for ancho in [390,1280]:
            probar(browser, ancho)
        browser.close()
