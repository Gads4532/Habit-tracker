"""Verifica los grupos de Ajustes, el acceso a avisos y el guardado al cambiar de hoja."""
from pathlib import Path
from shutil import which

from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / "index.html").read_bytes()
APP = "https://app.test/?v=prioridades"


def comprobar(browser, ancho):
    p = browser.new_page(viewport={"width": ancho, "height": 844},
                         timezone_id="America/Caracas", service_workers="block")
    errores = []
    p.on("pageerror", lambda e: errores.append(str(e)))
    p.route("**/*", lambda r: r.fulfill(body=HTML, content_type="text/html")
            if r.request.url == APP else r.fulfill(json={}))
    p.clock.set_fixed_time("2026-12-12T14:00:00Z")
    p.goto(APP)
    p.locator("#open-ajustes").click()
    panel = p.locator("#s-panel")
    expect(panel.locator(".s-grupo[open]")).to_have_count(0)
    expect(p.locator("#sheet-body .hecho-btn")).to_be_visible()
    expect(p.locator("#s-ok")).to_be_hidden()
    expect(p.locator("#s-buscar")).to_be_in_viewport(ratio=1)
    expect(panel.locator("#s-nt-atajo")).to_be_visible()
    expect(panel.locator("#s-av")).to_be_in_viewport(ratio=1)
    expect(panel.locator("#s-inicio")).to_be_in_viewport(ratio=1)
    expect(panel.locator("#s-gt")).to_be_hidden()
    assert p.locator("#sheet-body").evaluate("e => e.scrollHeight <= e.clientHeight")

    def alternar(nombre):
        panel.locator(f"#s-{nombre} > summary").click()
        assert p.locator("#sheet-body").evaluate("e => e.scrollWidth <= e.clientWidth")

    for nombre, botones in (("conexiones", ["nt", "gt", "gcal", "cx-hist"]),
                             ("vac-box", ["vac-b"]), ("dispositivo", ["conf", "tson"])):
        alternar(nombre)
        for boton in botones:
            expect(panel.locator("#s-" + boton)).to_be_visible()
        alternar(nombre)

    panel.locator("#s-inicio").select_option("inicio")
    alternar("horarios")
    assert panel.locator(".s-descanso select").evaluate_all(
        "campos => campos.length === 3 && campos.every(c => c.offsetWidth >= 48 && c.offsetHeight >= 44)")
    panel.locator("#s-dormir-h").select_option("10")
    panel.locator("#s-dormir-m").select_option("16")
    panel.locator("#s-dormir-ap").select_option("PM")
    panel.locator("#s-v1").fill("09:10")
    alternar("distracciones")
    expect(panel.locator("#s-horarios")).not_to_have_attribute("open", "")
    expect(panel.locator("#s-v1")).to_have_value("09:10")
    panel.locator("#s-alts").fill("Leer\nCaminar")
    panel.locator("#s-an").fill("Prueba")
    panel.locator("#s-au").fill("example.com")
    panel.locator("#s-add").click()
    nueva = panel.locator("#s-apps .app-row").filter(has_text="Prueba")
    expect(nueva).to_be_visible()
    expect(panel.locator("#s-alts")).to_have_value("Leer\nCaminar")
    nueva.get_by_role("button").click()
    expect(nueva).to_have_count(0)
    alternar("distracciones")
    panel.locator("#s-av").click()
    expect(panel).to_be_hidden()
    expect(p.get_by_role("heading", name="Notificaciones")).to_be_visible()
    p.reload()
    p.locator("#open-ajustes").click()
    expect(panel.locator("#s-inicio")).to_have_value("inicio")
    expect(panel.locator("#s-dormir")).to_have_value("22:16")
    expect(panel.locator("#s-v1")).to_have_value("09:10")
    expect(panel.locator("#s-alts")).to_have_value("Leer\nCaminar")
    alternar("enf")
    panel.locator("#s-lim").select_option("7")
    alternar("enf")
    p.locator("#sheet-body .hecho-btn").click()
    p.locator("#open-ajustes").click()
    expect(panel.locator("#s-lim")).to_have_value("7")
    assert not errores, errores
    print(ancho, "ajustes, conexiones, horarios, apps y avisos verificados", flush=True)
    p.close()


if __name__ == "__main__":
    with sync_playwright() as pw:
        navegador = pw.chromium.launch(executable_path=which("chromium"))
        try:
            for ancho in (320, 390, 1280):
                comprobar(navegador, ancho)
        finally:
            navegador.close()
