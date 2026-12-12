"""Comprueba el avance real de las fases y sus horarios al guardar, recargar y fusionar."""
from pathlib import Path
from shutil import which

from playwright.sync_api import sync_playwright


HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
URL = 'https://app.test/?v=agenda'


def probar(browser):
    p = browser.new_page(timezone_id='America/Caracas', service_workers='block')
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url == URL else r.fulfill(json={}))
    p.clock.set_fixed_time('2026-12-10T14:00:00Z')
    p.goto(URL)
    assert p.evaluate('today()') == '2026-12-10'
    p.evaluate("""() => {
      const habito = (id, nombre, propio) => ({
        id, nombre, modo:'check', meta:1, creado:'2026-12-01',
        dias:propio ? [0,1,2,3,4,5,6] : [0,1,2,3,4,5], horas:['14:30'],
        beneficios:[], contras:[],
        ...(propio ? {mp:{id:'plan', desde:'', hasta:'', pausas:[]}} : {})
      });
      state.habits = [habito('leer','Leer la guía',true), habito('resumir','Resumir',false),
                      habito('resolver','Resolver problemas',true)];
      state.habits[2].diasPuntuales = {'2026-12-07':true};
      state.enfoque.profundas = [{
        id:'plan', t:'Aprender álgebra', inicio:'2026-12-02', cambiado:Date.now(),
        pausas:[{de:'2026-12-04', a:'2026-12-05'}],
        fases:[{id:'base', t:'Comprender', n:2, refs:['leer','resumir']},
               {id:'practica', t:'Practicar', n:2, refs:['resolver']}]
      }];
      state.log = {
        leer:{'2026-12-01':'full','2026-12-02':'skip','2026-12-03':'min',
              '2026-12-04':'full','2026-12-05':'full','2026-12-06':'full'},
        resumir:{'2026-12-02':'full','2026-12-03':'just','2026-12-07':'min'},
        resolver:{'2026-12-07':'full','2026-12-08':'full','2026-12-09':'',
                  '2026-12-11':'full'}
      };
      save();
    }""")

    def fases():
        return p.evaluate("""() => mpCalcular(state.enfoque.profundas[0], state.log, today())
            .map(f => [f.desde, f.hasta, Object.fromEntries(f.avances.map(a => [a.ref, a.hechas]))])""")

    base = ['2026-12-02', '2026-12-07', {'leer': 2, 'resumir': 2}]
    practica = ['2026-12-08', '', {'resolver': 1}]
    for recargar in [False, True]:
        if recargar:
            p.reload()
        assert fases() == [base, practica], fases()
        # Los generados respetan límites y pausas, incluso con una fecha puntual.
        assert p.evaluate("""() => {
          const [a,b,c] = ['leer','resumir','resolver'].map(id=>state.habits.find(h=>h.id===id));
          return state.habits.length===3 && state.enfoque.profundas.length===1 &&
            !isSched(a,'2026-12-01') && isSched(a,'2026-12-03') &&
            !isSched(a,'2026-12-04') && !isSched(a,'2026-12-05') &&
            isSched(a,'2026-12-06') && !isSched(a,'2026-12-08') &&
            !isSched(c,'2026-12-07') && isSched(c,'2026-12-08') &&
            !b.mp && isSched(b,'2026-12-04') && isSched(b,'2026-12-08') &&
            !isSched(b,'2026-12-06') && b.horas.join()==='14:30';
        }""")
    # Una corrección tardía vuelve a bloquear la fase siguiente sin borrar su historial.
    p.evaluate("state.log.resumir['2026-12-07']=''; save()")
    assert fases() == [['2026-12-02', '', {'leer': 2, 'resumir': 1}], ['', '', {'resolver': 0}]]
    assert p.evaluate("""!isSched(state.habits.find(h=>h.id==='resolver'),today())
        && state.log.resolver['2026-12-08']==='full'""")
    p.evaluate("state.log.resumir['2026-12-07']='min'; save()")
    assert fases() == [base, practica]
    # La misma fecha solo suma una vez al pasar del mínimo a la acción completa.
    for marca in ['min', 'full']:
        p.evaluate("v => setMark(state.habits.find(h=>h.id==='resolver'),v)", marca)
        assert fases() == [base, ['2026-12-08', '2026-12-10', {'resolver': 2}]]
        assert not p.evaluate("isSched(state.habits.find(h=>h.id==='resolver'),'2026-12-11')")
    p.evaluate("setMark(state.habits.find(h=>h.id==='resolver'),'')")
    assert fases() == [base, practica]
    p.evaluate("state.enfoque.profundas[0].pausas.push({de:today(),a:''}); save()")
    p.reload()
    assert not p.evaluate("isSched(state.habits.find(h=>h.id==='resolver'),today())")
    p.evaluate("state.enfoque.profundas[0].pausas.pop(); save()")
    assert p.evaluate("isSched(state.habits.find(h=>h.id==='resolver'),today())")

    # Cada móvil tiene solo una parte del avance. La unión debe abrir la segunda fase
    # sin duplicar registros y respetar la edición más reciente del plan.
    unidos = p.evaluate("""() => {
      const a=structuredClone(state), b=structuredClone(state);
      delete a.log.resumir['2026-12-07'];
      delete b.log.leer['2026-12-06'];
      a.cambiado += 1000;
      b.enfoque.profundas[0].cambiado += 500;
      b.enfoque.profundas[0].t = 'Dominar álgebra';
      const s=mergeStates(mergeStates(a,b),b);
      return [s.habits.length,s.enfoque.profundas.length,s.enfoque.profundas[0].t,
              s.habits.find(h=>h.id==='resolver').mp.desde,
              s.log.leer['2026-12-06'],s.log.resumir['2026-12-07']];
    }""")
    assert unidos == [3, 1, 'Dominar álgebra', '2026-12-08', 'full', 'min'], unidos
    # Una copia atrasada no debe reactivar una meta eliminada ni perder su historial.
    assert p.evaluate("""() => {
      const a=structuredClone(state), b=structuredClone(state);
      a.borrados.push('plan');
      a.enfoque.profundas=[];
      const s=mergeStates(a,b);
      return !s.enfoque.profundas.length && s.log.resolver['2026-12-08']==='full' &&
             !isSched(s.habits.find(h=>h.id==='resolver'),'2026-12-11') &&
             isSched(s.habits.find(h=>h.id==='resumir'),'2026-12-11');
    }""")
    # Un mismo hábito vinculado en dos fases no usa dos veces el último día del año.
    limites = p.evaluate("""() => {
      const m={inicio:'2025-12-30',pausas:[],fases:[
        {id:'base',n:2,refs:['resumir']},{id:'practica',n:1,refs:['resumir']}]};
      const log={resumir:{'2025-12-31':'min','2025-12-30':'full','2026-01-02':'full'}};
      return mpCalcular(m,log,'2026-01-02').map(f=>[f.desde,f.hasta]);
    }""")
    assert limites == [['2025-12-30','2025-12-31'], ['2026-01-01','2026-01-02']], limites
    assert not errores, errores
    print('Fases, pausas, fechas, correcciones, recarga y fusión comprobadas', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which('chromium'))
        try:
            probar(browser)
        finally:
            browser.close()
