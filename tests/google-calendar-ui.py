"""Conexión de Calendar desde su botón, renovación y restauración en otro dispositivo."""
from pathlib import Path
from shutil import which
from playwright.sync_api import expect, sync_playwright

HTML = (Path(__file__).resolve().parents[1] / "index.html").read_text()
URL = "https://app.test/?v=google-calendar"
TASKS = "https://www.googleapis.com/auth/tasks"
CAL = "https://www.googleapis.com/auth/calendar.events"


def probar(browser, ancho, anterior):
    servidor = {"version": "tasks" if anterior == "tasks" else None, "scope": TASKS}
    peticiones = []
    errores = []

    def responder(r):
        if r.request.url == URL:
            return r.fulfill(body=HTML, content_type="text/html")
        if "/functions/v1/google-tasks" in r.request.url:
            req = r.request.post_data_json
            op = req["action"]
            peticiones.append(op)
            if op == "status":
                return r.fulfill(json={**servidor, "connected": bool(servidor["version"]), "configured": True})
            if req["version"] != servidor["version"]:
                return r.fulfill(status=409,json={"error":"connection_changed"})
            if op == "connect":
                servidor.update(version="calendar", scope=TASKS+" "+CAL)
            return r.fulfill(json={**servidor, "access_token":"prueba", "expires_in":3600})
        if "/calendar/v3/calendars/primary/events" in r.request.url:
            assert r.request.headers["authorization"] == "Bearer prueba"
            return r.fulfill(json={"items":[{"id":"clase", "summary":"Clase de muestra",
                "start":{"dateTime":"2026-12-04T15:00:00-04:00"}, "end":{"dateTime":"2026-12-04T16:00:00-04:00"}}]})
        return r.fulfill(json={})

    def abrir():
        ctx = browser.new_context(viewport={"width":ancho,"height":844}, timezone_id="America/Caracas",
                                  service_workers="block")
        ctx.route("**/*",responder)
        p = ctx.new_page()
        p.on("pageerror",lambda e: errores.append(str(e)))
        p.clock.set_fixed_time("2026-12-04T14:00:00Z")
        p.add_init_script("""localStorage.setItem('habit-auth', JSON.stringify({uid:'u',expires_at:Date.now()+86400000,access_token:'app'}));
          window.permisos=[];window.google={accounts:{oauth2:{
          initCodeClient:o=>({requestCode(){permisos.push(o.scope);o.callback({code:'prueba'});}}),
          initTokenClient(){throw Error('Permiso temporal inesperado');}
            }}};""")
        p.goto(URL)
        return ctx,p

    ctx,p = abrir()
    if anterior == "tasks":
        p.wait_for_function("gCfg().grant === 'tasks' && gValid()")
    elif anterior == "local":
        p.evaluate("gSetCfg({clientId:G_CLIENT,cal:true,ok:true,token:'prueba',exp:Date.now()+3600000})")
        p.evaluate("cxAjustes('google')")
    btn = p.locator("#s-cal-duradero" if anterior=="local" else "#s-gcal")
    expect(btn).to_be_visible()
    btn.click()
    p.wait_for_function("gCfg().grant === 'calendar' && gCfg().cal")
    assert p.evaluate("permisos") == [TASKS+" "+CAL]
    assert peticiones.count("connect")==1
    ctx.close()
    ctx,p = abrir()
    p.wait_for_function("gCfg().grant === 'calendar' && gCfg().cal && gValid()")
    expect(p.locator("#s-gcal")).to_have_text("Traer eventos")
    p.locator("#s-gcal").click()
    muestra = p.get_by_role("checkbox",name="Clase de muestra",exact=False)
    expect(muestra).to_be_visible()
    p.get_by_role("radio",name="Agenda",exact=True).click()
    muestra.click()
    p.get_by_role("button",name="Traer 1",exact=True).click()
    p.wait_for_function("JSON.stringify(state.enfoque.agendaHoy || {}).includes('Clase de muestra')")
    assert p.evaluate("permisos") == [] and peticiones.count("connect") == 1
    p.route("**/calendar/v3/calendars/primary/events?limite=1",lambda r: r.fulfill(
        status=403, json={"error":{"errors":[{"reason":"userRateLimitExceeded"}]}}))
    motivo = p.evaluate("gCalFetch(CAL_API+'?limite=1').catch(e=>e.message)")
    assert "sigue guardada" in motivo and p.evaluate("gCfg().cal && gCfg().grant === 'calendar'")
    assert not errores, errores
    print(ancho, anterior, "permiso de cuenta, segundo dispositivo e importación",flush=True)
    ctx.close()


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which("chromium"))
        for ancho, anterior in [(320,"local"),(390,"tasks"),(1280,"nueva")]:
            probar(browser, ancho, anterior)
        browser.close()
