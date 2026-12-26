"""Agenda y auditoría con el reloj de Caracas, datos locales y sin red."""
from pathlib import Path
from shutil import which
from playwright.sync_api import expect, sync_playwright

HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
APP = 'https://app.test/?v=agenda'


def probar(browser, ancho):
    p = browser.new_page(viewport={'width': ancho, 'height': 820}, has_touch=True,
                         is_mobile=ancho<600, timezone_id='America/Caracas', service_workers='block')
    p.set_default_timeout(6000)
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url == APP else r.fulfill(json={}))
    p.add_init_script("localStorage.setItem('habit-solo-local','1')")
    p.clock.set_fixed_time('2026-12-11T14:15:07.345Z')
    p.goto(APP)
    p.evaluate("""() => {
      Object.assign(state.enfoque.agendaHoy, {
        fecha:today(), organizado:Date.now(), ocultos:['sueno:bajar'], completa:false,
        items:[
          {id:'lectura', tipo:'libre', t:'Lectura', h:'09:40', min:20, hecho:false},
          {id:'repaso', tipo:'libre', t:'Repaso', h:'10:05', min:35, hecho:false},
          {id:'viejo', tipo:'libre', t:'Terminado', h:'08:05', min:35, hecho:true}
        ]
      });
      save(); renderAll();
    }""")
    el = p.locator
    abrir = el('#view-agenda [data-acum-abrir]')
    expect(abrir).to_be_visible()
    expect(abrir).to_contain_text('1')
    abrir.tap()
    hoja = el('#sheet-body')
    expect(hoja.locator('[data-acum-fila]')).to_have_count(1)
    expect(hoja).to_contain_text('Lectura')
    el('#sheet-body [data-seg-cerrar]').tap()
    p.clock.set_fixed_time('2026-12-12T14:20:53.500Z')
    p.reload()
    abrir.tap()
    expect(hoja.locator('[data-acum-fila]')).to_have_count(2)
    expect(hoja).not_to_contain_text('Terminado')
    assert hoja.evaluate("el=>el.scrollWidth <= el.clientWidth+1")
    fila=hoja.locator('[data-acum-fila]').filter(has_text='Lectura')
    fila.locator('[data-acum-hecho]').tap()
    expect(fila).to_have_count(0)
    assert not p.evaluate("state.enfoque.agendaHist['2026-12-11'].find(x=>x.t==='Lectura').hecho")
    p.reload()
    abrir.tap()
    expect(hoja.locator('[data-acum-fila]')).to_have_count(1)
    hoja.locator('[data-reg-abrir]').tap()
    expect(hoja).to_contain_text('10:20:53')
    expect(hoja).to_contain_text('2026-12-11')
    el('#reg-buscar').fill('lectura')
    expect(hoja).not_to_contain_text('Repaso')
    hoja.locator('[data-acum-reabrir]').tap()
    p.reload()
    abrir.tap()
    expect(hoja.locator('[data-acum-fila]')).to_have_count(2)
    if ancho==320:
        # Planes vencidos con la app cerrada. Dos ocurrencias con el mismo nombre
        # se conservan; pausas, traslados y vacaciones no generan nuevas deudas.
        el('#sheet-body [data-seg-cerrar]').tap()
        p.evaluate("""() => {
          const e=state.enfoque;
          const libre=(id,op={})=>({id,tipo:'libre',t:'Seminario',h:'08:15',min:20,...op});
          e.agendaHist['2026-09-10']=[libre('uno'),libre('dos'),libre('anulado',{oc:1}),
            libre('reprogramado',{mov:'2026-12-15'}),libre('finalizado',{hecho:true})];
          for (const d of ['2026-12-08','2026-12-09']) e.agendaPlanes[d]={fecha:d,organizado:Date.now(),
            items:[libre('plan'+d,{t:'Bloque protegido',tipo:'prio',ref:'objetivo',foco:true})]};
          e.vacaciones={hist:[{desde:'2026-12-08',hasta:'2026-12-08',vuelta:'2026-12-09',t:Date.now()-1e7}],u:Date.now()};
          save();
        }""")
        p.reload()
        abrir.tap()
        expect(hoja.locator('[data-acum-fila]').filter(has_text='Seminario')).to_have_count(2)
        expect(hoja.locator('[data-acum-fila]').filter(has_text='Bloque protegido')).to_have_count(1)
        copia=p.evaluate("JSON.stringify(state)")
        hoja.locator('[data-acum-fila]').filter(has_text='Seminario').first.locator('[data-acum-hecho]').tap()
        expect(hoja.locator('[data-acum-fila]').filter(has_text='Seminario')).to_have_count(1)
        p.reload()
        abrir.tap()
        expect(hoja.locator('[data-acum-fila]').filter(has_text='Seminario')).to_have_count(1)
        # Combinación de dispositivos que registraron acciones simultáneas.
        assert p.evaluate("""copia=>{
          const viejo=JSON.parse(copia), local=JSON.parse(JSON.stringify(state)), n=local.registroActividad.length;
          viejo.registroActividad.push({id:'otro',en:Date.now(),tipo:'Diario',accion:'Anotado',t:'En otro móvil',z:-120});
          const a=mergeStates(local,viejo), b=mergeStates(viejo,local);
          return [a,b,mergeStates(a,b)].every(r=>r.registroActividad.length===n+1 &&
            r.registroActividad.filter(x=>x.id==='otro').length===1 &&
            Object.values(r.enfoque.recuperaciones).filter(x=>x.estado==='hecho').length===1);
        }""",copia)
        el('#sheet-body [data-seg-cerrar]').tap()
        p.clock.set_fixed_time('2026-12-12T14:45:06.112Z')
        assert p.evaluate("""()=>{
          state.enfoque.diario.push({id:'nota',d:'2026-12-09',txt:'texto privado'});
          save(); save();
          state.enfoque.diario.at(-1).txt+=' corregido';
          save();
          const eventos=state.registroActividad.filter(x=>x.tipo==='Diario');
          return eventos.length===2 && eventos[1].accion==='Corregido' &&
            eventos.every(x=>x.dia==='2026-12-09' && x.en===Date.now() && x.z===240) &&
            !JSON.stringify(eventos).includes('texto privado') &&
            regHoraTexto(Date.now(),-120)==='2026-12-12 · 16:45:06 UTC+02:00';
        }""")
        # Mover no copia el pendiente a cada cambio de día.
        abrir.tap()
        fila=hoja.locator('[data-acum-fila]').filter(has_text='Repaso')
        fila.locator('[data-acum-mover]').tap()
        p.reload()
        abrir.tap()
        expect(hoja.locator('[data-acum-fila]').filter(has_text='Repaso')).to_have_count(0)
        assert p.evaluate("state.enfoque.agendaHoy.items.filter(x=>x.t==='Repaso').length")==1
    assert not errores, errores
    print(ancho, 'Acumulación, hora, corrección y recarga verificadas', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which('chromium'))
        try:
            for ancho in [320,390,1280]:
                probar(browser, ancho)
        finally:
            browser.close()
