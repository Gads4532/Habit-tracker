"""Comprueba la hora obligatoria y la edición por paso desde la agenda real."""
from pathlib import Path
from shutil import which
from playwright.sync_api import expect, sync_playwright


APP = "https://app.test/?v=agenda"
HTML = (Path(__file__).resolve().parents[1] / "index.html").read_bytes()


def probar(browser, ancho):
    p = browser.new_page(viewport={"width": ancho, "height": 844},
                         timezone_id="America/Caracas", service_workers="block")
    errores = []
    p.on("pageerror", lambda e: errores.append(str(e)))
    p.route("**/*", lambda r: r.fulfill(body=HTML, content_type="text/html")
            if r.request.url == APP else r.fulfill(json={}))
    p.clock.set_fixed_time("2026-12-05T13:00:00Z")
    p.goto(APP)
    p.locator("#ag-detalles").click()
    p.locator("#ag-add").click()
    tipo = p.locator("#aa-tipos")
    tipo.select_option("cons")
    p.locator("#cf-t").fill("Revisar el correo")
    p.locator("#cf-h").fill("")
    p.locator("#aa-cons").click()
    expect(p.locator("#cf-h")).to_be_focused()
    tipo.select_option("estudio")
    expect(p.locator("#ae-libre")).to_be_visible()
    p.locator("#ae-t").fill("Repasar integrales")
    p.locator("#ae-ok").click()
    expect(p.locator("#ae-h")).to_be_focused()
    p.locator("#ae-h").fill("14:10")
    p.locator("#ae-fin").fill("14:55")
    p.locator("#ae-ok").click()
    estudio = p.locator(".ag-it").filter(has_text="Repasar integrales")
    expect(estudio).to_be_visible()
    p.evaluate("cdApi.agregar()")
    p.locator('[data-cda-k="estudio"]').click()
    expect(p.get_by_label("Tema (opcional)", exact=True)).to_have_value("")
    p.locator("#cda-h").fill("23:50")
    p.locator("#cda-fin").fill("00:15")
    p.locator("#cda-ok").click()
    expect(p.locator("#cda-ok")).to_be_hidden()
    assert p.evaluate("state.enfoque.agendaHoy.items.some(x=>x.t==='Estudio libre' && x.h==='23:50' && x.min===25)")
    p.locator("#ag-add").click()
    p.locator("#aa-nueva summary").first.click()
    p.locator("#at-n").fill("Entregar el informe de laboratorio de química")
    p.locator("#aa-crear").click()
    expect(p.locator("#at-h")).to_be_focused()
    assert p.evaluate("!state.tareas.items.some(x=>x.titulo.includes('laboratorio'))")
    p.locator("#at-h").fill("12:20")
    expect(p.locator("#at-fin")).to_have_value("12:45")
    p.locator("#at-fin").fill("12:20")
    p.locator("#aa-crear").click()
    expect(p.locator("#at-fin")).to_be_focused()
    p.locator("#at-fin").fill("13:05")
    p.locator("#aa-crear").click()
    fila = p.locator(".ag-it").filter(has_text="Entregar el informe")
    expect(fila).to_be_visible()
    expect(fila.locator(".ag-hora-fila")).to_be_hidden()
    fila.locator(".ag-intervalo-corto").click()
    numero = fila.locator(".ag-rk")
    assert numero.inner_text().isdigit() and numero.is_visible()
    expect(numero).to_have_attribute("aria-label", "Paso " + numero.inner_text())
    inicio = fila.get_by_label("Inicio de Entregar el informe de laboratorio de química")
    fin = fila.get_by_label("Fin de Entregar el informe de laboratorio de química")
    expect(inicio).to_have_value("12:20")
    expect(fin).to_have_value("13:05")
    inicio.fill("00:00")
    expect(fin).to_have_value("00:45")
    fin.fill("00:35")
    fila.get_by_role("button", name="Guardar", exact=True).click()
    p.reload()
    expect(fila).to_be_visible()
    assert p.evaluate("state.tareas.items.find(x=>x.titulo.includes('laboratorio')).hora==='00:00'")
    assert p.evaluate("state.enfoque.agendaHoy.items.find(x=>x.t.includes('laboratorio')).h==='00:00'")
    assert p.evaluate("state.tareas.items.find(x=>x.titulo.includes('laboratorio')).min===35")
    expect(estudio.locator("[name=inicio]")).to_have_value("14:10")
    expect(estudio.locator("[name=fin]")).to_have_value("14:55")
    p.locator('.ag-elegir-vista summary').click()
    p.locator('[data-agc-vista="cal"]').first.click()
    grafico = p.locator('.agc-x').filter(has_text="Estudio libre").first
    expect(grafico).to_contain_text("11:50 PM–12:15 AM (+1 día)")
    p.locator('[data-agc-vista="lista"]').first.click()
    for item in [fila, estudio]:
        item.scroll_into_view_if_needed()
        caja = item.bounding_box()
        assert caja["x"] >= 0 and caja["x"] + caja["width"] <= ancho + 1
    # Un paso guardado por versiones anteriores sigue disponible para asignarle hora.
    p.evaluate("""() => {
        const a = state.enfoque.agendaHoy;
        a.items.push({id:'anterior', tipo:'libre', ref:'', t:'Revisar el borrador',
                      h:'', min:15, alta:Date.now(), hecho:false});
        save();
    }""")
    p.reload()
    antiguo = p.locator('.ag-it[data-id="anterior"]')
    antiguo.locator(".ag-intervalo-corto").click()
    antiguo.locator("[name=inicio]").fill("11:45")
    antiguo.get_by_role("button", name="Guardar", exact=True).click()
    assert p.evaluate("state.enfoque.agendaHoy.items.find(x=>x.id==='anterior').h==='11:45'")

    campo = p.locator("#ag-hora-elegida")
    p.evaluate("qa.abrir()")
    p.locator("#qa-in").fill("Revisar el cuaderno hoy")
    p.locator("#qa-ok").click()
    expect(campo).to_be_visible()
    p.locator("#ag-confirmar-hora [data-close]").click()
    expect(p.locator("#qa-in")).to_have_value("Revisar el cuaderno hoy")
    p.locator("#qa-ok").click()
    campo.fill("17:05")
    p.locator("#ag-confirmar-hora [type=submit]").click()
    assert p.evaluate("state.enfoque.agendaHoy.items.some(x=>x.h==='17:05' && x.t.toLowerCase().includes('cuaderno'))")

    p.evaluate("cdApi.agregar()")
    p.locator('[data-cda-k="libre"]').click()
    p.locator("#cda-t").fill("Ordenar mis apuntes")
    p.locator("#cda-h").fill("")
    p.locator("#cda-ok").click()
    expect(p.locator("#cda-err")).to_contain_text("Elige una hora")
    p.locator("#cda-h").fill("16:30")
    p.locator("#cda-ok").click()
    assert p.evaluate("state.enfoque.agendaHoy.items.some(x=>x.h==='16:30' && x.t==='Ordenar mis apuntes')")
    p.reload()
    p.locator(".ag-menu summary").click()
    p.locator("#ag-reorganizar").click()
    plan_hora = p.locator('[data-tl]').filter(visible=True).first
    plan_hora.fill("")
    plan_hora.dispatch_event("change")
    p.locator("#op-ok").click()
    expect(campo).to_be_visible()
    campo.fill("18:25")
    p.locator("#ag-confirmar-hora [type=submit]").click()
    assert p.evaluate("state.enfoque.agendaHoy.items.some(x=>x.h==='18:25')")
    assert not errores, errores
    print(ancho, "creación, pasos, hora obligatoria, cancelación, edición y recarga", flush=True)
    p.close()


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which("chromium"))
        try:
            for ancho in [320, 390, 1280]:
                probar(browser, ancho)
        finally:
            browser.close()
