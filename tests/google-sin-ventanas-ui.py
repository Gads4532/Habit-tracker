"""Google solo pide permiso después de pulsar su botón de reconexión."""
import json
from pathlib import Path
from shutil import which
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / "index.html").read_bytes()
APP = "https://app.test/"
TASKS = "https://www.googleapis.com/auth/tasks"
CALENDAR = "https://www.googleapis.com/auth/calendar.events"
INICIO = """
// Solo la primera carga emula la migración. Una recarga debe conservar la
// caducidad y los permisos reales del caso, sin volver a crear una sesión.
if (!sessionStorage.getItem('iniciado')) {
  sessionStorage.setItem('iniciado', '1');
  localStorage.setItem('habit-auth', JSON.stringify({
    uid: 'prueba', access_token: 'sesion-app', expires_at: Date.now() + 86400000
  }));
  if (configuracion.token === 'rechazado') configuracion.exp = Date.now() + 3600000;
  if (configuracion.token === 'breve') configuracion.exp = Date.now() + 240000;
  localStorage.setItem('habit-gtasks', JSON.stringify(configuracion));
}
window.permisos = JSON.parse(sessionStorage.getItem('permisos') || '[]');
function registrar(solicitud) {
  permisos.push(solicitud);
  sessionStorage.setItem('permisos', JSON.stringify(permisos));
}
window.open = () => { registrar('window.open'); return null; };
window.google = { accounts: { oauth2: {
  initTokenClient(o) {
    registrar('initTokenClient');
    return { requestAccessToken() {
      registrar('requestAccessToken');
      if (window.cancelar) return o.error_callback({type:'popup_closed'});
      o.callback({access_token: 'nuevo', expires_in: 3600});
    }};
  },
  initCodeClient(o) {
    registrar('initCodeClient');
    return { requestCode() {
      registrar('requestCode');
      if (window.cancelar) return o.error_callback({type:'popup_closed'});
      o.callback({code: 'simulado'});
    }};
  },
  hasGrantedAllScopes: () => configuracion.cal,
}}};
"""


def comprobar(browser, ancho, caso):
    calendario = caso in ("calendar", "revocado", "401-calendar")
    configuracion = {"ok": True, "cal": calendario, "token": "vencido", "exp": 1}
    if caso == "revocado":
        configuracion.update(grant="anterior", grantOwner="prueba")
    elif caso.startswith("401"):
        configuracion.update(token="rechazado")
    elif caso == "vence":
        configuracion.update(token="breve")
    rechazar = False
    version = configuracion.get("grant")
    permisos = TASKS + (" " + CALENDAR if calendario else "")
    acciones, errores, ventanas = [], [], []

    def responder(r):
        nonlocal version
        url = urlsplit(r.request.url)
        if url.hostname == "app.test" and url.path == "/":
            return r.fulfill(body=HTML, content_type="text/html")
        if url.path == "/rest/v1/estados":
            return r.fulfill(json=[])
        if url.path == "/functions/v1/google-tasks":
            datos = r.request.post_data_json
            accion = datos["action"]
            acciones.append(accion)
            if accion == "status":
                return r.fulfill(json={"configured": calendario, "connected": version == "anterior",
                                       "version": version, "scope": permisos})
            if accion == "refresh":
                version = "revocada"
                return r.fulfill(status=409, json={"error": "invalid_grant", "version": version})
            if accion == "connect" and datos.get("code") == "simulado" and datos.get("version") == version:
                version = "renovada"
                return r.fulfill(json={"version": version, "scope": permisos,
                                       "access_token": "nuevo", "expires_in": 3600})
            return r.fulfill(status=409, json={"error": "connection_changed"})
        if (rechazar and r.request.headers.get("authorization") == "Bearer rechazado" and
                (url.hostname == "tasks.googleapis.com" if caso == "401" else url.path.startswith("/calendar/"))):
            acciones.append("401")
            return r.fulfill(status=401, json={})
        if url.hostname == "tasks.googleapis.com" and url.path.endswith("/users/@me/lists"):
            return r.fulfill(json={"items": [{"id": "lista", "title": "Entrada"}]})
        return r.fulfill(json={"items": []})

    ctx = browser.new_context(viewport={"width": ancho, "height": 844}, service_workers="block",
                              timezone_id="America/Caracas")
    ctx.route("**/*", responder)
    p = ctx.new_page()
    ctx.on("page", lambda ventana: ventanas.append(ventana.url))
    p.on("pageerror", lambda e: errores.append(str(e)))
    p.clock.install(time="2026-12-04T15:00:00Z")
    p.add_init_script("const configuracion = " + json.dumps(configuracion) + ";" + INICIO)

    esperadas = []

    def sin_ventanas(paso):
        solicitudes = p.evaluate("permisos")
        assert solicitudes == esperadas and not ventanas and "connect" not in acciones, (caso, paso, solicitudes, ventanas, acciones)
        assert not errores, errores

    def volver():
        p.evaluate("""() => {
          Object.defineProperty(document, 'visibilityState', {value:'hidden', configurable:true});
          document.dispatchEvent(new Event('visibilitychange'));
          delete document.visibilityState;
          document.dispatchEvent(new Event('visibilitychange'));
          dispatchEvent(new Event('focus'));
          dispatchEvent(new Event('online'));
        }""")
        p.clock.fast_forward(22000)

    try:
        p.goto(APP)
        assert p.evaluate("auth?.uid === 'prueba' && gCfg().ok")
        p.clock.fast_forward(3500)
        if caso == "vence":
            assert p.evaluate("gValid() && gCfg().exp - Date.now() < 360000")
        if caso == "revocado":
            p.wait_for_function("gCfg().grantRevision === 'revocada' && !gCfg().grant")
            assert acciones.count("refresh") == 1, acciones
        sin_ventanas("abrir la app")

        # Clics de usuario reales. El fallo original no se reproduce con element.click() desde JS.
        p.locator("[data-tdn=inicio]").click()
        p.locator("#ini-plan > summary").click()
        sin_ventanas("navegar y abrir un panel")
        p.locator("[data-tdn=apartados]").click()
        for vista in ("tareas", "agenda"):
            if (vista, caso) in (("tareas", "401"), ("agenda", "401-calendar")):
                # El 401 llega durante un gesto del usuario, después de una
                # sincronización válida. Calendar guarda en caché cinco minutos.
                if vista == "agenda":
                    p.clock.fast_forward(301000)
                p.wait_for_function("!gSyncing && gValid()")
                rechazar = True
            p.locator(f".ap-t[data-ir={vista}]").click()
            expect(p.locator(f"#view-{vista}")).to_be_visible()
            if rechazar:
                if vista == "agenda" and p.evaluate("!!gValid()"):
                    p.evaluate("cxOpc.agenda()")
                p.wait_for_function("!gCfg().token")
                assert "401" in acciones
                p.clock.fast_forward(400)
                rechazar = False
            if vista == "tareas" and caso == "vence":
                assert p.evaluate("!!gValid()")
                p.clock.fast_forward(241000)
                assert p.evaluate("!gValid() && gCfg().exp < Date.now()")
            if vista == "agenda":
                p.locator("#ag-add").click()
                expect(p.locator("#aa-tipos")).to_have_value("libre")
                p.locator("#aa-tipos").select_option("tarea")
                expect(p.locator("#aa-buscar")).to_be_visible()
                p.locator("#aa-buscar").fill("tarea local")
                p.locator("#aa-close").click()
            sin_ventanas(vista)
            volver()
            sin_ventanas("volver a " + vista)
            p.locator("#ir-inicio").click()

        if caso in ("vence", "401", "401-calendar"):
            p.reload()
            p.clock.fast_forward(5000)
            assert p.evaluate("auth?.uid === 'prueba' && gCfg().ok && !gValid()")
            sin_ventanas("recargar con el permiso vencido o rechazado")

        p.locator("[data-tdn=prioridades]").click()
        p.locator("#pr-cx").click()
        boton = p.locator("#s-gcal" if caso in ("calendar", "401-calendar") else "#s-gt")
        expect(boton).to_be_enabled()
        sin_ventanas("abrir Conexiones")
        intento = ["initCodeClient", "requestCode"] if calendario else ["initTokenClient", "requestAccessToken"]
        if caso in ("vence", "401-calendar"):
            p.evaluate("window.cancelar = true")
            boton.click()
            esperadas += intento
            sin_ventanas("cerrar manualmente la autorización")
            p.locator("#s-cx-cerrar").click()
            for _ in range(2):
                p.clock.fast_forward(610000)
                volver()
                p.locator("[data-tdn=inicio]").click()
                p.locator("[data-tdn=prioridades]").click()
                sin_ventanas("seguir usando la app tras cancelar")
            p.locator("#pr-cx").click()
            expect(boton).to_be_enabled()
            sin_ventanas("volver a Conexiones tras cancelar")
            p.evaluate("window.cancelar = false")
        boton.click()
        p.wait_for_function("gValid() && gCfg().token === 'nuevo'")
        esperadas += intento
        assert p.evaluate("permisos") == esperadas
        assert acciones.count("connect") == int(calendario), acciones
        assert not errores and not ventanas, (errores, ventanas)
        print(ancho, caso, "sin solicitudes hasta pulsar el botón de Google", flush=True)
    finally:
        ctx.close()


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which("chromium"))
        try:
            for ancho, caso in [(390, "tasks"), (1280, "calendar"), (390, "revocado"),
                                (1280, "401"), (390, "vence"), (1280, "401-calendar")]:
                comprobar(browser, ancho, caso)
        finally:
            browser.close()
