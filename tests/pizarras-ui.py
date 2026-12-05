"""Prueba las acciones del lienzo sobre almacenamiento local y sin servicios externos."""
from pathlib import Path
from shutil import which

from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / "index.html").read_text()
APP = "https://app.test/?v=pizarra"


def probar(browser, ancho):
    pagina = browser.new_page(viewport={"width": ancho, "height": 844}, has_touch=ancho < 600,
                              timezone_id="America/Caracas", service_workers="block")
    errores = []
    pagina.on("pageerror", lambda e: errores.append(str(e)))
    pagina.route("**/*", lambda ruta: ruta.fulfill(body=HTML, content_type="text/html")
                 if ruta.request.url == APP else ruta.abort())
    pagina.clock.set_fixed_time("2026-12-04T15:00:00Z")
    pagina.goto(APP)
    # El temporizador de conexiones también se ejecuta al usar la app sin iniciar sesión.
    pagina.evaluate("ntaOpc.gTick()")
    nueva = pagina.get_by_role("button", name="Nueva pizarra")
    expect(nueva).to_be_in_viewport()
    orden = "() => [...document.querySelector('#view-pizarra').shadowRoot.querySelectorAll('[data-p=blanco],[data-b],.pz-accesos summary')].map(e=>e.getBoundingClientRect().y)"
    inicial = pagina.evaluate(orden)
    assert len(inicial) == 2 and inicial[0] < inicial[1]
    nueva.click()
    undo, redo = pagina.locator("#pz-undo"), pagina.locator("#pz-redo")
    expect(undo).to_be_disabled()
    expect(redo).to_be_disabled()
    nombre = pagina.get_by_role("textbox", name="Nombre de la pizarra")
    nombre.fill("Ideas para el lunes")
    nombre.press("Enter")
    nota = pagina.get_by_role("button", name="+ Nota", exact=True)
    (nota.tap if ancho < 600 else nota.click)()
    texto = pagina.get_by_role("textbox", name="Texto del elemento")
    expect(texto).to_be_focused()
    texto.fill("Primera idea\nY otra línea")
    pagina.get_by_role("button", name="Lavanda").click()
    pagina.locator(".pz-formato summary").click()
    pagina.locator("#pz-grados").fill("24")
    pagina.get_by_role("button", name="Listo", exact=True).click()
    elemento = pagina.locator("#pz-g > g").first
    expect(elemento.locator(".nt")).to_have_text("Primera idea\nY otra línea")
    expect(elemento).to_have_attribute("data-angulo", "24")
    expect(elemento.locator("rect")).to_have_attribute("fill", "#d9c5ff")
    # Deshacer durante la edición guarda el cambio como una acción y cierra el editor.
    elemento.press("Enter")
    texto.fill("Segunda versión")
    undo.click()
    expect(texto).to_be_hidden()
    expect(elemento.locator(".nt")).to_have_text("Primera idea\nY otra línea")
    redo.click()
    expect(elemento.locator(".nt")).to_have_text("Segunda versión")
    undo.click()
    expect(elemento.locator(".nt")).to_have_text("Primera idea\nY otra línea")
    expect(redo).to_be_enabled()
    for control in (undo, redo, pagina.locator(".pz-instrumentos summary"), pagina.locator("#pz-svg")):
        caja = control.bounding_box()
        assert caja["x"] >= -1 and caja["x"] + caja["width"] <= ancho + 1, (ancho, caja)
    # Arrastrar cambia la posición. Escribir o seleccionar texto no inicia un arrastre.
    elemento.scroll_into_view_if_needed()
    caja = elemento.bounding_box()
    x, y = caja["x"] + caja["width"]/2, caja["y"] + caja["height"]/2
    origen = elemento.locator("rect").get_attribute("x")
    pagina.mouse.move(x, y)
    pagina.mouse.down()
    pagina.evaluate("renderAll()")  # Una actualización de la app durante el gesto.
    pagina.mouse.move(x + 28, y + 23, steps=6)
    pagina.mouse.up()
    expect(elemento.locator("rect")).not_to_have_attribute("x", origen)
    x_movido = elemento.locator("rect").get_attribute("x")
    expect(redo).to_be_disabled()  # El movimiento crea una cronología nueva.
    undo.click()
    expect(elemento.locator("rect")).to_have_attribute("x", origen)
    redo.click()
    expect(elemento.locator("rect")).to_have_attribute("x", x_movido)
    expect(texto).to_be_hidden()
    # El borrador puede empezar en un punto vacío y alcanzar una nota durante el movimiento.
    pagina.locator(".pz-instrumentos summary").click()
    pagina.locator("[data-m=borrar]").click()
    lienzo = pagina.locator("#pz-svg").bounding_box()
    objetivo = elemento.bounding_box()
    pagina.mouse.move(lienzo["x"] + 4, lienzo["y"] + 4)
    pagina.mouse.down()
    pagina.mouse.move(objetivo["x"] + objetivo["width"]/2, objetivo["y"] + objetivo["height"]/2, steps=9)
    pagina.mouse.up()
    expect(elemento).to_have_count(0)
    undo.click()
    expect(elemento.locator(".nt")).to_have_text("Primera idea\nY otra línea")
    redo.click()
    expect(elemento).to_have_count(0)
    undo.click()
    pagina.locator(".pz-instrumentos summary").click()
    pagina.locator("[data-m=mover]").click()
    elemento.focus()
    antes = float(elemento.locator("rect").get_attribute("x"))
    elemento.press("ArrowRight")
    assert float(elemento.locator("rect").get_attribute("x")) == antes + 10
    elemento.press("Enter")
    expect(texto).to_be_focused()
    texto.fill("Cambio temporal")
    pagina.locator(".pz-formato summary").click()
    pagina.get_by_role("button", name="Cancelar edición").click()
    expect(elemento.locator(".nt")).to_have_text("Primera idea\nY otra línea")
    # Un toque basta para escribir; un borrador vacío no deja una tarjeta fantasma.
    nota.click()
    pagina.get_by_role("button", name="Listo", exact=True).click()
    expect(pagina.locator("#pz-g > g")).to_have_count(1)
    pagina.get_by_role("button", name="+ Texto", exact=True).click()
    texto.fill("Texto libre")
    pagina.reload()
    pagina.locator("[data-b]").filter(has_text="Ideas para el lunes").click()
    expect(pagina.locator("#pz-g > g")).to_have_count(2)
    expect(pagina.locator("#pz-g .tx")).to_have_text("Texto libre")
    expect(elemento.locator("rect")).to_have_attribute("fill", "#d9c5ff")
    # Los modos para colocar a mano, dibujar y deshacer permanecen accesibles.
    pagina.locator(".pz-instrumentos summary").click()
    pagina.get_by_role("button", name="Colocar nota").click()
    pagina.locator("#pz-svg").click(position={"x": 20, "y": 25})
    texto.fill("En la esquina")
    texto.press("Control+Enter")
    expect(pagina.locator("#pz-g > g")).to_have_count(3)
    undo.click()
    expect(pagina.locator("#pz-g > g")).to_have_count(2)
    expect(redo).to_be_enabled()
    # Un toque sin trazar y abrir/cerrar sin escribir no deben consumir el paso de Rehacer.
    pagina.locator(".pz-instrumentos summary").click()
    pagina.locator("[data-m=lapiz]").click()
    lienzo_svg = pagina.locator("#pz-svg")
    (lienzo_svg.tap if ancho < 600 else lienzo_svg.click)(position={"x": 12, "y": 15})
    expect(pagina.locator("#pz-g > g")).to_have_count(2)
    expect(redo).to_be_enabled()
    nota.click()
    pagina.get_by_role("button", name="Listo", exact=True).click()
    expect(redo).to_be_enabled()
    redo.click()
    expect(pagina.locator("#pz-g > g")).to_have_count(3)
    undo.click()
    for modo in ("lapiz", "flecha"):
        pagina.locator(".pz-instrumentos summary").click()
        pagina.locator(f"[data-m={modo}]").click()
        r = pagina.locator("#pz-svg").bounding_box()
        x, y = r["x"] + 30, r["y"] + 65
        pagina.mouse.move(x, y)
        pagina.mouse.down()
        pagina.mouse.move(x + 60, y + 35, steps=8)
        pagina.mouse.up()
    figuras = pagina.locator("#pz-g > g")
    expect(figuras).to_have_count(4)
    expect(redo).to_be_disabled()
    ids = figuras.evaluate_all("grupos => grupos.map(g => g.dataset.id)")
    undo.click()
    expect(figuras).to_have_count(3)
    undo.click()
    expect(figuras).to_have_count(2)
    redo.click()
    expect(figuras).to_have_count(3)
    redo.click()
    assert figuras.evaluate_all("grupos => grupos.map(g => g.dataset.id)") == ids
    expect(redo).to_be_disabled()
    # Dejamos la flecha pendiente de rehacer en esta pizarra.
    undo.click()
    expect(figuras).to_have_count(3)
    pagina.locator("#pz-save").click()
    pagina.locator("#pz-back").click()
    existente = pagina.locator("[data-b]").filter(has_text="Ideas para el lunes")
    expect(existente).to_be_visible()
    con_pizarra = pagina.evaluate(orden)
    assert len(con_pizarra) == 3 and con_pizarra[0] < con_pizarra[1] < con_pizarra[2]
    # Otra pizarra empieza con un historial vacío. Sus cambios no tocan los de la primera.
    nueva.click()
    expect(undo).to_be_disabled()
    expect(redo).to_be_disabled()
    pagina.get_by_role("button", name="+ Texto", exact=True).click()
    texto.fill("Solo en la segunda pizarra")
    texto.press("Control+Enter")
    undo.click()
    expect(figuras).to_have_count(0)
    redo.click()
    expect(pagina.locator("#pz-g .tx")).to_have_text("Solo en la segunda pizarra")
    pagina.locator("#pz-back").click()
    existente.click()
    assert figuras.evaluate_all("grupos => grupos.map(g => g.dataset.id)") == ids[:-1]
    expect(undo).to_be_disabled()
    expect(redo).to_be_disabled()
    pagina.locator("#pz-back").click()
    pagina.locator(".pz-accesos summary").click()
    expect(pagina.locator("#nt-row")).to_contain_text("Conectar Notion")
    expect(pagina.locator("#pz-jr")).to_be_visible()
    # La existencia del permiso y la elección de un destino son dos estados distintos.
    pagina.evaluate("""() => {
      saveAuth({uid:'prueba-pz',access_token:'simulado',expires_at:Date.now()+86400000});
      localStorage.setItem('rumbo-notion-local:prueba-pz', JSON.stringify({token:'simulado'}));
      renderPizarras();
    }""")
    pagina.locator(".pz-accesos summary").click()
    expect(pagina.locator("#nt-row")).to_contain_text("Organizar destino de pizarras")
    pagina.evaluate("""() => {
      localStorage.setItem('rumbo-notion-local:prueba-pz', JSON.stringify({token:'simulado',pageId:'pagina',pageTitle:'Mis ideas'}));
      renderPizarras();
    }""")
    pagina.locator(".pz-accesos summary").click()
    expect(pagina.locator("#nt-row")).to_contain_text("Notion conectado")
    expect(pagina.locator("#nt-row")).to_contain_text("Mis ideas")
    pagina.locator(".pz-plantillas summary").click()
    pagina.get_by_role("button", name="Lluvia de ideas").click()
    expect(pagina.locator("#pz-g > g")).to_have_count(5)
    assert not errores, errores
    pagina.close()


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which("chromium"))
        try:
            for ancho in (320, 390, 1280):
                probar(browser, ancho)
                print(f"{ancho} px · edición directa, formato, movimiento, persistencia, dibujo, deshacer y rehacer verificados")
        finally:
            browser.close()
