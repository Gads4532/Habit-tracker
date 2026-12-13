"""Acciones directas de Rápido y búsqueda de secciones, acciones y hábitos."""
from pathlib import Path
from shutil import which

from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / "index.html").read_bytes()
APP = "https://app.test/?v=rapido"


def comprobar(browser, ancho):
    p = browser.new_page(viewport={"width": ancho, "height": 844},
                         timezone_id="America/Caracas", service_workers="block")
    errores = []
    p.on("pageerror", lambda e: errores.append(str(e)))
    p.route("**/*", lambda r: r.fulfill(body=HTML, content_type="text/html")
            if r.request.url == APP else r.fulfill(json={}))
    p.clock.set_fixed_time("2026-12-12T14:00:00Z")
    p.goto(APP)
    p.locator("[data-tdn=rapido]").click()
    crear = p.locator(".rp-crear")
    expect(crear.locator("button")).to_have_count(6)
    expect(crear).to_be_in_viewport(ratio=1)
    expect(p.locator(".rp-cx")).to_be_hidden()
    p.locator("#rp-mas summary").click()
    expect(p.locator(".rp-cx")).to_be_visible()
    expect(p.locator("#rp-mas [data-td=avisos]")).to_be_visible()
    p.locator("#rp-mas summary").click()
    crear.locator("[data-td=rutina-nueva]").click()
    expect(p.locator("#form-title")).to_have_text("Nueva rutina")
    p.locator("#cancel").click()
    crear.locator("[data-td=hb-nuevo]").click()
    p.locator("#hb-edit-nombre").fill("Leer diez páginas")
    p.locator("#form button[type=submit]").click()
    expect(p.locator("#form-dialog")).to_be_hidden()
    p.locator("[data-tdn=apartados]").click()
    campo = p.get_by_role("searchbox", name="Buscar apartado")
    campo.fill("  editar   leer paginas ")
    campo.press("Enter")
    expect(p.locator("#hb-edit-nombre")).to_have_value("Leer diez páginas")
    p.locator("#cancel").click()
    for consulta, accion in (("crear un hábito", "hb-nuevo"), ("agendar", "organizar"),
                             ("añadir una tarea", "tarea-nueva"), ("nueva rutina", "rutina-nueva"),
                             ("crear un plan de estudio", "ruta-nueva"), ("alarmas", "avisos")):
        campo.fill(consulta)
        primero = p.locator("#ap-lista .ap-t").first
        expect(primero).to_have_attribute("data-td", accion)
    campo.press("ArrowDown")
    expect(primero).to_be_focused()
    primero.press("ArrowUp")
    expect(campo).to_be_focused()
    campo.press("Escape")
    expect(campo).to_have_value("")
    expect(p.locator("#ap-lista .ap-g").first).to_be_visible()
    campo.fill("agenda")
    expect(p.locator("#ap-lista .ap-t").first).to_have_attribute("data-ir", "agenda")
    campo.fill("avisos")
    campo.press("Enter")
    expect(p.locator("#av-personal")).to_be_visible()
    expect(p.locator("#sheet-body h2").first).to_contain_text("Notificaciones")
    assert not errores, errores
    print(ancho, "creación, edición, atajos, avisos y teclado", flush=True)
    p.close()


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which("chromium"))
        try:
            for ancho in (320, 390, 1280):
                comprobar(browser, ancho)
        finally:
            browser.close()
