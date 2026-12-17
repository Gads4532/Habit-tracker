"""Una propuesta editada conserva cada intervalo en su fecha, incluso al pasar medianoche."""
from pathlib import Path
from shutil import which

from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / "index.html").read_bytes()
URL = "https://app.test/?v=agenda"
LUNES = "2026-12-14"


def comprobar(browser):
    p = browser.new_page(viewport={"width": 390, "height": 844}, service_workers="block",
                         timezone_id="America/Caracas")
    p.route("**/*", lambda r: r.fulfill(body=HTML, content_type="text/html")
            if r.request.url == URL else r.fulfill(json={}))
    errores = []
    p.on("pageerror", lambda e: errores.append(str(e)))
    p.clock.set_fixed_time("2026-12-13T14:00:00Z")
    p.goto(URL)
    p.evaluate("""d => {
        const e = state.enfoque;
        const hab = (id,h,despues='') => ({id,nombre:id,modo:'check',meta:1,horas:[h],
          duracionesHora:{[h]:25},dias:[0,1,2,3,4,5,6],despues,creado:'2026-12-01',beneficios:[],contras:[]});
        state.habits = [hab('Desayunar','08:00'),hab('Leer','08:25','Desayunar')];
        const tarea = (id,fecha,repite='') => ({id,titulo:id,fecha,repite,hora:'09:00',min:20,lista:'inbox',hecha:false});
        state.tareas.items = [tarea('Diaria',today(),'dia'),tarea('Puntual',d),tarea('Atrasada',today())];
        e.estudio = estNorm({rutas:[{id:'pintura',nombre:'Dibujo',fecha:'2026-12-19',
          plan:[{id:'clase',t:'Clase',d:today(),h:'15:45',min:30}],
          turnos:{[d]:{horas:['14:00']},'2026-12-15':{horas:['15:00']}}}]});
        e.agendaPlan = e.agendaPlanes[d] = {fecha:d,organizado:Date.now(),items:[
          {id:'r',tipo:'tarea',ref:'Diaria',t:'Diaria',h:'09:00',min:20},
          {id:'t',tipo:'tarea',ref:'Atrasada',t:'Atrasada',h:'09:00',min:20},
          {id:'i',tipo:'ini',ref:'ideas',t:'Escribir',h:'16:00',min:30},
        ],ini:{ideas:{t:'Escribir',h:'16:00',min:30}}};
        save();
    }""", LUNES)
    p.reload()
    p.locator("#ag-detalles").click()
    semana = p.locator('[aria-controls="ag-util-semana"][aria-expanded="false"]')
    if semana.is_visible():
        semana.click()
    p.locator("#as-manana").click()
    revision = p.locator("#ac-revisar")
    objetivos = {}
    for i, (texto, ref) in enumerate([("Leer", "Leer"), ("Diaria", "Diaria"), ("Puntual", "Puntual"),
                                      ("Atrasada", "Atrasada"), ("Dibujo", "clase"), ("Escribir", "ideas")]):
        fila = revision.locator(".ag-horario-fila").filter(has_text=texto)
        inicio = f"{10+i}:15"
        fila.locator("[data-ac-inicio]").fill(inicio)
        fila.locator("[data-ac-fin]").fill(f"{10+i}:{45+i}")
        objetivos[ref] = [inicio, 30+i]
    revision.locator("#ac-confirmar").click()
    expect(revision).to_be_hidden()
    p.reload()
    assert p.evaluate("d => !cdApi.armar(d).hijo.some(x => x[0] === 'cdh:Leer')", LUNES)
    fuentes = p.evaluate("state.tareas.items.map(x => [x.id,x.hora,x.min])")
    assert fuentes == [["Diaria", "09:00", 20], ["Puntual", "12:15", 32], ["Atrasada", "09:00", 20]], fuentes

    def comprobar_filas(filas):
        assert sorted([ref, h, m] for ref, h, m in filas if ref in objetivos) == sorted(
            [ref, *intervalo] for ref, intervalo in objetivos.items()), filas

    comprobar_filas(p.evaluate("d => agm.filas(d).map(x => [x.ref,x.h,x.min])", LUNES))
    # Al completar la de hoy se genera la copia de mañana. Su horario ya estaba confirmado.
    p.evaluate("completeTask(state.tareas.items.find(x => x.id === 'Diaria')); save()")
    assert p.evaluate("d => agm.filas(d).filter(x=>x.t==='Diaria').map(x=>[x.h,x.min])", LUNES) == [["11:15", 31]]
    assert p.evaluate("d => cdApi.armar(d).E.filter(x=>x.t==='Diaria').length", LUNES) == 1
    p.clock.set_fixed_time(LUNES + "T04:01:00Z")
    p.reload()
    comprobar_filas(p.evaluate("""() => {
        const hija = state.tareas.items.find(x => x.origen === 'Diaria');
        return state.enfoque.agendaHoy.items.map(x => [x.ref === hija.id ? hija.origen : x.ref, x.h, x.min]);
    }"""))
    assert p.evaluate("est.bloquesDe(today()).map(b => [b.h,b.min])") == [["14:15", 34]]
    p.clock.set_fixed_time("2026-12-15T04:01:00Z")
    p.reload()
    assert p.evaluate("est.bloquesDe(today()).map(b => [b.h,b.min])") == [["15:00", 30]]
    assert p.evaluate("state.enfoque.agendaHoy.items.some(x => x.ref === 'Leer' && x.h === '08:25' && x.min === 25)")
    assert not errores, errores
    print("Horarios de hábitos, tareas, estudio e iniciativas verificados en tres días consecutivos.")
    p.close()


if __name__ == "__main__":
    with sync_playwright() as pw:
        with pw.chromium.launch(executable_path=which("chromium")) as browser:
            comprobar(browser)
