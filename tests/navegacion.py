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

    # Inicio reúne lo de hoy en una sola pantalla y conserva los paneles al sincronizar.
    pagina.locator("[data-tdn=inicio]").click()
    inicio = pagina.locator("#view-inicio")
    accesos = inicio.get_by_role("navigation", name="Accesos diarios")
    expect(accesos.get_by_role("button")).to_have_text(["Agenda", "Hábitos", "Estudio"])
    expect(accesos).to_be_in_viewport(ratio=1)
    expect(inicio.locator(".ini-grupo[open]")).to_have_count(0)
    expect(inicio.locator("#ini-foco")).to_be_visible()
    expect(inicio.locator("#ini-entrar")).to_be_hidden()
    for panel, destino in (("plan", "#ini-ad"), ("acciones", "#ini-c-est"),
                           ("bienestar", "#ini-c-gr"), ("directorio", "#ini-secciones"),
                           ("perfil", "#ini-entrar")):
        resumen = inicio.locator(f"#ini-{panel} > summary")
        resumen.click()
        pagina.evaluate("window.renderInicio()")
        expect(inicio.locator(destino)).to_be_visible()
        resumen.click()
        expect(inicio.locator(destino)).to_be_hidden()
    for seccion in ("agenda", "hoy", "estudio"):
        accesos.locator(f"[data-ir={seccion}]").click()
        expect(pagina.locator(f"#view-{seccion}")).to_be_visible()
        expect(pagina.locator("#ir-inicio")).to_have_text("‹ Inicio")
        pagina.locator("#ir-inicio").click()
    pagina.locator("[data-tdn=rapido]").click()
    expect(pagina.locator(".rp-at .td-a").first).to_be_visible()
    pagina.locator("[data-tdn=prioridades]").click()
    expect(pagina.locator("body.cabecera-breve")).to_have_count(0)
    expect(pagina.locator("#sync")).to_be_visible()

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
