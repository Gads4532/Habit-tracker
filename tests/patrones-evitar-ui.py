"""Registro de evitación por fecha, notas, programación, rachas y recuperación."""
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
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url.startswith(APP) else r.fulfill(json={}))
    p.set_default_timeout(5500)
    p.add_init_script("localStorage.setItem('habit-solo-local','1')")
    p.clock.set_fixed_time('2026-12-11T14:15:07.345Z')
    p.goto(APP)
    p.evaluate("PT.ir('evitar')")
    panel = p.locator('#pt-evitar')
    el = panel.locator
    cabe = "e=>e.scrollWidth<=e.clientWidth+1"
    expect(panel).to_be_visible()
    el('[data-ev-nuevo]').click()
    el('[name=nombre]').fill('Usar redes al despertar')
    el('[name=desde]').fill('2026-12-01')
    el('[name=frecuencia]').select_option('dias')
    assert panel.evaluate(cabe)
    el('[type=submit]').click()
    resultado = p.evaluate('PT.evitados()[0]')
    assert resultado['inicio'] == '2026-12-01'
    assert resultado['previsto'] and not resultado['registrado']
    assert not p.evaluate('PT.evitados("2026-12-06")[0].previsto')
    assert not p.evaluate('PT.evitados("2026-11-30")[0].previsto')
    el('[data-ev-no]').click()
    expect(el('[data-ev-no]')).to_have_attribute('aria-pressed', 'true')
    el('[data-ev-anotar]').click()
    el('[name=disparador]').fill('Móvil en la cama')
    el('[name=paso]').fill('Dejarlo en otra habitación')
    el('[name=nota]').fill('<b>Texto privado</b>')
    el('[type=submit]').click()
    expect(panel).to_contain_text('Dejarlo en otra habitación')
    p.reload()
    p.evaluate("PT.ir('evitar')")
    assert p.evaluate("PT.evitados()[0].registrado && !PT.evitados()[0].hecho")
    el('[data-ev-hist]').click()
    expect(panel).to_contain_text('<b>Texto privado</b>')
    assert panel.evaluate(cabe)
    expect(el('button[data-ev-dia="2026-12-06"]')).to_be_disabled()
    expect(el('button[data-ev-dia="2026-12-12"]')).to_be_disabled()
    el('[data-ev-volver]').click()
    el('[data-ev-undo]').click()
    assert not p.evaluate('PT.evitados()[0].registrado')
    # El fin de semana libre no cuenta como falta. Hoy, sin registrar, tampoco.
    p.evaluate("""() => {
      const id=PT.evitados()[0].id;
      PT.write(Object.fromEntries(['02','03','04','07','08','09','10'].map(x=>
        ['evitar:r:'+id+':2026-12-'+x,{bien:true,en:Date.now()}])));
      PT.ir('evitar');
    }""")
    expect(panel).to_contain_text('7 días')
    p.locator('[data-pt-fecha="-1"]').click()
    el('[data-ev-no]').click()
    assert p.evaluate("PT.evitados('2026-12-10')[0].registrado && !PT.evitados('2026-12-11')[0].registrado")
    p.evaluate("PT.abrirEvitado(PT.evitados()[0].id,'2026-12-10')")
    el('[data-ev-si]').click()
    el('[type=submit]').click()
    p.evaluate("PT.ir('evitar','2026-12-11')")
    el('[data-ev-si]').click()
    expect(panel).to_contain_text('8 días')
    el('[data-ev-hist]').click()
    el('[data-ev-editar]').click()
    el('[name=frecuencia]').select_option('intervalo')
    el('[name=cantidad]').fill('3')
    el('[type=submit]').click()
    assert p.evaluate("""() => PT.evitados('2026-12-10')[0].hecho &&
      !PT.evitados('2026-12-12')[0].previsto && PT.evitados('2026-12-14')[0].previsto""")
    el('[data-ev-hist]').click()
    el('[data-ev-archivar]').click()
    expect(el('[data-ev-id]')).to_have_count(0)
    assert p.evaluate("PT.evitados('2026-12-10')[0].hecho")
    el('summary').click()
    el('[data-ev-reactivar]').click()
    expect(el('[data-ev-si]')).to_have_attribute('aria-pressed', 'true')
    assert not errores, errores
    print(ancho, 'Evitación, historial, racha, corrección y archivo verificados', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw, pw.chromium.launch(executable_path=which('chromium')) as browser:
        for ancho in [320, 390, 1280]:
            probar(browser, ancho)
