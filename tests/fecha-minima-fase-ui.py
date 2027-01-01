"""Fecha mínima y avance de fases con una cuenta local sintética."""
from pathlib import Path
from shutil import which

from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
URL = 'https://app.test/?v=agenda'


def probar(browser, ancho):
    page = browser.new_page(viewport={'width': ancho, 'height': 820}, is_mobile=ancho < 600,
                            has_touch=ancho < 600, timezone_id='America/Caracas', service_workers='block')
    page.set_default_timeout(10000)
    errores = []
    page.on('pageerror', lambda e: errores.append(e.stack))
    page.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
               if r.request.url == URL else r.fulfill(json={}))
    page.add_init_script("localStorage.setItem('habit-solo-local','1')")
    page.clock.set_fixed_time('2027-03-10T14:00:00Z')
    page.goto(URL)
    q = page.locator
    page.evaluate("""() => {
      const habito = (id,nombre) => ({id,nombre,modo:'check',meta:1,creado:'2027-03-08',
        horas:['16:00'],dias:[0,1,2,3,4,5,6],beneficios:[],contras:[],mp:{id:'plan'}});
      state.habits = [habito('base','Lectura previa'),habito('serie','Resolver problemas')];
      state.enfoque.profundas = [{id:'plan', t:'Aprender álgebra', inicio:'2027-03-08',
        cambiado:Date.now(), pausas:[], fases:[
          {id:'a',t:'Preparación',n:1,refs:['base'],fecha:'2027-03-08'},
          {id:'b',t:'Práctica',n:2,refs:['serie'],fecha:'2027-03-12'}]}];
      state.log = {base:{'2027-03-08':'full'},serie:{'2027-03-09':'full'}};
      save();
    }""")
    page.reload()

    def abrir():
        if not q('[aria-controls="ag-util-metas"]').is_visible():
            q('#ag-detalles').click()
        if not q('.ag-utiles [data-mp-lista]').is_visible():
            q('[aria-controls="ag-util-metas"]').click()
        q('.ag-utiles [data-mp-lista]').click()
        if q('#sheet-body .mp-panel summary').count():
            q('#sheet-body .mp-panel summary').click()
        q('#sheet-body [data-mp-ver=plan]').click()

    abrir()
    hoja = q('#sheet-body')
    expect(hoja).to_contain_text('1/2')
    q('[data-mp-editar-fase="1"]').click()
    inicio = q('#mp-fases [name=desde]')
    objetivo = q('#mp-fases [name=fecha]')
    expect(inicio).to_have_value('')
    inicio.fill('2027-03-15')
    expect(objetivo).to_have_value('2027-03-12')
    expect(q('[data-sugerir]')).to_contain_text('16')
    assert hoja.evaluate('s=>s.scrollWidth<=s.clientWidth+1')
    q('#mp-guardar').click()
    expect(q('#mp-error')).to_contain_text('día de inicio')
    q('[data-sugerir]').click()
    expect(objetivo).to_have_value('2027-03-16')
    q('#mp-guardar').click()
    expect(hoja).to_contain_text('Esta fase empieza el 15')
    expect(hoja.locator('[data-mp-hoy]')).to_have_count(0)
    expect(hoja.locator('.mp-tramo').last).to_contain_text('0/2')
    page.reload()
    assert page.evaluate("""() => {
      const plan=state.enfoque.profundas[0], h=state.habits.find(h=>h.id==='serie');
      const vieja=structuredClone(state);
      delete vieja.enfoque.profundas[0].fases[1].desde;
      vieja.enfoque.profundas[0].cambiado--;
      vieja.cambiado+=500;
      const fusion=mergeStates(vieja,structuredClone(state));
      const f=mpCalcular(plan,state.log,today());
      return f[0].hasta==='2027-03-08' && f[1].desde==='2027-03-15' && !f[1].avances[0].hechas &&
        state.log.serie['2027-03-09']==='full' && !isSched(h,'2027-03-14') && isSched(h,'2027-03-15') &&
        fusion.enfoque.profundas[0].fases[1].desde==='2027-03-15' &&
        fusion.habits.find(h=>h.id==='serie').mp.desde==='2027-03-15';
    }""")
    # Una fecha fija tampoco adelanta el comienzo si la fase anterior se retrasa.
    assert page.evaluate("""() => {
      const m=state.enfoque.profundas[0];
      const log={base:{},serie:{'2027-03-15':'full','2027-03-18':'full'}};
      const calcular=()=>mpCalcular(m,log,'2027-03-18')[1];
      if(calcular().desde || calcular().avances[0].hechas)return false;
      log.base['2027-03-17']='full';
      return calcular().desde==='2027-03-18' && calcular().avances[0].hechas===1;
    }""")
    abrir()
    q('[data-mp-editar-fase="1"]').click()
    expect(inicio).to_have_value('2027-03-15')
    inicio.fill('')
    q('#mp-guardar').click()
    expect(hoja.locator('.mp-tramo').last).to_contain_text('1/2')
    page.reload()
    assert page.evaluate("!state.enfoque.profundas[0].fases[1].desde")
    assert not errores, errores
    print(ancho, 'inicio mínimo, estimación, bloqueo y desbloqueo, sincronización y edición')
    page.close()


if __name__ == '__main__':
    with sync_playwright() as pw, pw.chromium.launch(executable_path=which('chromium')) as browser:
        for ancho in [320, 1280]:
            probar(browser, ancho)
