"""Prueba creación breve, resúmenes y alta de varios pasos en un solo guardado."""
from pathlib import Path
from shutil import which
from playwright.sync_api import expect, sync_playwright

HTML = (Path(__file__).resolve().parents[1] / "index.html").read_bytes()
APP = "https://app.test/?v=hoy"


def probar(browser, ancho):
    p = browser.new_page(viewport={"width": ancho, "height": 720},
                         timezone_id="America/Caracas", service_workers="block")
    p.set_default_timeout(7000)
    errores = []
    p.on("pageerror", lambda e: errores.append(str(e)))
    p.route("**/*", lambda r: r.fulfill(body=HTML, content_type="text/html")
            if r.request.url == APP else r.abort())
    p.clock.set_fixed_time("2026-12-04T15:00:00Z")
    p.goto(APP)
    nombre = p.locator("#hb-edit-nombre")
    pasos = p.locator("#hb-pasos-nuevos")
    guardar = p.locator("#form button[type=submit]")
    editor = p.locator("#form-dialog")
    p.locator("#add").click()
    nombre.fill("Leer")
    expect(guardar).to_be_in_viewport(ratio=1)
    expect(editor.locator("details[open]")).to_have_count(0)
    p.locator("#hb-medicion > summary").click()
    p.get_by_role("button", name="Lunes a viernes", exact=True).click()
    expect(p.locator("#days input:checked")).to_have_count(5)
    expect(p.locator("#hb-frec-resumen")).to_contain_text("Lunes a viernes")
    p.locator("#hb-edit-horario > summary").click()
    p.locator("#hb-ops [data-op=hora]").click()
    p.locator("#h-hour").select_option("9")
    p.locator("#hb-h-fin").fill("09:20")
    expect(p.locator("#hb-hora-resumen")).to_contain_text("9:20")
    expect(guardar).to_be_in_viewport(ratio=1)
    assert editor.evaluate("d => d.scrollWidth <= d.clientWidth")
    guardar.click()
    p.reload()
    p.get_by_role("button", name="Editar Leer", exact=True).click()
    expect(p.locator("#hb-hora-resumen")).to_contain_text("9:20")
    expect(p.locator("#hb-frec-resumen")).to_contain_text("Lunes a viernes")
    p.locator("#hb-medicion > summary").click()
    p.get_by_role("button", name="Fin de semana", exact=True).click()
    guardar.click()
    assert p.evaluate("state.habits[0].dias") == [5, 6]
    assert p.evaluate("state.habits[0].duracionesHora") == {"09:00": 20}
    p.locator("#add-routine").click()
    nombre.fill("Al despertar")
    pasos.fill("Abrir las cortinas\n\n  Beber agua  ")
    guardar.click()
    filas = p.locator("#list .children .hb-paso-num")
    expect(filas).to_have_count(2)
    p.get_by_role("button", name="Editar Al despertar", exact=True).click()
    expect(pasos).to_have_value("")
    pasos.fill("Meditar")
    p.locator("#cancel").click()
    expect(filas).to_have_count(2)
    p.get_by_role("button", name="Editar Al despertar", exact=True).click()
    expect(pasos).to_have_value("")
    pasos.fill("Meditar")
    guardar.click()
    expect(filas).to_have_count(3)
    p.reload()
    p.locator("#list .title").filter(has_text="Al despertar").click()
    expect(filas).to_have_count(3)
    p.get_by_role("button", name="Editar Meditar", exact=True).click()
    nombre.fill("Respirar")
    guardar.click()
    assert p.evaluate("state.habits.filter(h=>h.padre).map(h=>h.nombre)") == [
        "Abrir las cortinas", "Beber agua", "Respirar"]
    assert not errores, errores
    p.close()


if __name__ == "__main__":
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=which("chromium"))
        for ancho in [320, 390, 1280]:
            probar(b, ancho)
            print(ancho, "alta, resúmenes, horarios y edición de pasos", flush=True)
        b.close()
