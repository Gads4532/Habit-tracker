"""Retos opcionales, ventanas de faltas y áreas. Datos locales y servicios simulados."""
from pathlib import Path
from shutil import which

from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
APP = 'https://app.test/?v=patrones'


def probar(browser, ancho):
    p = browser.new_page(viewport={'width': ancho, 'height': 820}, service_workers='block',
                         timezone_id='America/Caracas', color_scheme='dark' if ancho == 390 else 'light',
                         is_mobile=ancho < 600, has_touch=ancho < 600)
    errores = []
    p.on('pageerror', lambda e: errores.append(e.stack))
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url.startswith(APP) else r.fulfill(json={}))
    p.set_default_timeout(7000)
    p.add_init_script("localStorage.setItem('habit-solo-local','1')")
    p.clock.set_fixed_time('2026-03-15T10:35:12-04:00')
    p.goto(APP)
    p.evaluate("PT.ir('reto')")
    expect(p.locator('#ptr-habitos')).to_be_visible()
    assert p.evaluate("Object.values(PT.areas()).every(v=>v==null)")
    p.evaluate("""() => {
        for(const [id,nombre] of [['leer','Leer un libro'],['gym','Entrenar']]) {
            state.habits.push({id,nombre,creado:'2026-02-01',dias:[0,1,2,3,4,5,6],
                beneficios:[],contras:[],horas:[],min:15});
            state.log[id]={};
            for(let i=1;i<=14;i++){
                const k='2026-03-'+String(i).padStart(2,'0');
                if(id==='leer') state.log[id][k]='full';
            }
        }
        save(); PT.ir('reto');
    }""")
    assert p.evaluate('PT.inicio()') == '2026-02-01'
    valores = p.evaluate('PT.areas()')
    assert valores == {'cuerpo': 0, 'intelecto': 100, 'carrera': None, 'vida': None,
                       'disciplina': 75, 'enfoque': 0}, valores
    expect(p.locator('#ptr-precision')).to_have_text('50 %')
    expect(p.locator('#ptr-constancia')).to_have_text('100 %')
    p.locator('[data-ptr-ver="periodo"] > summary').click()
    p.locator('[data-ptr-periodo="anual"]').click()
    expect(p.locator('[data-ptr-dia]')).to_have_count(74)
    p.locator('[data-ptr-dia="2026-03-14"]').click()
    expect(p.locator('[data-ptr-lectura]')).to_contain_text('Leer un libro')
    assert p.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
    p.evaluate("PT.ir('asignar')")
    p.locator('[data-ptr-area="0"]').select_option('vida')
    p.get_by_role('button', name='Guardar áreas').click()
    assert p.evaluate('PT.areas().vida===100 && PT.areas().intelecto===null')
    p.evaluate("PT.ir('reto')")
    p.locator('#ptr-nuevo').click()
    form = p.locator('#ptr-form')
    form.locator('[name=nivel]').select_option('3')
    form.locator('[name=dias]').fill('7')
    form.locator('[name=min]').fill('2')
    form.locator('[name=ids][value=gym]').uncheck()
    form.locator('[type=submit]').click()
    expect(form.locator('[role=alert]')).to_contain_text('Selecciona')
    form.locator('[name=min]').fill('1')
    form.locator('[type=submit]').click()
    expect(p.locator('#ptr-avance')).to_have_text('0 de 7 días')
    p.evaluate("""() => {
        state.log.leer['2026-03-15']='min';
        state.log.leer['2026-03-16']='just';
        save();
    }""")
    p.clock.set_fixed_time('2026-03-17T10:35:12-04:00')
    p.reload()
    p.evaluate("PT.ir('reto')")
    expect(p.locator('#ptr-avance')).to_have_text('1 de 7 días')
    expect(p.locator('#ptr-corto')).to_have_count(0)
    p.clock.set_fixed_time('2026-03-18T10:35:12-04:00')
    p.reload()
    p.evaluate("PT.ir('reto')")
    expect(p.locator('#ptr-detalle')).to_contain_text('Límite superado')
    p.locator('#ptr-corto').click()
    expect(form.locator('[name=dias]')).to_have_value('7')
    form.locator('[type=submit]').click()
    assert p.evaluate("PT.keys('reto:hist:').length===1 && state.log.leer['2026-03-15']==='min'")
    p.evaluate("""() => {
        for(let i=18;i<=24;i++) state.log.leer['2026-03-'+i]='full';
        save();
    }""")
    p.clock.set_fixed_time('2026-03-24T11:00:00-04:00')
    p.reload()
    p.evaluate("PT.ir('reto')")
    expect(p.locator('#ptr-avance')).to_have_text('7 de 7 días')
    expect(p.locator('#ptr-detalle')).to_contain_text('Reto cumplido')
    assert p.evaluate("PT.resumenReto().avance===1")
    # Una ventana móvil de 14 días permite 2 faltas en moderado.
    # El 15 deja de contar el día 1 y el 16 deja de contar el día 2.
    p.evaluate("""() => {
        for(let i=1;i<=24;i++){
            const fecha='2026-03-'+String(i).padStart(2,'0');
            state.log.leer[fecha]=[1,2,15,16].includes(i)?'':'full';
        }
        PT.put('reto:activo', {nombre:'Margen',min:1,desde:'2026-03-01',dias:30,nivel:1,ids:['leer']});
        PT.ir('reto');
    }""")
    expect(p.locator('#ptr-avance')).to_have_text('20 de 30 días')
    expect(p.locator('#ptr-corto')).to_have_count(0)
    p.evaluate("""() => {
        state.log.leer['2026-03-13']='';
        save(); PT.ir('reto');
    }""")
    expect(p.locator('#ptr-detalle')).to_contain_text('Límite superado')
    p.evaluate("""() => {
        state.log.leer['2026-03-13']='full';
        save(); PT.ir('reto');
    }""")
    expect(p.locator('#ptr-avance')).to_have_text('20 de 30 días')
    expect(p.locator('#ptr-corto')).to_have_count(0)
    assert not errores, errores
    print(ancho, 'Reto, falta, justificación, reintento, áreas y calendario verificados', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw, pw.chromium.launch(executable_path=which('chromium')) as browser:
        for ancho in [320, 390, 1280]:
            probar(browser, ancho)
