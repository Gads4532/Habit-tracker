"""La vista previa, la agenda y la ruta guardada coinciden al usar bloques de 40 minutos."""
from pathlib import Path
from shutil import which

from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
APP = 'https://app.test/?v=estudio'


def probar(browser):
    p = browser.new_page(viewport={'width': 390, 'height': 820}, timezone_id='America/Caracas',
                         service_workers='block')
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url == APP else r.fulfill(json={}))
    p.clock.set_fixed_time('2026-11-25T01:00:00Z')
    p.goto(APP)
    p.evaluate("""est.nuevaRuta({materiaNombre:'Física', fecha:'2026-12-08', inicio:'2026-11-25',
        metaTipo:'horas', config:{diasAntes:13, horaPref:'10:00', vispera:'normal', repasos:false}})""")
    p.locator('#eu-next').click()
    p.locator('#eu-pormin > summary').click()
    p.locator('[data-num="eu-min"] [data-v="40"]').click()
    p.get_by_text('Por día de la semana', exact=True).click()
    p.locator('#eu-pd-5').fill('0')  # Descansar los viernes.
    p.get_by_text('Horarios rápidos, bloques y repasos', exact=True).click()
    bloque = p.locator('[data-pick="eu-bloque"]')
    expect(bloque.locator('button')).to_have_text(['25 min', '40 min', '50 min', '90 min'])
    bloque.locator('[data-k="40"]').click()
    p.locator('[data-pick="eu-mt"] [data-k="ambas"]').click()
    p.locator('#eu-mej').fill('33')
    expect(p.locator('#eu-hv')).to_have_text('7 h 20 min')
    p.locator('#eu-next').click()
    expect(p.locator('#eu-resumen b')).to_have_text('11 bloques · 7 h 20 min en 11 días')
    expect(p.locator('#eu-p4-ej')).to_contain_text('33 ejercicios')
    p.locator('#eu-save').click()
    expect(p.locator('#eu-save')).to_be_hidden()
    p.reload()
    tarjeta = p.locator('.eu-card[data-id]').first
    expect(tarjeta).to_contain_text('11 sesiones de 40 min')
    expect(tarjeta).to_contain_text('0 min de 7 h 20 min')

    def comprobar():
        datos = p.evaluate("""() => {
            const r = est.rutas()[0], i = est.sesInfo(r);
            return [r.metaTipo, r.config.minDia, r.config.bloqueMin, r.ses.L, r.ses.n,
                    i.mal, i.H, i.N, i.S, r.plan.every((b, j) => b.min === 40 && b.sn === j + 1),
                    new Set(r.plan.map(b => b.d)).size,
                    agm.filas('2026-11-25').filter(x => x.tipo === 'estudio').map(x => [x.h, x.min]),
                    agm.filas('2026-11-27').some(x => x.tipo === 'estudio')];
        }""")
        assert datos == ['ambas', 40, 40, 40, 11, False, 440, 11, 11, True, 11, [['10:00', 40]], False], datos

    comprobar()
    p.evaluate('est.replanificar(est.rutas()[0].id)')
    comprobar()
    assert not errores, errores
    print('Bloques de 40 min comprobados al crear, recargar y replanificar.')
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        with pw.chromium.launch(executable_path=which('chromium')) as browser:
            probar(browser)
