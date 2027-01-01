"""Agenda con reloj de Caracas, datos ficticios y sin servicios externos."""
import re
from pathlib import Path
from shutil import which

from playwright.sync_api import expect, sync_playwright

HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
APP = 'https://app.test/?v=agenda'


def probar(browser, ancho):
    p = browser.new_page(viewport={'width': ancho, 'height': 820}, has_touch=True,
                         is_mobile=ancho < 600, timezone_id='America/Caracas', service_workers='block')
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
    agenda = p.locator('#view-agenda')
    abrir = agenda.locator('[data-acum-abrir]')
    filas = agenda.locator('.agd-it')
    resumen = agenda.locator('.agd-res')
    lectura = filas.filter(has_text='Lectura')
    anotar = lectura.locator('[data-agd-anotar]')
    hoja = p.locator('#sheet-body')

    def ver_ayer():
        expect(abrir).to_have_count(0)
        agenda.locator('[data-agd="-1"]').first.tap()
        expect(lectura).to_be_visible()
        assert p.evaluate("agDiaVer() === '2026-12-11'")

    # Una actividad corriente que ya pasó de hora no genera deuda.
    expect(abrir).to_have_count(0)
    p.clock.set_fixed_time('2026-12-12T14:20:53.500Z')
    p.reload()
    ver_ayer()
    expect(resumen).to_contain_text('1 de 3')
    expect(anotar).to_have_accessible_name(re.compile(r'^Marcar .*Lectura'))
    expect(anotar).to_have_attribute('aria-pressed', 'false')
    anotar.tap()
    expect(hoja.locator('.seg-hoja')).to_be_hidden()
    expect(anotar).to_have_accessible_name(re.compile(r'^Deshacer .*Lectura'))
    expect(anotar).to_have_attribute('aria-pressed', 'true')
    expect(agenda.locator('.agd-it.ok').filter(has_text='Lectura')).to_have_count(1)
    expect(resumen).to_contain_text('2 de 3')
    assert lectura.evaluate("el=>el.scrollWidth <= el.clientWidth+1")
    assert p.evaluate("""() => {
      const e=state.enfoque;
      return !e.agendaHist['2026-12-11'].find(x=>x.t==='Lectura').hecho &&
        e.agendaHoy.items.every(x=>!['Lectura','Repaso'].includes(x.t)) &&
        state.registroActividad.filter(x=>x.t==='Lectura' && x.dia==='2026-12-11' &&
          x.en===Date.now() && x.z===240 && x.accion==='Anotado').length===1;
    }""")
    p.reload()
    ver_ayer()
    expect(anotar).to_have_attribute('aria-pressed', 'true')
    expect(resumen).to_contain_text('2 de 3')
    p.clock.set_fixed_time('2026-12-12T14:21:15.007Z')
    anotar.tap()
    expect(anotar).to_have_attribute('aria-pressed', 'false')
    expect(resumen).to_contain_text('1 de 3')
    assert p.evaluate("""state.registroActividad.some(x=>x.t==='Lectura' && x.en===Date.now()
        && x.dia==='2026-12-11' && x.accion==='Retirado')""")
    p.clock.set_fixed_time('2026-12-12T14:22:05.301Z')
    anotar.tap()
    # Las notas no completan automáticamente una fila ni cambian de fecha.
    filas.filter(has_text='Repaso').locator('[data-agd-nota]').tap()
    expect(hoja).to_contain_text('2026-12-11')
    hoja.locator('[data-seg-tarde="parcial"]').tap()
    hoja.locator('#seg-nota').fill('Solo avancé una parte.')
    hoja.locator('#seg-ok').tap()
    expect(hoja).to_contain_text('Solo avancé una parte.')
    assert p.evaluate("""Object.values(state.enfoque.seguimiento.registros).some(x=>
      x.t==='Repaso' && x.dia==='2026-12-11' && x.estado==='parcial' && x.en===Date.now())""")
    hoja.locator('[data-reg-abrir]').tap()
    expect(hoja).to_contain_text('10:20:53')
    expect(hoja).to_contain_text('10:22:05')
    expect(hoja).to_contain_text('2026-12-11')
    p.locator('#reg-buscar').fill('lectura')
    expect(hoja).not_to_contain_text('Repaso')
    hoja.locator('[data-acum-reabrir]').tap()
    p.reload()
    ver_ayer()
    expect(anotar).to_have_attribute('aria-pressed', 'false')
    expect(resumen).to_contain_text('1 de 3')
    if ancho == 320:
        comprobar_historial(p, agenda)
    comprobar_estudio(p, abrir, hoja)
    assert not errores, errores
    print(ancho, 'Solo estudio se acumula. Registro, corrección y recarga por fecha verificados.', flush=True)
    p.close()


def comprobar_historial(p, agenda):
    # Dos actividades con el mismo título conservan su propia marca. Las
    # retiradas, trasladadas y excluidas por vacaciones no se pueden anotar.
    p.evaluate("""() => {
      const e=state.enfoque;
      const fecha='2026-12-10';
      state.habits.push({id:'correr',nombre:'Correr',modo:'check',meta:1,dias:[3],horas:['07:00'],
        beneficios:[],contras:[],creado:'2026-12-01'});
      state.tareas.items.push({id:'pago',titulo:'Pagar la luz',hecha:false,fecha,creado:Date.now(),
        lista:state.tareas.listas[0].id});
      e.agendaHist[fecha]=[
        {id:'h',ref:'correr',tipo:'habito',t:'Correr',h:'07:00',min:20},
        {id:'t',ref:'pago',tipo:'tarea',t:'Pagar la luz',h:'16:00',min:20}];
      const libre=(id,op={})=>({id,tipo:'libre',t:'Seminario',h:'08:15',min:20,...op});
      e.agendaHist['2026-09-10']=[libre('uno'),libre('dos'),libre('anulado',{oc:1}),
        libre('reprogramado',{mov:'2026-12-15'}),libre('finalizado',{hecho:true})];
      for (const d of ['2026-12-08','2026-12-09']) e.agendaPlanes[d]={fecha:d,organizado:Date.now(),
        items:[libre('plan'+d,{t:'Bloque protegido',tipo:'prio',ref:'objetivo',foco:true})]};
      e.vacaciones={hist:[{desde:'2026-12-08',hasta:'2026-12-08',vuelta:'2026-12-09',t:Date.now()-1e7}],u:Date.now()};
      save();
    }""")
    p.reload()
    expect(agenda.locator('[data-acum-abrir]')).to_have_count(0)
    # Un plan vencido con la app cerrada sigue disponible desde su fecha.
    p.evaluate("agDiaIr('2026-12-08')")
    expect(agenda.locator('[data-agd-anotar]')).to_have_count(0)
    p.evaluate("agDiaIr('2026-12-09')")
    expect(agenda.locator('.agd-it').filter(has_text='Bloque protegido')
           .locator('[data-agd-anotar]')).to_have_count(1)
    p.evaluate("agDiaIr('2026-12-10')")
    for titulo in ['Correr', 'Pagar la luz']:
        boton = agenda.locator('.agd-it').filter(has_text=titulo).locator('[data-agd-anotar]')
        boton.tap()
        expect(boton).to_have_attribute('aria-pressed', 'true')
    expect(agenda.locator('.agd-res')).to_contain_text('2 de 2')
    assert p.evaluate("""() => {
      const tarea=state.tareas.items.find(x=>x.id==='pago');
      return state.log.correr?.['2026-12-10']==='full' && !state.log.correr[today()] &&
        tarea.hecha && tarea.fecha==='2026-12-10' && tarea.hechaEn===Date.now() &&
        state.enfoque.agendaHoy.items.every(x=>!['correr','pago'].includes(x.ref));
    }""")
    p.evaluate("agDiaIr('2026-09-10')")
    marcas = agenda.locator('.agd-it').filter(has_text='Seminario').locator('[data-agd-anotar]')
    expect(marcas).to_have_count(2)
    copia = p.evaluate("JSON.stringify(state)")
    marcas.first.tap()
    expect(marcas.first).to_have_attribute('aria-pressed', 'true')
    expect(marcas.last).to_have_attribute('aria-pressed', 'false')
    p.reload()
    p.evaluate("agDiaIr('2026-09-10')")
    expect(marcas.first).to_have_attribute('aria-pressed', 'true')
    expect(marcas.last).to_have_attribute('aria-pressed', 'false')
    # Combinación de dispositivos que registraron acciones simultáneas.
    assert p.evaluate("""copia=>{
      const viejo=JSON.parse(copia), local=JSON.parse(JSON.stringify(state)), n=local.registroActividad.length;
      viejo.registroActividad.push({id:'otro',en:Date.now(),tipo:'Diario',accion:'Anotado',t:'En otro móvil',z:-120});
      const a=mergeStates(local,viejo), b=mergeStates(viejo,local);
      return [a,b,mergeStates(a,b)].every(r=>r.registroActividad.length===n+1 &&
        r.registroActividad.filter(x=>x.id==='otro').length===1 &&
        Object.values(r.enfoque.recuperaciones).filter(x=>x.estado==='hecho' && x.d==='2026-09-10').length===1);
    }""", copia)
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


def comprobar_estudio(p, abrir, hoja):
    p.evaluate("agDiaIr(null)")
    p.evaluate("""() => {
      est.crear({materiaNombre:'Álgebra',nombre:'Problemas',fecha:'2026-12-14',
        metaTipo:'ambas',metaEj:10,meta:{min:80},temas:[{t:'Práctica'}],
        config:{horaPref:'14:15',minDia:40,bloqueMin:40,vispera:'normal',repasos:false,ejDia:5}});
      state.enfoque.agendaHoy.items.push(
        {id:'ej1',tipo:'libre',t:'Teoría de física',cat:'estudio',h:'09:40',min:20},
        {id:'ej2',tipo:'libre',t:'Serie de actividades',estL:1,h:'11:05',min:35},
        {id:'ej3',tipo:'libre',t:'Cálculo diferencial',estL:1,h:'07:00',min:20},
        {id:'otros',tipo:'libre',t:'Trabajo',h:'08:05',min:10});
      save();renderAll();
    }""")
    acumuladas = hoja.locator('[data-acum-fila]')
    abrir.tap()
    expect(acumuladas).to_have_count(2)
    # Una sesión de hoy descartada tampoco reaparece al cambiar de día.
    acumuladas.filter(has_text='Cálculo diferencial').locator('[data-acum-quitar]').tap()
    expect(acumuladas).to_have_count(1)
    expect(acumuladas).to_contain_text('Teoría de física')
    p.clock.set_fixed_time('2026-12-13T14:20:53.500Z')
    p.reload()
    abrir.tap()
    expect(acumuladas).to_have_count(3)
    for titulo in ['Teoría de física', 'Serie de actividades', 'Álgebra']:
        expect(acumuladas.filter(has_text=titulo)).to_have_count(1)
    expect(acumuladas.filter(has_text='Álgebra').locator('strong').first).to_have_text('Álgebra')
    expect(hoja).not_to_contain_text('Práctica')
    assert hoja.evaluate("el=>el.scrollWidth <= el.clientWidth+1")
    # Quitar de la lista de estudio no anota ni borra la actividad original.
    fisica = acumuladas.filter(has_text='Teoría de física')
    fisica.locator('[data-acum-quitar]').tap()
    expect(fisica).to_have_count(0)
    expect(acumuladas).to_have_count(2)
    p.reload()
    abrir.tap()
    expect(acumuladas).to_have_count(2)
    expect(fisica).to_have_count(0)
    hoja.locator('[data-seg-cerrar]').tap()
    p.locator('#view-agenda [data-agd="-1"]').first.tap()
    original = p.locator('.agd-it').filter(has_text='Teoría de física')
    expect(original).to_be_visible()
    expect(original.locator('[data-agd-anotar]')).to_have_attribute('aria-pressed', 'false')
    assert p.evaluate("""() => agDiaVer()==='2026-12-12' &&
      agd.items('2026-12-12').filter(it=>['ej1','ej3'].includes(it.id) && !it.hecho && !it.mov).length===2 &&
      state.enfoque.agendaHoy.items.every(it=>!['Teoría de física','Cálculo diferencial'].includes(it.t))""")


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which('chromium'))
        try:
            for ancho in [320, 390, 1280]:
                probar(browser, ancho)
        finally:
            browser.close()
