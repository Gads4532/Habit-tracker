"""Cambios de Google Tasks en la lista visible de una laptop, sin cuentas reales."""
from pathlib import Path
from shutil import which
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / "index.html").read_bytes()
APP = "https://app.test/?v=tareas"


def probar(browser):
    ctx = browser.new_context(viewport={"width": 1366, "height": 768},
                              timezone_id="America/Caracas", service_workers="block")
    p = ctx.new_page()
    errores = []
    p.on("pageerror", lambda e: errores.append(str(e)))
    p.on("popup", lambda _: errores.append("Se abrió una ventana de Google"))
    listas = [{"id": "uno", "title": "Personal"}, {"id": "dos", "title": "Universidad"}]
    tareas = {
        "uno": [{"id": "cambio", "title": "Leer un texto"},
                {"id": "borrado", "title": "Revisar el correo"}],
        "dos": [{"id": "curso", "title": "Preparar la clase"}],
    }
    fallo = False

    def api(route):
        req = route.request
        url = urlsplit(req.url)
        if req.url == APP:
            return route.fulfill(body=HTML, content_type="text/html")
        if url.hostname != "tasks.googleapis.com":
            return route.fulfill(json={})
        if req.method != "GET":
            errores.append((req.method, url.path))
            return route.fulfill(status=400, json={})
        if fallo:
            return route.fulfill(status=503, json={"error": "Intenta de nuevo"})
        if url.path.endswith("/@me/lists"):
            return route.fulfill(json={"items": listas})
        return route.fulfill(json={"items": tareas[url.path.split("/")[-2]]})

    ctx.route("**/*", api)
    p.clock.install(time="2026-12-15T15:00:00Z")
    p.clock.pause_at("2026-12-15T15:00:01Z")
    p.add_init_script("""localStorage.setItem('habit-gtasks', JSON.stringify({
        ok:true, token:'simulado', exp:Date.now()+3600000
    }))""")
    p.goto(APP)
    p.clock.run_for(3000)
    panel = p.locator("#view-tareas")
    personal = panel.locator("#t-lista-activa option").filter(has_text="Personal")
    universidad = panel.locator("#t-lista-activa option").filter(has_text="Universidad")
    todas = panel.locator("[data-tvista=todas]")
    filas = panel.locator("[data-task]")
    expect(personal).to_have_text("Personal (2)")
    expect(universidad).to_have_text("Universidad (1)")
    expect(todas).to_have_text("Todas (3)")
    anterior = filas.filter(has_text="Leer un texto").get_attribute("data-task")
    todas.click()
    grupos = panel.locator(".t-lista-grupo")
    expect(grupos.locator("h3")).to_have_text(["Personal 2", "Universidad 1"])
    expect(grupos.first.locator("[data-task]")).to_have_count(2)
    expect(grupos.last.locator("[data-task]")).to_have_count(1)
    expect(grupos.last).to_contain_text("Preparar la clase")
    expect(grupos.locator("[data-task] .tp-lista")).to_have_count(0)
    assert grupos.last.bounding_box()["y"] > grupos.first.bounding_box()["y"]
    panel.locator("[data-tvista=lista]").click()

    # Mantener el foco, el texto y la selección mientras entran cambios de otra pantalla.
    campo = panel.locator("#tadd-input")
    borrador = "Ordenar mis apuntes de hoy"
    campo.fill(borrador)
    campo.evaluate("e => e.setSelectionRange(8, 11)")
    tareas["uno"] = [{"id": "cambio", "title": "Leer el capítulo dos"}]
    p.clock.run_for(12000)
    expect(panel.locator(f'[data-task="{anterior}"]')).to_contain_text("Leer el capítulo dos")
    expect(filas).to_have_count(1)
    expect(personal).to_have_text("Personal (1)")
    expect(todas).to_have_text("Todas (2)")
    expect(campo).to_be_focused()
    expect(campo).to_have_value(borrador)
    assert campo.evaluate("e => [e.selectionStart, e.selectionEnd]") == [8, 11]

    tareas["dos"].append({"id": "informe", "title": "Preparar el informe"})
    panel.locator("#t-lista-activa").select_option(label="Universidad (1)")
    p.clock.run_for(12000)
    expect(universidad).to_have_text("Universidad (2)")
    expect(todas).to_have_text("Todas (3)")
    expect(filas).to_have_count(2)
    informe = filas.filter(has_text="Preparar el informe").get_attribute("data-task")
    actualizar = panel.locator("#t-google-refresh")
    estado = panel.locator("#t-google-head")
    expect(actualizar).to_be_in_viewport()

    # Volver a la ventana consulta la lista sin esperar al próximo ciclo del reloj.
    p.clock.run_for(1250)
    expect(actualizar).to_be_enabled()
    tareas["dos"][1]["title"] = "Completar el informe"
    p.evaluate("window.dispatchEvent(new Event('focus'))")
    expect(panel.locator(f'[data-task="{informe}"]')).to_contain_text("Completar el informe")

    # Durante un error transitorio, se conservan las tareas y se puede reintentar.
    fallo = True
    with p.expect_response(lambda r: r.status == 503):
        actualizar.click()
    expect(estado).to_contain_text("copia guardada")
    expect(actualizar).to_be_enabled()
    expect(filas).to_have_count(2)
    expect(universidad).to_have_text("Universidad (2)")
    fallo = False
    tareas["dos"] = [{"id": "informe", "title": "Enviar el informe"}]
    actualizar.click()
    expect(estado).to_contain_text("Actualizado")
    expect(panel.locator(f'[data-task="{informe}"]')).to_contain_text("Enviar el informe")
    expect(filas).to_have_count(1)
    expect(universidad).to_have_text("Universidad (1)")
    expect(todas).to_have_text("Todas (2)")
    # Una tarea trasladada conserva el vínculo. Una edición local sin subir
    # no se pierde si otra persona borra la copia de Google entretanto.
    tareas["dos"].append(tareas["uno"].pop())
    actualizar.click()
    expect(personal).to_have_text("Personal (0)")
    expect(universidad).to_have_text("Universidad (2)")
    expect(panel.locator(f'[data-task="{anterior}"]')).to_contain_text("Leer el capítulo dos")
    p.evaluate("""id => {
        state.tareas.items.find(x => x.id === id).titulo = 'Editada sin conexión';
        save();
    }""", informe)
    tareas["dos"].pop(0)
    actualizar.click()
    expect(panel.locator(f'[data-task="{informe}"]')).to_contain_text("Editada sin conexión")
    assert p.evaluate("id => !state.tareas.items.find(x => x.id === id).gid", informe)
    expect(todas).to_have_text("Todas (2)")
    assert not errores, errores
    ctx.close()
    print("Cambios en vivo, borrados, contadores, borrador, selección y reintento verificados", flush=True)


if __name__ == "__main__":
    with sync_playwright() as pw:
        with pw.chromium.launch(executable_path=which("chromium")) as browser:
            probar(browser)
