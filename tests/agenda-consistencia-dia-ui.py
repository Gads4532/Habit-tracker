"""Agenda permite desplegar las metas del día y guarda en la fecha elegida."""
from pathlib import Path
from shutil import which

from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / "index.html").read_bytes()
URL = "https://app.test/?v=agenda"


def probar(browser, ancho):
    movil = ancho < 600
    p = browser.new_page(viewport={"width": ancho, "height": 844}, service_workers="block",
                         timezone_id="America/Caracas", is_mobile=movil, has_touch=movil)
    errores = []
    p.on("pageerror", lambda e: errores.append(e.stack))
    p.route("**/*", lambda r: r.fulfill(body=HTML, content_type="text/html")
            if r.request.url == URL else r.fulfill(json={}))
    p.set_default_timeout(10000)
    p.add_init_script("localStorage.setItem('habit-solo-local','1')")
    p.clock.set_fixed_time("2026-12-30T10:00:00-04:00")
    p.goto(URL)
    p.evaluate("""() => {
      const base = {tipo:'si', creado:'2026-12-01', dias:[0,1,2,3,4,5,6], cambiado:Date.now()};
      const metas = [
        {id:'a',t:'Lectura',orden:2},
        {id:'b',t:'Máximo 1 café al día hasta las 12:00 PM',tipo:'max',n:1,unidad:'cafés',
          comb:{tipo:'antes',hora:'12:00',inclusiva:true},orden:1},
        {id:'c',t:'Al menos diez minutos de reflexión sobre lo aprendido a lo largo del día',orden:3},
        {id:'d',t:'Miércoles', dias:[2],orden:4},
        {id:'e',t:'Desde hoy',creado:today(),orden:5},
        {id:'f',t:'Martes, ahora jueves',dias:[3],orden:6,diasHist:{
            '2026-12-01':{dias:[1],en:1},[today()]:{dias:[3],en:2}}},
        {id:'g',t:'Archivada',archivada:true,orden:7}
      ];
      state.enfoque.consistencias = metas.map(m => ({...base,...m}));
      state.habits = [{id:'noche',nombre:'Rutina nocturna',rutina:true},
        ...['Journaling','Leer'].map((nombre,i)=>({
          id:'paso'+i,nombre,padre:'noche',orden:i,modo:'check',meta:1,dias:base.dias,
          horas:i===0?['21:30']:[],creado:base.creado
        }))];
      state.enfoque.metas = mtNorm([{id:'estudios',t:'Preparar el examen',inicio:base.creado,
        modo:'etapas',proposito:{area:2,horizonte:'corto'},fecha:'2026-12-31',
        etapas:[{id:'uno',t:'Resolver la guía',fecha:today(),orden:0},
                {id:'dos',t:'Corregir los errores',fecha:'2026-12-31',orden:1}]}]);
      save();
    }""")
    p.reload()
    q = p.locator
    panel = q("#ag-cs-hoy")
    botones = panel.locator("[data-cs-hoy-anotar]")
    detalles = q("#ag-detalles")
    acceso = q(".ag-ver-metas")

    def tocar(control):
        control.tap() if movil else control.click()

    def desplegar(cuenta):
        expect(acceso).to_be_visible()
        expect(acceso).to_have_attribute("aria-controls", "ag-cs-hoy")
        expect(acceso).to_have_attribute("aria-expanded", "false")
        expect(acceso).to_contain_text(cuenta)
        expect(panel).to_be_hidden()
        tocar(acceso)
        expect(acceso).to_have_attribute("aria-expanded", "true")

    def comprobar(dia, n):
        expect(panel).to_be_visible()
        expect(panel).to_have_attribute("data-cs-agenda-dia", "2026-12-" + str(dia))
        expect(panel.locator(".ag-cs-fila:visible")).to_have_count(n)
        expect(panel).not_to_contain_text("Archivada")
        horario = q(".ag-lista" if dia == 30 else ".agd-rows").last
        caja = horario.bounding_box()
        assert caja and panel.bounding_box()['y'] >= caja['y'] + caja['height'] - 1, dia
        assert panel.evaluate("""el => el.scrollWidth <= el.clientWidth + 1 &&
          [...el.querySelectorAll('button')].every(b => b.getBoundingClientRect().height >= 44)""")

    def ir(dia):
        tocar(q(f'[data-agd-fecha="2026-12-{dia}"]'))

    expect(detalles).to_have_attribute("aria-expanded", "false")
    expect(acceso).to_be_in_viewport()
    desplegar("0/5")
    comprobar(30, 5)
    expect(panel.get_by_role("heading", name="Metas de consistencia")).to_be_in_viewport()
    assert panel.evaluate("e => e.previousElementSibling.matches('.ag-atajos-dia')")
    assert q('.ag-enlaces-dia').evaluate('''e => e.compareDocumentPosition(
        e.getRootNode().querySelector('#ag-tablero-hoy')) & Node.DOCUMENT_POSITION_PRECEDING''')
    rutina = q('#ag-tablero-hoy [data-rut="noche"]')
    abrir = rutina.locator('.t[data-exp]')
    pasos = rutina.locator('.ag-sub')
    def comprobar_cerrada():
        expect(abrir).to_have_attribute('aria-expanded', 'false')
        expect(pasos).to_have_count(0)
        expect(rutina).not_to_contain_text('Journaling')
        expect(rutina).not_to_contain_text('Leer')

    comprobar_cerrada()
    tocar(abrir)
    expect(abrir).to_have_attribute('aria-expanded', 'true')
    expect(pasos).to_have_count(2)
    for i, nombre in enumerate(['Journaling', 'Leer'], 1):
        paso = pasos.nth(i-1)
        expect(paso.locator('.hb-nombre')).to_contain_text(nombre)
        numero = paso.locator('.hb-paso-num')
        expect(numero).to_be_visible()
        assert numero.inner_text().split('⠿')[0].strip() == str(i)
        assert paso.evaluate("""el => {
          const n = el.querySelector('.hb-paso-num').getBoundingClientRect();
          const c = el.querySelector('.ag-box').getBoundingClientRect();
          return el.scrollWidth <= el.clientWidth+1 && n.right <= c.left+1 &&
            Math.abs((n.top+n.bottom)-(c.top+c.bottom)) < 2;
        }""")
    tocar(pasos.first.locator('.ag-box'))
    expect(pasos.first.locator('.ag-box')).to_have_attribute('aria-pressed', 'true')
    expect(pasos.first.locator('.hb-paso-num')).to_be_visible()
    tocar(rutina.locator('.ag-rut-box'))
    comprobar_cerrada()
    plazos = q('.ag-plazos [data-ag-meta="estudios"]')
    expect(plazos).to_have_count(1)
    expect(plazos).to_contain_text('Resolver la guía')
    tocar(plazos)
    expect(q('#sheet-body')).to_contain_text('Preparar el examen')
    p.keyboard.press('Escape')
    expect(botones.first).to_contain_text("Máximo 1 café")
    expect(botones.last).to_contain_text("Desde hoy")
    tocar(detalles)
    comprobar(30, 5)
    p.reload()
    expect(detalles).to_have_attribute("aria-expanded", "true")
    desplegar("0/5")
    comprobar(30, 5)
    tocar(acceso)
    expect(panel).to_be_hidden()
    tocar(detalles)
    desplegar("0/5")
    comprobar(30, 5)
    tocar(botones.first)
    q("#cd-mas").click()
    q("#cd-ok").click()
    expect(botones.first).to_contain_text("Falta hora")
    tocar(botones.first)
    q("[data-cd-h=si]").click()
    q("#cd-ok").click()
    expect(panel.locator("header strong")).to_have_text("1/5")
    ir(31)
    comprobar(31, 5)
    expect(plazos).to_have_count(1)
    expect(plazos).to_contain_text('Corregir los errores')
    expect(panel).to_contain_text("Martes, ahora jueves")
    expect(panel).not_to_contain_text("Miércoles")
    expect(panel.locator("button")).to_have_count(0)
    ir(29)
    comprobar(29, 4)
    expect(panel).not_to_contain_text("Desde hoy")
    tocar(botones.last)
    tocar(q("#cd-si"))
    expect(panel.locator("header strong")).to_have_text("1/4")
    assert p.evaluate("state.enfoque.consLog['2026-12-29'].f.ok && !state.enfoque.consLog[today()].f")
    ir(28)
    tocar(q('.agd-nav [data-agd="-1"]'))
    ir(24)
    comprobar(24, 3)
    expect(botones).to_have_count(3)
    ir(23)
    comprobar(23, 4)
    expect(panel.locator("button")).to_have_count(0)
    tocar(q('.agd-nav [data-agd="0"]'))
    desplegar("1/5")
    comprobar(30, 5)
    expect(panel.locator("header strong")).to_have_text("1/5")
    assert not errores, errores
    print(ancho, "metas por día, vistas, café e historial", flush=True)
    p.close()


if __name__ == "__main__":
    with sync_playwright() as pw, pw.chromium.launch(executable_path=which("chromium")) as browser:
        for ancho in [320, 1280]:
            probar(browser, ancho)
