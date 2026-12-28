"""Recorre las tres vistas de la agenda y completa las actividades en orden."""
from pathlib import Path
from shutil import which

from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / "index.html").read_bytes()
APP = "https://app.test/?v=agenda"


def probar(browser, ancho):
    p = browser.new_page(viewport={"width": ancho, "height": 844},
                         has_touch=ancho < 600, is_mobile=ancho < 600,
                         timezone_id="America/Caracas", service_workers="block")
    errores = []
    p.on("pageerror", lambda e: errores.append(str(e)))
    p.route("**/*", lambda r: r.fulfill(body=HTML, content_type="text/html")
            if r.request.url == APP else r.fulfill(json={}))
    p.add_init_script("localStorage.setItem('habit-solo-local','1')")
    p.clock.set_fixed_time("2026-12-05T13:00:00Z")
    p.goto(APP)
    vistas = p.get_by_role("group", name="Ver la agenda como", exact=True)

    def selector(activa, hoy=True):
        opciones = ["Lista", "Una a una", "Calendario"] if hoy else ["Lista", "Calendario"]
        expect(vistas).to_be_in_viewport(ratio=1)
        expect(vistas.get_by_role("button")).to_have_text(opciones)
        expect(vistas.locator("[aria-pressed=true]")).to_have_text(activa)
        # Consulta y mide en el mismo repintado, también al iniciar la cuenta local.
        assert p.evaluate("""() => {
            const n = document.querySelector('#view-agenda').shadowRoot.querySelector('.agc-seg');
            return n.scrollWidth <= n.clientWidth + 1 && [...n.children].every(b =>
                b.offsetHeight >= 44 && b.offsetWidth >= 44 && b.scrollWidth <= b.clientWidth + 1);
        }""")

    # Disponibles también antes de planificar el día y sin desplegar Detalles.
    selector("Lista")
    expect(p.locator("#ag-detalles")).to_have_attribute("aria-expanded", "false")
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
    selector("Lista")
    if ancho == 320:
        p.evaluate("document.documentElement.style.fontSize='200%'")
        selector("Lista")
        p.evaluate("document.documentElement.style.fontSize=''")
    expect(p.get_by_role("button", name="Calendario", exact=True)).to_have_count(1)
    p.get_by_role("button", name="Una a una", exact=True).press("Enter")
    selector("Una a una")
    expect(vistas.locator("[aria-pressed=true]")).to_be_focused()
    # En otra fecha Lista es el equivalente de Una a una. Volver a pulsar
    # la opción ya activa conserva la preferencia para hoy.
    p.locator('.agd-hnav [data-agd="-1"]').click()
    selector("Lista", hoy=False)
    vistas.get_by_role("button", name="Lista", exact=True).click()
    p.locator('.agd-nav [data-agd="0"]').click()
    selector("Una a una")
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
    calendario = vistas.get_by_role("button", name="Calendario", exact=True)
    if ancho < 600:
        calendario.tap()
    else:
        calendario.click()
    selector("Calendario")
    p.locator('.agd-hnav [data-agd="1"]').click()
    selector("Calendario", hoy=False)
    p.locator('.agd-nav [data-agd="0"]').click()
    selector("Calendario")
    p.get_by_role("button", name="Lista", exact=True).click()
    selector("Lista")
    expect(p.locator(".ag-una")).to_have_count(0)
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
