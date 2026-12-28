"""Verifica Google Tasks con Chromium y proveedores simulados, sin cuentas reales."""
from pathlib import Path
from shutil import which

from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / "index.html").read_text()
APP = "https://app.test/"
SDK = """() => {
  window.usos = [];
  window.google = { accounts: { oauth2: {
    initTokenClient: opts => ({requestAccessToken() {
      usos.push('normal'); opts.callback({access_token: 'normal', expires_in: 3600});
    }}),
    initCodeClient: opts => ({requestCode() {
      usos.push('duradero'); opts.callback({code: 'prueba'});
    }}),
    hasGrantedAllScopes: () => true
  }}};
  saveAuth({uid: 'u', expires_at: Date.now() + 86400000, access_token: 'app'});
}"""


def verificar(browser, width):
    errores = []
    acciones = []
    estado = {"configured": False, "connected": False, "version": None, "modo": "ok"}
    scope = "https://www.googleapis.com/auth/tasks"

    def responder(route):
        if route.request.url == APP:
            return route.fulfill(body=HTML, content_type="text/html")
        if "/functions/v1/google-tasks" not in route.request.url:
            return route.fulfill(json={})
        req = route.request.post_data_json
        accion = req["action"]
        acciones.append(accion)
        if accion == "status":
            if estado["modo"] == "sin servicio":
                return route.abort()
            return route.fulfill(json={**estado, "scope": scope})
        if estado["modo"] == "fallo":
            return route.fulfill(status=503, json={"error": "retry"})
        if req.get("version") != estado["version"]:
            return route.fulfill(status=409, json={"error": "connection_changed"})
        if estado["modo"] == "revocado":
            estado.update(version="revocada", connected=False)
            return route.fulfill(status=409, json={"error": "invalid_grant", "version": estado["version"]})
        if accion == "disconnect":
            estado.update(version="desconectada", connected=False)
            return route.fulfill(json={"ok": True})
        if accion == "connect":
            estado.update(version="guardada", connected=True)
        return route.fulfill(json={
            "access_token": "nuevo", "expires_in": 3600, "version": estado["version"], "scope": scope,
        })

    def dispositivo(android=False):
        opciones = {"user_agent": "Mozilla/5.0 (Android) OrgPersonalAndroid/1.0"} if android else {}
        context = browser.new_context(viewport={"width": width, "height": 844}, service_workers="block", **opciones)
        context.route("**/*", responder)
        page = context.new_page()
        page.on("pageerror", lambda error: errores.append(str(error)))
        page.goto(APP)
        page.evaluate(SDK)
        return context, page

    context, page = dispositivo()
    boton = page.locator("#s-g-duradero")
    for modo in ("ok", "sin servicio"):
        estado["modo"] = modo
        acciones.clear()
        with page.expect_event("requestfinished" if modo == "ok" else "requestfailed",
                               predicate=lambda req: "/functions/v1/google-tasks" in req.url):
            page.evaluate("gSetCfg({}); cxAjustes('google')")
        expect(boton).to_be_hidden()
        page.locator("#s-gt").click()
        page.wait_for_function("gCfg().token === 'normal'")
        assert "connect" not in acciones

    estado.update(configured=True, modo="fallo")
    page.evaluate("cxAjustes('google')")
    boton.click()
    expect(boton).to_be_enabled()
    assert page.evaluate("gCfg().token") == "normal"

    estado["modo"] = "ok"
    boton.click()
    page.wait_for_function("gCfg().grant === 'guardada'")
    assert page.evaluate("usos") == ["normal", "normal", "duradero", "duradero"]
    acciones.clear()
    # Simulate a token expiring while the app was closed. Mutating it on the live page
    # would let its pending sync start a renewal and then cancel the response on unload.
    page.add_init_script('{ const c = JSON.parse(localStorage.getItem("habit-gtasks:u")); '
                         'if (c) localStorage.setItem("habit-gtasks:u", JSON.stringify({...c, exp: 1, token: ""})); }')
    page.reload()
    page.wait_for_function("gCfg().token === 'nuevo'", timeout=15000)
    assert acciones.count("refresh") == 1 and "connect" not in acciones, acciones

    # Both tabs reach renewal before Google answers. The second tab reuses the result.
    hermana = context.new_page()
    hermana.goto(APP)
    pendientes = []
    def retener(route):
        if route.request.post_data_json["action"] == "refresh" and not pendientes:
            pendientes.append(route)
        else:
            route.fallback()
    context.route("**/functions/v1/google-tasks", retener)
    acciones.clear()
    with page.expect_request(lambda r: "/functions/v1/google-tasks" in r.url and r.post_data_json["action"] == "refresh"):
        page.evaluate("gSetCfg({...gCfg(), exp: 1, token: ''}); window.renovando = ntaOpc.gSilencio(); true")
    hermana.evaluate("window.renovando = ntaOpc.gSilencio(); true")
    hermana.wait_for_function("async () => (await navigator.locks.query()).pending.some(l => l.name === 'habit-google-refresh-u')")
    assert len(pendientes) == 1
    responder(pendientes[0])
    page.wait_for_function("gCfg().token === 'nuevo'")
    for pestaña in (page, hermana):
        pestaña.evaluate("renovando.then(ok => { window.renovada = ok; }); true")
        pestaña.wait_for_function("window.renovada === true", timeout=10000)
    assert acciones == ["refresh"], acciones
    context.unroute("**/functions/v1/google-tasks", retener)
    hermana.close()

    # A new device with only the Habit Tracker session restores the account link.
    acciones.clear()
    otro_contexto, otra = dispositivo()
    otra.wait_for_function("gCfg().token === 'nuevo'")
    assert otra.evaluate("usos") == []
    assert acciones.count("refresh") == 1 and "connect" not in acciones, acciones
    otra.evaluate("cxAjustes('google')")
    expect(otra.get_by_text("Renovación automática activa", exact=True)).to_be_visible()
    otra.evaluate("saveAuth(null)")
    assert not otra.evaluate("Boolean(gCfg().token)")
    otro_contexto.close()

    # La misma cuenta llega al teléfono después de que este ya consultó y no encontró el vínculo.
    estado.update(connected=False, version=None)
    nativo, app = dispositivo(android=True)
    app.evaluate("cxAjustes('google')")
    expect(app.get_by_text("Sin conexión guardada en la cuenta").first).to_be_visible()
    app.locator("#s-cx-cerrar").click()
    estado.update(connected=True, version="guardada")
    acciones.clear()
    def tareas_android(r):
        ruta = r.request.url
        if "/users/@me/lists?" in ruta:
            return r.fulfill(json={"items":[{"id":"lista","title":"Del navegador"}]})
        return r.fulfill(json={"items":[{"id":"clase","title":"Preparar mi clase"}]})
    nativo.route("https://tasks.googleapis.com/**", tareas_android)
    app.evaluate("document.querySelector('.tabs .tab[data-view=agenda]').click()")
    app.locator("#ag-add").click()
    expect(app.locator("#aa-tipos")).to_have_value("libre")
    app.locator("#aa-tipos").select_option("tarea")
    expect(app.locator("#aa-tareas").get_by_text("Preparar mi clase",exact=True)).to_be_visible(timeout=12000)
    assert app.evaluate("OP_ANDROID && gCfg().grantOwner === 'u' && !gCfg().nativo && usos.length === 0")
    assert "refresh" in acciones and "connect" not in acciones
    app.locator("#aa-close").click()
    # Una caché antigua marcada como desconectada también se recupera, aunque tenga la misma revisión.
    app.evaluate("gSetCfg({...gCfg(),ok:false,token:'',exp:0}); cxAjustes('google')")
    app.wait_for_function("gCfg().ok && gCfg().token === 'nuevo'")
    assert app.evaluate("usos") == []
    expect(app.locator("#s-gt")).to_have_text("Ver tareas")
    nativo.close()

    estado["modo"] = "revocado"
    page.evaluate("gSetCfg({...gCfg(), exp: 1, token: ''}); dispatchEvent(new Event('focus'))")
    page.wait_for_function("gCfg().tocar && !gCfg().grant")
    assert page.evaluate("gCfg().grantRevision") == "revocada"

    # Connect from the primary control with server support and no previous local link.
    estado["modo"] = "ok"
    context.close()
    context, page = dispositivo()
    page.evaluate("cxAjustes('google')")
    expect(page.locator("#s-gt")).to_have_attribute("data-duradero", "1")
    page.locator("#s-gt").click()
    page.wait_for_function("gCfg().grant === 'guardada'")
    assert page.evaluate("usos") == ["duradero"]
    page.locator("#cx-g summary").click()
    page.on("dialog", lambda dialog: dialog.accept())
    estado["modo"] = "fallo"
    page.locator("#s-g-off").click()
    expect(page.locator("#s-g-off")).to_be_enabled()
    assert page.evaluate("gCfg().grant") == "guardada"
    estado["modo"] = "ok"
    page.locator("#s-g-off").click()
    page.wait_for_function("!gCfg().ok")
    assert not estado["connected"]
    assert not errores, errores
    context.close()


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which("chromium"))
        try:
            for width in (390, 1280):
                verificar(browser, width)
                print(f"{width} px: conexión, segundo dispositivo, renovación y desconexión verificadas")
        finally:
            browser.close()
