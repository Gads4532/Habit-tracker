"""Bloques de tiempo atrasados, cierres y correcciones sin alterar el día original."""
from pathlib import Path
from shutil import which
from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
URL = 'https://app.test/?v=bloques'


def comprobar(browser, ancho):
    p = browser.new_page(viewport={'width': ancho, 'height': 820}, timezone_id='America/Caracas',
                         is_mobile=ancho < 600, has_touch=ancho < 600, service_workers='block')
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.add_init_script("localStorage.setItem('habit-solo-local','1')")
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url == URL else r.fulfill(json={}))
    p.set_default_timeout(7000)
    p.clock.set_fixed_time('2026-09-10T12:15:25.123Z')
    p.goto(URL)
    p.evaluate("""() => {
        const crear = (t,fecha) => bt.crear({t,fecha,h:'10:00',min:35}).id;
        const ids = ['Primero','Terminado','Retirado','Sin abrir','Futuro'].map((t,i) =>
            crear(t, i===3?'2026-09-11':i===4?'2026-09-20':'2026-09-10'));
        bt.abrir(ids[1]);
    }""")
    p.locator('#bt-f-hecho').click()
    assert p.evaluate("bt.hoy().find(b=>b.t==='Terminado').registro?.hecho")
    p.locator('#bt-f-x').click()
    p.evaluate("bt.abrir(bt.hoy().find(b=>b.t==='Retirado').id)")
    p.locator('#bt-f-quitar').click()
    p.clock.set_fixed_time('2026-09-13T21:52:45.123Z')
    p.reload()
    foto = p.evaluate("JSON.stringify(state.enfoque.agendaHist)")
    historial = p.locator('#bt-hist-fecha')
    lista = p.locator('#bt-hist-lista')
    hecho = p.locator('#bt-f-recuperar')
    expect(p.locator('#bt-pendientes')).to_have_count(0)
    expect(historial).to_have_value('')
    expect(lista.locator('[data-bt-ver]')).to_have_count(0)
    expect(p.locator('#view-bloques')).not_to_contain_text('Primero')
    expect(p.locator('#view-bloques')).to_contain_text('Futuro')
    historial.select_option('2026-09-11')
    expect(lista).to_contain_text('Sin abrir')
    expect(lista).not_to_contain_text('Primero')
    historial.select_option('2026-09-10')
    expect(lista).not_to_contain_text('Sin abrir')
    expect(lista.locator('[data-bt-ver]').filter(has_text='Terminado')).to_contain_text('Completado')
    fila = lista.locator('[data-bt-ver]').filter(has_text='Primero')
    expect(fila).to_contain_text('Sin marcar')
    assert lista.evaluate("el=>el.scrollWidth <= el.clientWidth+1")
    lista.locator('[data-bt-ver]').filter(has_text='Retirado').click()
    expect(hecho).to_have_count(0)
    p.locator('#bt-f-x').click()
    fila.click()
    expect(hecho).to_contain_text('ese día')
    if ancho == 320:
        p.evaluate("""() => {
            window.escrituraLocal = Storage.prototype.setItem;
            Storage.prototype.setItem = () => { throw new DOMException('Cuota agotada', 'QuotaExceededError') };
        }""")
        p.locator('#bt-f-recuperar').click()
        assert not p.evaluate("bt.lista('2026-09-10')[0].registro?.hecho")
        p.evaluate("() => {Storage.prototype.setItem = window.escrituraLocal}")
    p.locator('#bt-f-recuperar').click()
    expect(p.locator('#bt-f-recuperar')).to_contain_text('Deshacer')
    expect(p.locator('#sheet-body')).to_contain_text('2026-09-13 · 17:52:45 UTC-04:00')
    assert p.evaluate("""() => {
        const b = bt.lista('2026-09-10')[0], r = b.registro;
        return r.hecho && r.d === '2026-09-10' && r.en === Date.now() && r.desfase === 240
            && b.fecha===r.d && state.enfoque.agendaHoy.items.every(i=>i.ref!==b.id);
    }""")
    p.reload()
    assert p.evaluate("JSON.stringify(state.enfoque.agendaHist)") == foto
    historial.select_option('2026-09-10')
    expect(fila).to_contain_text('Completado')
    assert p.evaluate("""() => state.registroActividad.filter(x=>x.tipo==='Bloque de tiempo' &&
        x.t==='Primero' && x.dia==='2026-09-10' && x.accion==='Anotado' && x.en===Date.now()).length""") == 1
    p.clock.set_fixed_time('2026-09-13T21:54:52.231Z')
    fila.click()
    p.locator('#bt-f-recuperar').click()
    assert p.evaluate("""() => {
        const r = bt.lista('2026-09-10')[0].registro;
        return !r.hecho && r.en===Date.now();
    }""")
    p.reload()
    historial.select_option('2026-09-10')
    expect(fila).to_contain_text('Sin marcar')
    assert p.evaluate("""() => {
        const e = state.enfoque, b = bt.lista('2026-09-10')[0];
        const otro = {...b, cambiado:Date.now()+1,t:'Nombre nuevo',registro:{...b.registro,hecho:true,en:b.registro.en-3}};
        const fusion = btFusionT([otro],[b],[])[0];
        if (fusion.registro.hecho || fusion.t!==otro.t) return false;
        e.vacaciones={act:null,hist:[{desde:'2026-09-11',hasta:'2026-09-11'}]};
        const fila=e.agendaHist[b.fecha].find(x=>x.ref===b.id);
        const vivo=e.bloquesT.find(x=>x.id===b.id);
        state.tareas.items.push({id:'hija',titulo:'Hacer',hecha:false});
        vivo.items=[{tipo:'tarea',ref:'hija',t:'Hacer'}];
        e.agendaHist[b.fecha].push({tipo:'tarea',ref:'hija',t:'Hacer'});
        save();
        return !!fila;
    }""")
    # El bloque se puede anotar en su día aunque una de sus tareas también
    # tenga fila en Agenda. Anotarlo no altera el estado propio de la tarea.
    p.reload()
    historial.select_option('2026-09-11')
    lista.locator('[data-bt-ver]').filter(has_text='Sin abrir').click()
    expect(hecho).to_have_count(0)
    p.locator('#bt-f-x').click()
    historial.select_option('2026-09-10')
    fila.click()
    hecho.click()
    assert p.evaluate("state.tareas.items.find(x=>x.id==='hija').hecha===false")
    p.locator('#bt-f-x').click()
    expect(historial).to_have_value('2026-09-10')
    expect(fila).to_contain_text('Completado')
    fila.click()
    hecho.click()
    # Tras más de dos meses se puede seguir consultando y corrigiendo en su día.
    p.clock.set_fixed_time('2026-12-03T11:04:59.732Z')
    p.reload()
    expect(historial).to_have_value('')
    historial.select_option('2026-09-10')
    fila.click()
    hecho.click()
    p.reload()
    assert p.evaluate("""() => bt.lista('2026-09-10').find(b=>b.t==='Primero')?.registro.hecho""")
    historial.select_option('2026-09-10')
    expect(fila).to_contain_text('Completado')
    expect(lista).not_to_contain_text('Retirado')
    assert not errores, errores
    print(ancho, 'bloques por fecha, hora precisa, corrección, fusión y exclusiones', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which('chromium'))
        try:
            for ancho in [320, 390, 1280]:
                comprobar(browser, ancho)
        finally:
            browser.close()
