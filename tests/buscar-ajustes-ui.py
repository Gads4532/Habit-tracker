"""La lupa ubica ajustes sin tocar valores ni descartar cambios de la hoja."""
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
    p.add_init_script("localStorage.setItem('habit-solo-local','1')")
    p.clock.set_fixed_time("2026-12-12T14:00:00Z")
    p.goto(APP)
    campo = p.locator("#buscar-opciones-campo")
    resultados = p.locator("#buscar-opciones-lista button")
    lupa = p.locator("#s-buscar")
    panel = p.locator("#s-panel")

    def buscar(texto, titulo, destino, global_=False):
        (p.locator("#buscar-opciones") if global_ else lupa).click()
        expect(campo).to_be_focused()
        campo.fill(texto)
        resultados.filter(has=p.get_by_text(titulo, exact=True)).click()
        expect(campo).to_be_hidden()
        expect(p.locator(destino)).to_be_focused()
        expect(p.locator(destino)).to_be_in_viewport(ratio=1)

    buscar("hora dormir", "Hora de dormir", "#s-dormir-h", global_=True)
    expect(lupa).to_have_accessible_name("Buscar en Ajustes")
    assert p.locator("#sheet-body").evaluate("e => e.scrollWidth <= e.clientWidth")
    inicio = panel.locator("#s-inicio")
    inicio.select_option("inicio")
    panel.locator("#s-v1").fill("09:10")
    buscar("calendario", "Google Calendar", "#s-gcal")
    expect(panel.locator("#s-conexiones")).to_have_attribute("open", "")
    buscar("vacaciones", "Modo vacaciones", "#s-vac-box > summary")
    expect(panel.locator("#s-vac-b")).to_have_text("Tomar vacaciones")
    sonido = panel.locator("#s-tson")
    estado = sonido.is_checked()
    buscar("temporizador", "Sonido al terminar el temporizador", "#s-tson")
    assert sonido.is_checked() == estado
    lupa.click()
    campo.fill("meta de XP")
    expect(resultados).to_have_count(0)
    campo.press("Escape")
    expect(campo).to_be_hidden()
    expect(inicio).to_have_value("inicio")
    expect(panel.locator("#s-v1")).to_have_value("09:10")
    assert p.evaluate("localStorage.getItem('habit-inicio')") != "inicio"

    buscar("configura telefono", "Configura tu teléfono", "#s-conf")
    panel.locator("#s-conf").click()
    expect(lupa).to_have_accessible_name("Buscar en Configura tu teléfono")
    pasos = p.locator("#sheet-body button[data-c]")
    expect(pasos).to_have_count(10)
    antes = pasos.evaluate_all("bs => bs.map(b => b.innerHTML)")
    buscar("escala grises", "Pantalla en escala de grises", '[data-c="grises"]')
    assert antes == pasos.evaluate_all("bs => bs.map(b => b.innerHTML)")
    p.locator("#cf-ok").click()
    buscar("no molestar", "No molestar en tus bloques de enfoque", '[data-c="dnd"]', global_=True)
    assert antes == pasos.evaluate_all("bs => bs.map(b => b.innerHTML)")
    assert not errores, errores
    print(ancho, "lupa de ajustes y teléfono verificada", flush=True)
    p.close()


if __name__ == "__main__":
    with sync_playwright() as pw:
        navegador = pw.chromium.launch(executable_path=which("chromium"))
        try:
            for ancho in (320, 1280):
                comprobar(navegador, ancho)
        finally:
            navegador.close()
