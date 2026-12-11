"""Verifica los nombres de hábitos desde el formulario publicado con datos locales."""
from pathlib import Path
from shutil import which
from playwright.sync_api import sync_playwright, expect

APP = "https://app.test/?v=hoy"
HTML = (Path(__file__).resolve().parents[1] / "index.html").read_text()


def probar(browser, ancho):
    ctx = browser.new_context(viewport={"width": ancho, "height": 844}, service_workers="block",
                              timezone_id="America/Caracas")
    p = ctx.new_page()
    p.set_default_timeout(6000)
    errores = []
    p.on("pageerror", lambda e: errores.append(str(e)))
    p.route("**/*", lambda r: r.fulfill(body=HTML, content_type="text/html") if r.request.url.startswith("https://app.test/?v=") else r.abort())
    p.clock.set_fixed_time("2026-12-04T15:00:00Z")
    p.goto(APP)
    p.locator("#add").click()
    campo = p.locator("#hb-edit-nombre")
    vista = p.locator("#hb-nombre-vista")
    guardar = p.locator("#form button[type=submit]")
    guardar.click()
    expect(campo).to_be_focused()
    campo.fill("Leer 5 páginas")
    p.locator("#hb-edit-horario > summary").click()
    p.locator('[data-op="despues"]').click()
    p.locator('[data-senal="Después del café"]').click()
    esperado = "Leer 5 páginas"
    expect(vista).to_have_text("Nombre automático · " + esperado)
    guardar.click()
    expect(p.locator("#form-dialog")).to_be_hidden()
    assert p.evaluate("state.habits.at(-1).nombre") == esperado
    titulo = p.locator("#list .name strong").filter(has_text=esperado)
    expect(titulo).to_have_css("font-weight", "700")
    p.reload()
    p.get_by_role("button", name="Editar " + esperado, exact=True).click()
    expect(campo).to_have_value("Leer 5 páginas")
    p.locator("#hb-edit-detalles > summary").click()
    p.locator('[name=lugar]').fill("en el sofá")
    expect(vista).to_have_text("Nombre automático · " + esperado)
    p.locator("#hb-nombre-modo").click()
    campo.fill("Mi lectura")
    guardar.click()
    assert p.evaluate("state.habits.at(-1).nombre") == "Mi lectura"
    p.get_by_role("button", name="Editar Mi lectura", exact=True).click()
    expect(campo).to_have_value("Mi lectura")
    expect(vista).to_be_hidden()
    p.locator("#cancel").click()
    p.locator("#add-routine").click()
    campo.fill("Por la mañana")
    expect(p.locator("#hb-nombre-modo")).to_be_hidden()
    guardar.click()
    rutina = p.evaluate("state.habits.at(-1).id")
    p.locator(f'[data-hv="{rutina}"] .check').click()
    p.locator(f'[data-act=add-in][data-id="{rutina}"]').click()
    campo.fill("Meditar")
    p.locator("#hb-medicion > summary").click()
    p.locator("#hb-medicion label").filter(has_text="Cronómetro").click()
    p.locator("[name=meta]").fill("5")
    expect(vista).to_contain_text("Meditar 5 minutos")
    guardar.click()
    assert p.evaluate("state.habits.at(-1).nombre") == "Meditar 5 minutos"
    p.goto("https://app.test/?v=agenda")
    p.locator("#ag-hb-ir").click()
    expect(p.locator("#view-hoy")).to_be_visible()
    # El acceso de la agenda vuelve a la misma rutina y conserva el nombre.
    if not p.get_by_role("button", name="Editar Meditar 5 minutos", exact=True).is_visible():
        p.locator(f'[data-hv="{rutina}"] .check').click()
    expect(p.get_by_role("button", name="Editar Meditar 5 minutos", exact=True)).to_be_visible()
    # Solo la versión mínima indicada por la persona también sirve de acción concreta.
    p.locator("#add").click()
    p.locator("#hb-edit-detalles > summary").click()
    p.locator("[name=minima]").fill("Abrir el cuaderno")
    expect(vista).to_contain_text("Abrir el cuaderno")
    guardar.click()
    assert p.evaluate("state.habits.at(-1).nombre") == "Abrir el cuaderno"
    p.locator("#add").click()
    campo.fill("Resolver")
    p.locator("#hb-medicion > summary").click()
    p.locator('label').filter(has=p.locator('input[name=modo][value=veces]')).click()
    p.locator("#hb-meta").fill("2")
    p.locator("#hb-unidad").fill("documentos de ejercicios")
    expect(vista).to_contain_text("Resolver 2 documentos de ejercicios al día")
    guardar.click()
    p.goto(APP)
    fila = p.locator("#list .habit").filter(has_text="Resolver 2 documentos")
    fila.locator(".check").click()
    expect(fila).to_contain_text("1 de 2 documentos de ejercicios")
    fila.get_by_role("button", name="Editar Resolver 2 documentos de ejercicios al día").click()
    expect(p.locator("#hb-unidad")).to_have_value("documentos de ejercicios")
    p.locator("#cancel").click()
    # La cantidad cero es una regla válida y el título manual conserva su redacción.
    p.locator("#add").click()
    campo.fill("Tomar café")
    p.locator("#hb-medicion > summary").click()
    p.locator("#hb-edit-meta > summary").click()
    p.locator("#hb-mt-tipos label").filter(has_text="Como máximo").click()
    p.locator("#hb-mt-n").fill("0")
    p.locator("#hb-mt-u").fill("tazas")
    expect(vista).to_contain_text("Tomar café máx. 0 tazas")
    guardar.click()
    assert p.evaluate("state.habits.at(-1).tipoMeta.n") == 0
    p.locator("#add").click()
    campo.fill("Caminar")
    p.locator("#hb-edit-horario > summary").click()
    p.locator("#hb-ops [data-op=hora]").click()
    p.locator("#h-hour").select_option("9")
    p.locator("#hb-h-fin").fill("09:35")
    guardar.click()
    p.goto(APP)
    p.get_by_role("button", name="Editar Caminar", exact=True).click()
    p.locator("#hb-edit-horario > summary").click()
    p.locator("[data-ed-hora='09:00']").click()
    p.locator("#h-hour").select_option("10")
    p.locator("#hb-h-fin").fill("10:45")
    guardar.click()
    p.reload()
    assert p.evaluate("state.habits.at(-1).horas") == ["10:00"]
    assert p.evaluate("state.habits.at(-1).duracionesHora") == {"10:00": 45}
    assert not errores, errores
    ctx.close()


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which("chromium"))
        for ancho in [320, 390, 1280]:
            probar(browser, ancho)
            print(ancho, "nombres automáticos, manuales, rutina, agenda y recarga", flush=True)
        browser.close()
