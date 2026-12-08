"""Prueba gestos de dedo y ratón en una rutina creada con una versión anterior."""
from pathlib import Path
from shutil import which
from playwright.sync_api import expect, sync_playwright

HTML = (Path(__file__).resolve().parents[1] / "index.html").read_text()
URL = "https://app.test/?v=hoy"


def probar(browser, ancho):
    ctx = browser.new_context(viewport={"width": ancho, "height": 844}, has_touch=ancho < 600,
                              timezone_id="America/Caracas", service_workers="block")
    p = ctx.new_page()
    errores = []
    p.on("pageerror", lambda e: errores.append(str(e)))
    p.on("console", lambda m: errores.append(m.text) if m.text.startswith("Arrastre ") else None)
    p.route("**/*", lambda r: r.fulfill(body=HTML, content_type="text/html") if r.request.url == URL else r.abort())
    p.clock.set_fixed_time("2026-12-04T15:00:00Z")
    p.goto(URL)
    p.evaluate("""() => {
      const todos = [0,1,2,3,4,5,6];
      state.habits = [
        {id:'r',rutina:true,nombre:'Mi mañana'},
        ...['Lectura','Estirar','Mi paseo'].map((nombre,i) => ({id:'p'+i, padre:'r', nombre,
          modo:i===0?'tiempo':'check', meta:i===0?10:1, lugar:i===0?'el sofá':'',
          dias:i===1?[0]:todos, horas:[], creado:'2026-11-01', beneficios:[], contras:[],
          ...(i===2?{accionNombre:'',despues:'p0'}:{})}))
      ]; state.log={p0:{'2026-12-03':'full'}}; nocheGuardarLocal(false);
    }""")
    p.reload()
    def abrir():
        p.locator('#list .title[data-id=r]').click()
    abrir()
    filas = p.locator('#list [data-hvr=r]')
    def ids():
        return filas.evaluate_all("rows=>rows.map(r=>r.dataset.hv)")
    assert ids() == ["p0","p1","p2"]
    expect(filas.first.locator(".name")).to_have_text("Leer 10 minutos")
    expect(filas.last.locator(".name")).to_have_text("Mi paseo")
    p.locator('[data-hv=p0] [data-act=edit]').click()
    p.get_by_role("button", name="Añadir señal", exact=True).click()
    campo = p.locator('[name=despuesDe]')
    expect(campo).to_be_focused()
    campo.fill("Después del café")
    p.locator("#form button[type=submit]").click()
    expect(filas.first.locator(".name")).to_contain_text("Leer 10 minutos")
    assert p.evaluate("() => {const h=state.habits.find(h=>h.id==='p0'); return [h.nombre,h.lugar,h.despuesDe]}") == ["Leer 10 minutos","el sofá","Después del café"]
    p.locator('[data-hv=p1] [data-act=edit]').click()
    p.get_by_role("button", name="Añadir cantidad", exact=True).click()
    cantidad = p.get_by_label("Cantidad y unidad", exact=True)
    expect(cantidad).to_be_focused()
    cantidad.fill("3 veces")
    expect(p.locator("#hb-nombre-vista")).to_contain_text("Estirar 3 veces")
    p.locator("#form button[type=submit]").click()
    expect(filas.nth(1)).to_contain_text("Estirar 3 veces")
    asa = filas.last.locator(".hb-paso-num")
    asa.evaluate("el=>el.scrollIntoView({block:'center'})")
    origen = asa.bounding_box()
    destino = filas.first.locator(".hb-paso-num").bounding_box()
    x, y = origen["x"]+15, origen["y"]+20
    fin = destino["y"]+6
    assert 0 < fin < y < 844, (fin,y)
    if ancho < 600:
        sesion = ctx.new_cdp_session(p)
        def dedo(tipo, cy):
            sesion.send("Input.dispatchTouchEvent", {"type":tipo,"touchPoints":[] if cy is None else [{"x":x,"y":cy}]})
        dedo("touchStart", y)
        for i in range(1,13):
            dedo("touchMove", y+(fin-y)*i/12)
        dedo("touchEnd", None)
    else:
        p.mouse.move(x, y); p.mouse.down(); p.mouse.move(x, fin, steps=12); p.mouse.up()
    assert ids() == ["p2","p0","p1"], (ids(),errores)
    assert p.evaluate("cadena.pasos('rutina:r').map(x=>x.ref)") == ["p2","p0"]
    assert [b.inner_text().split('⠿')[0].strip() for b in filas.locator(".hb-paso-num").all()] == ["1","2","3"]
    p.reload(); abrir()
    assert ids() == ["p2","p0","p1"]
    assert p.evaluate("state.log.p0['2026-12-03']") == "full"
    filas.last.locator(".hb-paso-num").press("ArrowUp")
    assert ids() == ["p2","p1","p0"]
    assert not errores, errores
    print(ancho, "nombres anteriores, edición, arrastre, ejecución, teclado y recarga", flush=True)
    ctx.close()


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which("chromium"))
        for ancho in [320,390,1280]:
            probar(browser, ancho)
        browser.close()
