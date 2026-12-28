"""Café diario. Cantidad, hora inclusiva, edición y sincronización con perfiles sintéticos."""
from pathlib import Path
from shutil import which

from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / "index.html").read_bytes()
URL = "https://app.test/?v=consistencia"


def probar(browser, ancho):
    p = browser.new_page(viewport={"width": ancho, "height": 844}, service_workers="block",
                         timezone_id="America/Caracas", is_mobile=ancho < 600, has_touch=ancho < 600)
    errores = []
    p.on("pageerror", lambda e: errores.append(e.stack))
    p.route("**/*", lambda r: r.fulfill(body=HTML, content_type="text/html")
            if r.request.url == URL else r.fulfill(json={}))
    p.set_default_timeout(12000)
    p.add_init_script("localStorage.setItem('habit-solo-local','1')")
    p.clock.set_fixed_time("2026-12-27T04:30:00-04:00")
    p.goto(URL)
    q, js = p.locator, p.evaluate
    q("#cs-add").click()
    q("[data-cs-pl]").filter(has_text="Máximo 1 café al día hasta las 12:00 PM").click()
    expect(q("#cs-n")).to_have_value("1")
    expect(q("#cs-h")).to_have_value("12:00")
    expect(q('[data-cs-cbh="hasta"]')).to_have_attribute("aria-pressed", "true")
    expect(q('[data-cs-dia][aria-pressed="true"]')).to_have_count(7)
    q("#cs-ok").click()
    p.reload()
    tarjeta = q("#cons [data-cs-card]")
    expect(tarjeta).to_have_count(1)
    expect(tarjeta.locator(".cs-cbh")).to_contain_text("Hasta las 12:00 PM")
    cafe = js("cs.lista()[0]")
    assert cafe["creado"] == "2026-12-27" and cafe["categoria"] == "alimentacion"
    assert cafe["comb"] == {"tipo": "antes", "hora": "12:00", "inclusiva": True}
    assert js("cs.regla(cs.lista()[0])") == "Como máximo 1 café al día, hasta las 12:00 PM"
    assert js("""() => {
      const c=cs.lista()[0], ok=csApi.cbOk;
      return ok(c,'',null)===null && ok(c,0,null)===true && ok(c,1,null)===null &&
        ok(c,1,true)===true && ok(c,1,false)===false && ok(c,2,true)===false &&
        ok(c,2,null)===false && ok({...c,tipo:'min'},0,null)===null &&
        ok({...c,comb:{tipo:'despues',hora:'09:00'}},0,null)===null;
    }""")

    def verificar(cantidad, hora, cumplida):
        r = js("state.enfoque.consLog[today()][cs.lista()[0].id]")
        assert (r["v"], r["h"], r["okc"]) == (cantidad, hora, cumplida), r
        assert js("cs.n7(cs.lista()[0].id)") == int(cumplida is True)

    # Tocar «Registrar 0» es una decisión explícita. Sin tocar nada el día queda pendiente.
    assert not js("state.enfoque.consLog[today()]?.[cs.lista()[0].id]")
    js("cs.herramienta('consistencia_marcar',{meta:cs.lista()[0].id,a_tiempo:'si'})")
    verificar("", True, None)
    tarjeta.locator("[data-cs-cero]").click()
    verificar(0, None, True)
    expect(tarjeta.locator(".cs-cbh")).to_have_count(0)
    tarjeta.locator('[data-cs-paso="1"]').click()
    verificar(1, None, None)
    tarjeta.locator("[data-cs-hh=si]").click()
    verificar(1, True, True)
    tarjeta.locator("[data-cs-hh=no]").click()
    verificar(1, False, False)
    tarjeta.locator("[data-cs-cero]").click()
    verificar(0, None, True)
    js("csdpOpc.tocar(cs.lista()[0].id,today())")
    expect(q(".cd-cbh")).not_to_be_visible()
    q("#cd-mas").click()
    q("[data-cd-h=si]").click()
    q("#cd-mas").click()
    expect(q(".cd-cbh")).not_to_be_visible()
    q("#cd-ok").click()
    verificar(2, True, False)
    p.reload()
    verificar(2, True, False)

    # Una edición en un cliente anterior no puede borrar «Hasta», ni cambiar los días pasados.
    assert js("""() => {
      const c=cs.lista()[0], semana=[0,1,2,3,4], todos=c.dias;
      const vieja={...c,n:2,dias:semana,creado:'2026-12-01',cambiado:10,
        comb:{tipo:'antes',hora:'12:00'}};
      const actual={...c,creado:vieja.creado,cambiado:20,diasHist:{
        '2026-12-01':{dias:semana,en:10},[today()]:{dias:todos,en:20}}};
      const anterior={...vieja,n:1,cambiado:30};
      const estricto={...actual,cambiado:40,comb:{...actual.comb,inclusiva:false}};
      const fusion=(a,b)=>consNorm(consFusion([a],[b],[]))[0];
      const prev={'2026-12-25':{[c.id]:{v:2,h:true,ok:true,okc:true,en:2}}};
      const log=consLogNorm(consLogFusion(prev,state.enfoque.consLog,[]));
      const combinado=fusion(actual,anterior);
      return fusion(vieja,actual).n===1 && combinado.comb.inclusiva &&
        fusion(anterior,actual).comb.inclusiva && !fusion(estricto,actual).comb.inclusiva &&
        consDiasEn(combinado,'2026-12-26').length===5 && consDiasEn(combinado,today()).length===7 &&
        log['2026-12-25'][c.id].okc===true && log[today()][c.id].okc===false;
    }""")
    assert not errores, errores
    print(ancho, "café diario, cantidad y hora, fin de semana, recarga y fusión")
    p.close()


if __name__ == "__main__":
    with sync_playwright() as pw, pw.chromium.launch(executable_path=which("chromium")) as b:
        for ancho in [320, 1280]:
            probar(b, ancho)
