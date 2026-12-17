"""Recorre las tres vistas de la agenda y completa las actividades en orden."""
from pathlib import Path
from shutil import which

from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / "index.html").read_bytes()
APP = "https://app.test/?v=agenda"


def probar(browser, ancho):
    p = browser.new_page(viewport={"width": ancho, "height": 844},
                         timezone_id="America/Caracas", service_workers="block")
    errores = []
    p.on("pageerror", lambda e: errores.append(str(e)))
    p.route("**/*", lambda r: r.fulfill(body=HTML, content_type="text/html")
            if r.request.url == APP else r.fulfill(json={}))
    p.clock.set_fixed_time("2026-12-05T13:00:00Z")
    p.goto(APP)
    p.evaluate("""() => {
      const a = state.enfoque.agendaHoy;
      a.ocultos = ['sueno:bajar'];
      state.tareas.items.push({id:'exposicion',titulo:'Preparar la exposición',hora:'11:00',hecha:false,lista:'inbox'});
      a.items = ['Preparar la exposición', 'Ensayar en voz alta'].map((t, i) => ({
        t, id:'paso-'+i, tipo:i ? 'libre' : 'tarea', ref:i ? '' : 'exposicion', h:i ? '10:00':'11:00', min:15, hecho:false, alta:Date.now()
      }));
      state.enfoque.ordenVista = {['agenda:'+today()]:{ids:['paso-0','paso-1'], en:Date.now()}};
      save();
    }""")
    p.reload()
    p.locator(".ag-elegir-vista summary").click()
    p.get_by_role("button", name="Una a una", exact=True).click()
    tarjeta = p.locator(".ag-una")
    titulo = tarjeta.get_by_role("heading")
    expect(titulo).to_have_text("Preparar la exposición")
    expect(p.get_by_text("Ensayar en voz alta",exact=True).filter(visible=True)).to_have_count(0)
    expect(tarjeta).to_contain_text("Paso 1 de")
    tarjeta.get_by_role("button", name="Cambiar hora", exact=False).click()
    p.locator("#ag-hora-elegida").fill("11:15")
    p.locator("#ag-confirmar-hora [type=submit]").click()
    p.reload()
    expect(titulo).to_have_text("Preparar la exposición")
    expect(tarjeta.locator("#ag-una-h")).to_contain_text("11:15")
    boton = tarjeta.get_by_role("button", name="Hecho", exact=True)
    boton.click()
    expect(titulo).to_have_text("Ensayar en voz alta")
    expect(tarjeta).to_contain_text("Paso 2 de 2")
    assert p.evaluate("state.tareas.items.find(x=>x.id==='exposicion').hecha")
    p.get_by_role("button", name="Calendario",exact=True).click()
    expect(p.locator("[data-agc-vista=cal]")).to_have_attribute("aria-pressed","true")
    p.get_by_role("button", name="Lista", exact=True).click()
    expect(p.locator(".ag-una")).to_have_count(0)
    p.locator(".ag-elegir-vista summary").click()
    p.get_by_role("button", name="Una a una",exact=True).click()
    expect(titulo).to_have_text("Ensayar en voz alta")
    boton.click()
    p.wait_for_function("state.enfoque.agendaHoy.items.find(x=>x.id==='paso-1').hecho")
    p.reload()
    expect(titulo).to_have_text("Completaste las actividades de hoy")
    assert tarjeta.bounding_box()["width"] <= ancho
    assert not errores, errores
    print(ancho, "orden manual, actividad única, edición, avance, cambio de vista y recarga", flush=True)
    p.close()


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which("chromium"))
        try:
            for ancho in [320, 390, 1280]:
                probar(browser, ancho)
        finally:
            browser.close()
