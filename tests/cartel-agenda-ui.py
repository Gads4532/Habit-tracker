"""Verifica el cartel común al navegar, guardar, recargar y cambiar de fecha."""
from pathlib import Path
from shutil import which
from playwright.sync_api import expect, sync_playwright

HTML = (Path(__file__).resolve().parents[1] / "index.html").read_bytes()
APP = "https://app.test/?v=prioridades"


def comprobar(browser, ancho):
    p = browser.new_page(viewport={"width": ancho, "height": 844}, timezone_id="America/Caracas",
                         color_scheme="dark", service_workers="block")
    errores = []
    p.on("pageerror", lambda e: errores.append(str(e)))
    p.route("**/*", lambda r: r.fulfill(body=HTML, content_type="text/html")
            if r.request.url == APP else r.fulfill(json={}))
    p.clock.set_fixed_time("2026-12-12T14:00:00Z")
    p.goto(APP)
    cartel = p.locator("#ag-cartel-dia")
    titulo = cartel.get_by_role("status")
    boton = cartel.get_by_role("button", name="Agendar mi día · 2 min")
    vistas = p.locator("nav.tabs [data-view]").evaluate_all("bs => bs.map(b => b.dataset.view)")

    def recorrer(mensaje):
        for vista in vistas:
            p.locator(f'nav.tabs [data-view="{vista}"]').evaluate("b => b.click()")
            expect(p.locator(".ag-alerta:visible")).to_have_count(1)
            expect(titulo).to_have_text(mensaje)
            assert cartel.bounding_box()["width"] <= ancho

    recorrer("Tu día no está agendado")
    p.locator('nav.tabs [data-view="prioridades"]').evaluate("b => b.click()")
    boton.click()
    expect(p.locator("#op-ok")).to_be_visible()
    p.locator("#op-ok").click()
    expect(titulo).to_have_text("Día agendado")
    expect(boton).to_be_hidden()
    p.reload()
    recorrer("Día agendado")

    # Un plan móvil de mañana puede contener una actividad sin haberse confirmado.
    p.clock.set_fixed_time("2026-12-13T14:00:00Z")
    p.evaluate("""() => {
      state.enfoque.agendaPlan = {fecha:today(), items:[], movidos:1, organizado:0};
      renderTitle();
    }""")
    expect(titulo).to_have_text("Tu día no está agendado")
    # Al cambiar de fecha otro proceso puede haber trasladado la propuesta a hoy.
    # Simula la recepción de un plan ya confirmado, sin mutar el objeto anterior.
    p.evaluate("""() => {
      state.enfoque.agendaPlan = {fecha:today(), items:[], organizado:Date.now()};
      renderTitle();
    }""")
    expect(titulo).to_have_text("Día agendado")
    assert not errores, errores
    print(ancho, len(vistas), "apartados y ambos estados", flush=True)
    p.close()


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which("chromium"))
        try:
            for ancho in [320, 390, 1280]:
                comprobar(browser, ancho)
        finally:
            browser.close()
