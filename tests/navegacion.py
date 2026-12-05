"""Comprueba los accesos diarios desde Prioridades y Apartados."""
from pathlib import Path
from shutil import which

from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / "index.html").read_text()
APP = "https://app.test/"


def comprobar(browser, ancho):
    pagina = browser.new_page(
        viewport={"width": ancho, "height": 844},
        timezone_id="America/Caracas",
        service_workers="block",
    )
    errores = []
    pagina.on("pageerror", lambda error: errores.append(str(error)))
    pagina.route("**/*", lambda ruta: ruta.fulfill(body=HTML, content_type="text/html")
                 if ruta.request.url == APP else ruta.abort())
    pagina.clock.set_fixed_time("2026-12-04T15:00:00Z")
    pagina.goto(APP)

    pagina.locator("[data-tdn=prioridades]").click()
    pagina.get_by_role("button", name="Conexiones", exact=True).click()
    expect(pagina.get_by_role("heading", name="Conexiones", exact=True)).to_be_visible()
    expect(pagina.locator("#s-vac")).to_be_hidden()
    pagina.get_by_role("button", name="Cerrar", exact=True).last.click()

    pagina.locator("[data-tdn=apartados]").click()
    campo = pagina.get_by_role("searchbox", name="Buscar apartado")
    campo.fill("habitos")
    expect(pagina.locator(".ap-t[data-ir=hoy]")).to_be_visible()
    campo.fill("  GoÓgle   taskS")
    expect(pagina.locator(".ap-t:visible")).to_have_count(1)
    campo.fill("SinCoincidencias")
    expect(pagina.locator("#ap-sin-resultados")).to_be_visible()
    campo.fill("agenda")
    pagina.locator(".ap-t[data-ir=agenda]").click()
    volver = pagina.locator("#ir-inicio")
    expect(volver).to_have_text("‹ Apartados")
    volver.click()
    expect(campo).to_have_value("")
    campo.fill("Notion")
    expect(pagina.locator(".ap-t[data-td=cx-notion]")).to_be_visible()

    assert not errores, errores
    pagina.close()


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which("chromium"))
        try:
            for ancho in (320, 390, 1280):
                comprobar(browser, ancho)
                print(f"{ancho} px · accesos, búsqueda y regreso comprobados")
        finally:
            browser.close()
