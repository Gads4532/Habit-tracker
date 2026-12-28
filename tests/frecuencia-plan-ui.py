"""El estado del plan sigue a la agenda incluso con racha «Solo estudio»."""
from pathlib import Path
from runpy import run_path
from shutil import which

from playwright.sync_api import expect, sync_playwright


panal = run_path(str(Path(__file__).with_name('panal-plan-ui.py')))


def probar(browser, ancho):
    p = browser.new_page(viewport={'width': ancho, 'height': 844},
                         is_mobile=ancho < 600, has_touch=ancho < 600,
                         timezone_id='America/Caracas', service_workers='block')
    errores = []
    p.on('pageerror', lambda e: errores.append(e.stack))
    p.route('**/*', lambda r: r.fulfill(body=panal['HTML'], content_type='text/html')
            if r.request.url == panal['APP'] else r.fulfill(json={}))
    p.set_default_timeout(10000)
    panal['preparar'](p)
    # Domingo 27. La racha de estudio excluye un diario sin marcar, la agenda lo mantiene.
    assert p.evaluate("""() => {
      const d=today(), m=state.enfoque.metas.find(x=>x.id==='m1-0');
      const plan=PT.get('prioridad:plan'), a=plan.areas.find(x=>x.pp===1);
      const diario=state.habits.find(h=>h.id==='h1');
      diario.nombre=diario.accionNombre='Journaling';
      state.enfoque.soloEstudio={desde:'2026-12-01',mod:Date.now()};
      const agregar=(id,campos={})=>{
        state.habits.push({...diario,id,nombre:id,accionNombre:id,...campos});
        state.log[id]={};
        m.vinc.push({id:'v-'+id,tipo:'habito',ref:id,t:id});
      };
      agregar('Ejercicios',{dias:[0,2,5]});
      agregar('Universidad',{dias:[0,1,2,3,4,5]});
      agregar('Flexible',{semana:2});
      agregar('Intervalo',{intervalo:{n:3,de:'2026-12-21'}});
      agregar('Nuevo',{creado:'2027-01-03'});
      agregar('Fase',{mp:{desde:'2027-02-01'}});
      agregar('Pausa',{mp:{desde:'2026-12-01',pausas:[{de:d}]}});
      agregar('Cambio',{dias:[0],horarioSemanal:{6:{h:'10:00',min:25,desde:d}}});
      a.principal=m.id;
      a.acciones={[m.id]:{habitos:[],porEtapa:{
        [m.etapas[0].id]:{habitos:['Ejercicios']},
        [m.etapas[1].id]:{habitos:['Universidad'],dia:2}
      }}};
      if(!PT.put('prioridad:plan',plan))return false;
      window.prPintarMetas();
      return hbNeutro(diario,d) && isSched(diario,d);
    }""")
    p.locator('[data-pr-fila-area]').first.click()
    ficha = p.locator('#sheet-body')
    lista = ficha.locator('[data-pa-tipo="habito"]')

    def fila(ref):
        return lista.locator(f'[data-ph-ver="{ref}"]')

    expect(fila('h1')).to_contain_text('Journaling')
    expect(fila('h1')).to_contain_text('Pendiente · 7 días por semana · Lun a dom')
    expect(fila('h1').locator('.ph-hoy')).to_be_visible()
    expect(fila('Ejercicios')).to_contain_text('Día libre · 3 días por semana · Lun, mié y sáb')
    expect(fila('Universidad')).to_contain_text('6 días por semana · Lun a sáb')
    expect(fila('Flexible')).to_contain_text('2 días por semana · Días flexibles')
    expect(fila('Intervalo')).to_contain_text('Cada 3 días · 3 esta semana · Lun, jue y dom')
    expect(fila('Nuevo')).to_contain_text('Desde el 3 ene 2027')
    expect(fila('Fase')).to_contain_text('Desde el 1 feb 2027')
    expect(fila('Pausa')).to_contain_text('En pausa')
    expect(fila('Cambio')).to_contain_text('Pendiente · 2 días por semana · Lun y dom')
    etapas = ficha.locator('[data-pa-paso]')
    expect(etapas.first).to_contain_text('3 días por semana · Lun, mié y sáb')
    expect(etapas.last).to_contain_text('1 día por semana · Miércoles')
    assert ficha.evaluate('e => e.scrollWidth <= e.clientWidth + 1')
    fila('Ejercicios').click()
    expect(ficha.locator('.ph-frecuencia')).to_have_text('3 días por semana · Lunes, miércoles y sábado')
    ficha.locator('[data-ph-volver]').click()
    expect(fila('h1')).to_contain_text('Pendiente')
    assert p.evaluate("state.log.h1") == {}
    p.evaluate("""() => {
      state.log.h1[today()]='full';
      state.log.Flexible={'2026-12-21':'full','2026-12-23':'full'};
      state.log.Cambio[today()]='skip';
      state.log.Intervalo[today()]='just';
      window.mt.abrir('m1-0');
    }""")
    lista = ficha.locator('.ph-habitos')
    expect(fila('h1')).to_contain_text('Hecho hoy')
    expect(fila('Flexible')).to_contain_text('Semana cumplida')
    expect(fila('Cambio')).to_contain_text('Omitido')
    expect(fila('Intervalo')).to_contain_text('Justificado')
    assert not errores, errores
    print(ancho, 'Estado de agenda, frecuencia y días del hábito en el plan y sus etapas')
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw, pw.chromium.launch(executable_path=which('chromium')) as browser:
        for ancho in [320, 390, 1280]:
            probar(browser, ancho)
