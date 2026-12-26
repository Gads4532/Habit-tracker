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
    assert p.evaluate('btAcumulados().map(a=>a.titulo)') == ['Primero', 'Sin abrir']
    foto = p.evaluate("JSON.stringify(state.enfoque.agendaHist)")
    expect(p.locator('#bt-pendientes')).to_contain_text('Primero')
    p.evaluate("""document.querySelector('.tabs .tab[data-view="agenda"]').click()""")
    p.locator('#view-agenda [data-acum-abrir]').click()
    fila = p.locator('#sheet-body [data-acum-fila]').filter(has_text='Primero')
    expect(fila).to_have_count(1)
    fila.locator('[data-acum-ver]').click()
    if ancho == 320:
        p.evaluate("""() => {
            window.escrituraLocal = Storage.prototype.setItem;
            Storage.prototype.setItem = () => { throw new DOMException('Cuota agotada', 'QuotaExceededError') };
        }""")
        p.locator('#bt-f-recuperar').click()
        assert p.evaluate("btAcumulados().length") == 2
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
    assert p.evaluate('btAcumulados().map(a=>a.titulo)') == ['Sin abrir']
    assert p.evaluate("""() => state.registroActividad.filter(x=>x.tipo==='Bloque de tiempo' &&
        x.t==='Primero' && x.dia==='2026-09-10' && x.accion==='Anotado' && x.en===Date.now()).length""") == 1
    p.clock.set_fixed_time('2026-09-13T21:54:52.231Z')
    p.evaluate("bt.abrir(bt.lista('2026-09-10')[0].id)")
    p.locator('#bt-f-recuperar').click()
    assert p.evaluate("""() => {
        const r = bt.lista('2026-09-10')[0].registro;
        return !r.hecho && r.en===Date.now();
    }""")
    p.reload()
    assert p.evaluate('btAcumulados().length') == 2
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
        if (btAcumulados().length!==1) return false;
        e.agendaHist[b.fecha].push({tipo:'tarea',ref:'hija',t:'Hacer'});
        const ok = !!fila && !btAcumulados().length;
        e.agendaHist[b.fecha].pop();
        vivo.items=[];
        state.tareas.items.pop();
        save();
        return ok;
    }""")
    # Un bloque pendiente conserva su identidad al envejecer y un cierre tardío
    # sigue disponible para correcciones aunque hayan pasado dos meses.
    p.clock.set_fixed_time('2026-12-03T11:04:59.732Z')
    p.reload()
    p.evaluate("btAcumulados().find(x=>x.titulo==='Primero').abrir()")
    p.locator('#bt-f-recuperar').click()
    p.reload()
    assert p.evaluate("""() => bt.lista('2026-09-10').find(b=>b.t==='Primero')?.registro.hecho""")
    assert not p.evaluate("btAcumulados().some(x=>x.titulo==='Primero'||x.titulo==='Retirado')")
    assert not errores, errores
    print(ancho, 'bloques acumulados, hora precisa, corrección, fusión y exclusiones', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which('chromium'))
        try:
            for ancho in [320, 390, 1280]:
                comprobar(browser, ancho)
        finally:
            browser.close()
