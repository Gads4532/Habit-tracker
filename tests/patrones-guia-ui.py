"""Guía semanal, preferencias, privacidad y cambios confirmados en datos simulados."""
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
    p.evaluate("PT.ir('guia')")
    expect(p.locator('#ptg-actual')).to_be_visible()
    p.evaluate("""() => {
        for(const [id,nombre,hora] of [['leer','Leer un libro','08:00'],['gym','Entrenar','16:00']]){
            state.habits.push({id,nombre,creado:'2026-02-01',dias:[0,1,2,3,4,5,6],
                beneficios:[],contras:[],horas:[hora],min:15});
            state.log[id]={};
            for(let i=0;i<14;i++){
                const k=hbDiaMas('2026-03-08',-i);
                if(id==='leer' || i>6) state.log[id][k]='full';
            }
        }
        PT.put('diario:2026-03-08',{nota:'DIARIO_PRIVADO'});
        save(); PT.ir('guia');
    }""")
    expect(p.locator('#ptg-cuenta')).to_have_text('7 de 14 acciones')
    expect(p.locator('#ptg-dif')).to_contain_text('-50 puntos')
    p.locator('#pt-guia .pt-box summary').first.click()
    expect(p.locator('.ptg-fila').filter(has_text='Mañana')).to_contain_text('7 / 7')
    expect(p.locator('.ptg-fila').filter(has_text='Tarde')).to_contain_text('0 / 7')
    p.locator('#ptg-atras').click()
    expect(p.locator('#ptg-cuenta')).to_have_text('14 de 14 acciones')
    expect(p.locator('#ptg-ajuste')).to_have_count(0)
    p.locator('#ptg-avance').click()
    p.locator('#ptg-saltar').click()
    assert p.evaluate("!state.habits.find(h=>h.id==='gym').detallesDia")
    p.locator('#ptg-volver').click()
    p.locator('#ptg-ajuste input').fill('Ponerme las zapatillas')
    p.locator('#ptg-ajuste button[type="submit"]').click()
    assert p.evaluate("""() => {
        const h=state.habits.find(x=>x.id==='gym');
        return hbParaDia(h,'2026-03-16').minima==='Ponerme las zapatillas' &&
          !hbParaDia(h,'2026-03-17').minima && !h.minima;
    }""")
    p.locator('#ptg-perfil summary').click()
    p.locator('#ptg-preferencias textarea').fill('Preferencia personal')
    p.locator('#ptg-preferencias select').select_option('leer')
    p.locator('#ptg-preferencias button[type="submit"]').click()
    p.reload()
    p.evaluate("PT.ir('guia')")
    expect(p.locator('#ptg-preferencias textarea')).to_have_value('Preferencia personal')
    expect(p.locator('#ptg-ajuste')).to_have_count(0)
    p.locator('#ptg-consulta summary').click()
    expect(p.locator('#ptg-texto')).to_have_value('Repasa mi semana')
    p.locator('#ptg-resumen').check()
    v = p.locator('#ptg-texto').input_value()
    assert 'Entrenar' in v and 'Preferencia personal' not in v and 'DIARIO_PRIVADO' not in v
    p.locator('#ptg-nota').check()
    v = p.locator('#ptg-texto').input_value()
    assert 'Preferencia personal' in v and 'DIARIO_PRIVADO' not in v
    p.locator('#ptg-chat').click()
    expect(p.locator('#ptg-estado')).to_contain_text('Configura el asistente')
    p.evaluate("localStorage.setItem(claveCuenta('rumbo-claude'),JSON.stringify({key:'simulada'}))")
    assert p.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
    p.locator('#ptg-chat').click()
    expect(p.locator('#ia-in')).to_be_visible()
    expect(p.locator('#ia-in')).to_have_value(v)
    assert p.evaluate("!localStorage.getItem(claveCuenta('rumbo-chat'))")
    p.evaluate("PT.ir('guia')")
    p.locator('#ptg-perfil summary').click()
    p.locator('#ptg-olvidar').click()
    assert p.evaluate("PT.get('guia:memoria')===null")
    expect(p.locator('#ptg-nota')).to_have_count(0)
    assert not errores, errores
    print(ancho, 'Guía, historial, aprobación, preferencias y borrador verificados', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw, pw.chromium.launch(executable_path=which('chromium')) as browser:
        for ancho in [320, 390, 1280]:
            probar(browser, ancho)
