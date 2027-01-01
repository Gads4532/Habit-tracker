"""Verifica el cartel común al navegar, guardar, recargar y cambiar de fecha."""
from pathlib import Path
from shutil import which
from playwright.sync_api import expect, sync_playwright

HTML = (Path(__file__).resolve().parents[1] / "index.html").read_bytes()
APP = "https://app.test/?v=prioridades"


def comprobar(browser, ancho):
    movil = ancho < 600
    p = browser.new_page(viewport={"width": ancho, "height": 844}, timezone_id="America/Caracas",
                         is_mobile=movil, has_touch=movil, color_scheme="dark", service_workers="block")
    errores = []
    p.on("pageerror", lambda e: errores.append(str(e)))
    p.route("**/*", lambda r: r.fulfill(body=HTML, content_type="text/html")
            if r.request.url == APP else r.fulfill(json={}))
    p.route("https://app.test/libro.mjs", lambda r: r.fulfill(
        path=Path(__file__).resolve().parents[1] / "libro.mjs", content_type="text/javascript"))
    # La vista completa conserva el cartel en los apartados secundarios.
    p.add_init_script("localStorage.setItem('op-vista','completa');if(!localStorage.getItem('ag-detalles-hoy'))localStorage.setItem('ag-detalles-hoy','0')")
    p.clock.set_fixed_time("2026-12-12T14:00:00Z")
    p.goto(APP)
    cartel = p.locator("#ag-cartel-dia")
    titulo = cartel.get_by_role("status")
    boton = cartel.get_by_role("button", name="Agendar mi día · 2 min")
    abrir = cartel.get_by_role("button", name="Día agendado. Abrir la agenda de hoy", exact=True)
    prioridades = p.locator('nav.tabs [data-view="prioridades"]')
    agenda = p.locator("#view-agenda")
    actividades = agenda.get_by_role("region", name="Actividades de hoy")
    vistas = p.locator("nav.tabs [data-view]").evaluate_all("bs => bs.map(b => b.dataset.view)")

    def recorrer(mensaje, abrir_detalles=False):
        for vista in vistas:
            if vista == "finanzas":  # Abre otra aplicación en un diálogo.
                continue
            p.locator(f'nav.tabs [data-view="{vista}"]').evaluate("b => b.click()")
            if vista in ("agenda", "libro", "emociones", "caldia", "quehacer", "proposito", "aprendizaje", "patrones"):
                expect(cartel).to_be_hidden()
                if vista == "agenda":
                    if abrir_detalles:
                        p.locator("#ag-detalles").click()
                    expect(agenda.locator("[data-ag-hoy]")).to_be_visible()
                continue
            expect(p.locator(".ag-alerta:visible")).to_have_count(1)
            expect(titulo).to_have_text(mensaje)
            assert cartel.bounding_box()["width"] <= ancho

    recorrer("Tu día no está agendado", abrir_detalles=True)
    prioridades.evaluate("b => b.click()")
    expect(abrir).to_be_hidden()
    boton.click()
    expect(p.locator("#op-ok")).to_be_visible()
    p.locator("#op-ok").click()
    expect(actividades).to_be_visible()
    expect(cartel).to_be_hidden()
    prioridades.evaluate("b => b.click()")
    expect(titulo).to_have_text("Día agendado")
    expect(boton).to_be_hidden()
    p.reload()
    recorrer("Día agendado")

    # La zona libre entre el texto y la flecha también abre el día.
    prioridades.evaluate("b => b.click()")
    expect(abrir).to_be_visible()
    caja = cartel.bounding_box()
    punto = {"x": caja["width"] - 60, "y": caja["height"] / 2}
    if movil:
        cartel.tap(position=punto)
    else:
        cartel.click(position=punto)
    expect(actividades).to_be_in_viewport()
    expect(p.locator("#op-ok")).to_be_hidden()

    # Tras visitar ayer, el atajo de teclado debe volver a las actividades de hoy.
    agenda.get_by_role("button", name="Día anterior: ayer", exact=True).click()
    expect(agenda.locator(".agd-dia")).to_contain_text("Ayer")
    prioridades.evaluate("b => b.click()")
    abrir.press("Enter")
    expect(actividades).to_be_focused()
    expect(actividades).to_be_in_viewport()
    expect(p.locator("#op-ok")).to_be_hidden()
    # En la propia agenda también se puede saltar directamente a la lista.
    expect(cartel).to_be_hidden()
    agenda.locator("[data-ag-hoy]").press("Space")
    expect(actividades).to_be_in_viewport()
    expect(p.locator("#op-ok")).to_be_hidden()
    prioridades.evaluate("b => b.click()")

    # Un plan móvil de mañana puede contener una actividad sin haberse confirmado.
    p.clock.set_fixed_time("2026-12-13T14:00:00Z")
    p.evaluate("""() => {
      state.enfoque.agendaPlan = {fecha:today(), items:[], movidos:1, organizado:0};
      renderTitle();
    }""")
    expect(titulo).to_have_text("Tu día no está agendado")
    expect(abrir).to_be_hidden()
    # Al cambiar de fecha otro proceso puede haber trasladado la propuesta a hoy.
    # Simula la recepción de un plan ya confirmado, sin mutar el objeto anterior.
    p.evaluate("""() => {
      state.enfoque.agendaPlan = {fecha:today(), items:[], organizado:Date.now()};
      renderTitle();
    }""")
    expect(titulo).to_have_text("Día agendado")
    expect(abrir).to_be_visible()
    assert not errores, errores
    print(ancho, len(set(vistas) - {"finanzas"}), "apartados, ambos estados y acceso directo a hoy", flush=True)
    p.close()


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which("chromium"))
        try:
            for ancho in [320, 390, 1280]:
                comprobar(browser, ancho)
        finally:
            browser.close()
