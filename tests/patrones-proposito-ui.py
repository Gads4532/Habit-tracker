"""Patrones y Propósito comparten textos con consentimiento. Perfil local ficticio."""
from pathlib import Path
from shutil import which
from playwright.sync_api import sync_playwright, expect

APP = 'https://app.test/?v=patrones&pt=personal'
HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()


def probar(browser, ancho):
    p = browser.new_page(viewport={'width': ancho, 'height': 820}, service_workers='block',
                         timezone_id='America/Caracas', is_mobile=ancho < 600)
    errores = []
    p.on('pageerror', lambda e: errores.append(e.stack))
    p.set_default_timeout(9000)
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url == APP else r.fulfill(json={}))
    p.add_init_script("localStorage.setItem('habit-solo-local','1')")
    p.clock.set_fixed_time('2026-01-31T12:00:00-04:00')
    p.goto(APP)
    q = p.locator
    assert p.evaluate("""() => {
      state.enfoque.proposito.areas[2]={nombre:'Mi estudio',frase:'Conservar',corto:'En 3 meses',cambiado:20};
      const ok=PT.guardarPersonales(Array.from({length:17},(_,i)=>({
        nombre:'Mi área '+(i+1), proposito:'Quiero aprender <algo> '+(i+1),accion:'Leer un libro'
      })));
      PT.ir('personal');
      return ok;
    }""")
    q('[data-personal=proposito]').click()
    ids = p.evaluate('PT.personales().map(x=>x.id)')
    expect(q('#pp-pt-2')).to_have_value('')
    expect(q('#pp-pt-17')).to_have_value(ids[16])
    expect(q('algo')).to_have_count(0)
    q('#pp-pt-2').select_option(ids[0])
    expect(q('#pp-aplicar')).to_be_disabled()
    q('#pp-pt-2').select_option(ids[1])
    q('#pp-cancelar').click()
    assert not p.evaluate("PT.get('personal:propositos')")
    q('[data-personal=proposito]').click()
    q('#pp-pt-2').select_option(ids[1])
    q('#pp-aplicar').click()
    expect(q('[data-pp-area="2"]')).to_contain_text('Mi área 2')
    q('[data-pp-area="2"]').click()
    expect(q('#view-proposito')).to_contain_text('Quiero aprender <algo> 2')
    q('#pp-editar').click()
    expect(q('#pp-corto')).to_have_value('En 3 meses')
    q('#pp-frase').fill('Revisar el programa')
    q('#pp-paso').fill('Preparar el temario')
    q('#pp-guardar').click()
    p.reload()
    assert p.evaluate("PT.personales()[1].proposito==='Revisar el programa' && PT.personales()[1].accion==='Preparar el temario'")
    assert p.evaluate("PT.guardarPersonales([{id:PT.personales()[1].id,nombre:'Formación',proposito:'Aprender algo'}])")
    p.evaluate("PT.ir('personal')")
    q('[data-personal="1"]').click()
    q('[data-personal=plazos]').click()
    expect(q('#view-proposito #pp-titulo')).to_have_text('Formación')
    expect(q('#view-proposito')).to_contain_text('Aprender algo')
    assert not p.evaluate('state.habits.length || state.enfoque.metas.length')
    q('#pp-otros-plazos > summary').click()
    q('[data-pp-nueva=hoy]').click()
    q('#pp-ejemplo').click()
    for _ in range(2):
        q('#mt-n-sig').click()
    for k, fecha in [('d7','2026-02-07'),('m1','2026-02-28'),('corto','2026-04-30'),
                     ('m15','2027-04-30'),('m33','2028-10-31'),('largo','2029-01-31'),
                     ('fecha',''),('hoy','2026-01-31')]:
        q('#mt-n-h').select_option(k)
        expect(q('#mt-n-f')).to_have_value(fecha)
    q('#mt-n-f').fill('2026-04-01')
    expect(q('#mt-n-h')).to_have_value('fecha')
    q('#mt-n-h').select_option('hoy')
    q('#mt-n-sig').click()
    expect(q('[data-mt-ed]')).to_have_count(1)
    expect(q('[data-mt-ed] input[type=date]')).to_have_value('2026-01-31')
    q('#mt-n-sig').click()
    q('#mt-n-sig').click()
    q('#mt-f-proposito').click()
    q('#pp-atras').click()
    q('#pp-patrones').click()
    q('#pp-pt-2').select_option('')
    q('#pp-aplicar').click()
    p.reload()
    p.evaluate('abrirProposito(2)')
    expect(q('#view-proposito #pp-titulo')).to_have_text('Mi estudio')
    expect(q('#view-proposito')).to_contain_text('Conservar')
    expect(q('[data-pp-meta]')).to_have_count(1)
    assert p.evaluate("PT.personales()[1].nombre==='Formación' && state.enfoque.metas[0].proposito.horizonte==='hoy'")
    assert not errores, errores
    print(ancho, 'vínculos en ambos sentidos, recuperar originales, plazos y meta para hoy')
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw, pw.chromium.launch(executable_path=which('chromium')) as browser:
        for ancho in [320, 1280]:
            probar(browser, ancho)
