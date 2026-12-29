"""Sesiones con meta de tiempo y ejercicios. Datos locales ficticios, sin servicios externos."""
from pathlib import Path
from shutil import which
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


ROOT = Path(__file__).resolve().parents[1]
HOY, MANANA, TERCER_DIA = '2026-09-10', '2026-09-11', '2026-09-12'


def preparar(browser, ancho):
    errores = []
    p = browser.new_page(viewport={'width': ancho, 'height': 850}, is_mobile=True, has_touch=True,
                         timezone_id='America/Caracas', service_workers='block',
                         color_scheme='dark' if ancho == 390 else 'light')
    p.set_default_timeout(20000)
    p.on('pageerror', lambda e: errores.append(str(e)))

    def responder(r):
        url = urlsplit(r.request.url)
        if url.netloc == 'app.test' and url.path == '/':
            return r.fulfill(body=(ROOT / 'index.html').read_bytes(), content_type='text/html')
        if url.netloc == 'app.test' and url.path == '/plan-avisos.mjs':
            return r.fulfill(body=(ROOT / 'plan-avisos.mjs').read_bytes(), content_type='text/javascript')
        return r.fulfill(json=[] if '/rest/v1/' in url.path else {})

    p.route('**/*', responder)
    p.clock.set_fixed_time(HOY + 'T07:00:00-04:00')
    p.goto('https://app.test/?v=estudio')
    return p, errores


def probar(browser, ancho):
    p, errores = preparar(browser, ancho)
    ruta, ids = p.evaluate("""() => {
        const {id} = est.crear({materiaNombre:'Cálculo de prueba',nombre:'Problemas',fecha:'2026-09-13',
            metaTipo:'ambas',metaEj:15,meta:{min:120},temas:[{t:'Práctica'}],
            config:{horaPref:'08:15',minDia:40,bloqueMin:40,vispera:'normal',repasos:false,ejDia:5}});
        const r = est.ruta(id);
        r.plan.forEach((b,i) => {
            b.ej = 5;
            b.preparada = {titulo:'Derivadas',mod:Date.now(),curso:'calculo-ii-2026',
                claves:Array.from({length:5}, (_,j) => '7.1-'+(5*i+j+1)),min:40,cantidad:5};
        });
        save(); renderAll(); est.abrir(id);
        return [id, r.plan.map(b=>b.id)];
    }""")
    assert len(set(ids)) == len(ids) == 3, ids
    p.locator('#eu-medalla').click()
    p.locator('#med-fin').click()

    hoja = p.locator('#sheet-body')
    agenda = p.locator('#view-agenda .ae-plan')
    estudio = p.locator('#view-estudio')

    def ver(vista):
        p.evaluate("""vista => {
            document.querySelector('#sheet[open]')?.close();
            document.querySelector('[data-view="'+vista+'"]').click();
        }""", vista)

    def cabe(el):
        expect(el).to_be_visible()
        assert el.evaluate('e=>e.scrollWidth<=e.clientWidth+1'), (ancho, el)

    def contenido(indice, dia, hora, minutos=40, cantidad=5):
        bloque = p.evaluate("""([ruta,id]) => {
            const b = est.ruta(ruta).plan.find(x=>x.id===id);
            return [b.d,b.h,b.preparada?.titulo,b.preparada?.min,b.preparada?.cantidad,
                    b.preparada?.curso,b.preparada?.claves,est.ejSug(ruta,id)];
        }""", [ruta, ids[indice]])
        claves = [f'7.1-{5*indice+i}' for i in range(1, 6)]
        assert bloque == [dia, hora, 'Derivadas', minutos, cantidad,
                          'calculo-ii-2026', claves, cantidad], bloque

    def editar(contenedor, indice, dia, hora, minutos=40):
        contenedor.locator(f'[data-sp-editar="{ids[indice]}"]').first.click()
        hoja.locator('#sp-d').fill(dia)
        hoja.locator('#sp-h').fill(hora)
        if not hoja.locator('#sp-m').is_visible():
            hoja.locator('details:has(#sp-m) > summary').click()
        expect(hoja.locator('#sp-n')).to_have_value('5')
        hoja.locator('#sp-m').fill(str(minutos))
        cabe(hoja)
        hoja.locator('#sp-guardar').click()
        contenido(indice, dia, hora, minutos)

    def avance(minutos, cantidad, completa):
        valores = p.evaluate("""([ruta, id]) => {
            const r = est.ruta(ruta), real = est.real(ruta);
            return [real.min,real.ej,!!r.hechos[id],Object.keys(r.hechos).length];
        }""", [ruta, ids[0]])
        assert valores == [minutos, cantidad, completa, int(completa)], valores

    def anotar(minutos, cantidad):
        ver('agenda')
        agenda.locator(f'[data-sp-registrar="{ids[0]}"]').first.click()
        hoja.locator('#sp-min').fill(str(minutos))
        hoja.locator('#sp-ej').fill(str(cantidad))
        cabe(hoja)
        hoja.locator('#sp-anotar').click()

    contenido(0, HOY, '08:15')
    contenido(1, MANANA, '08:15')
    contenido(2, TERCER_DIA, '08:15')
    ver('agenda')
    cabe(agenda)
    expect(agenda).to_contain_text('Cálculo de prueba')
    expect(agenda).not_to_contain_text('Derivadas')
    editar(agenda, 0, HOY, '09:30')
    ver('estudio')
    estudio.locator(f'[data-sp-lista="{ruta}"]').first.click()
    cabe(hoja)
    for bid in ids:
        expect(hoja.locator(f'[data-sp-editar="{bid}"]').first).to_be_visible()
    # Trasladar la segunda sesión al día de la tercera, sin fusionar sus metas ni sus claves.
    editar(hoja, 1, TERCER_DIA, '07:15', minutos=45)
    p.reload()
    contenido(0, HOY, '09:30')
    contenido(1, TERCER_DIA, '07:15', minutos=45)
    contenido(2, TERCER_DIA, '08:15')
    avance(0, 0, False)
    anotar(20, 2)
    avance(20, 2, False)
    p.reload()
    avance(20, 2, False)
    if ancho == 320:
        anotar(20, 1)
        avance(40, 3, False)
        anotar(0, 2)
    else:
        anotar(5, 3)
        avance(25, 5, False)
        anotar(15, 0)
    avance(40, 5, True)
    p.reload()
    avance(40, 5, True)
    contenido(1, TERCER_DIA, '07:15', minutos=45)
    contenido(2, TERCER_DIA, '08:15')
    assert not errores, errores
    print(ancho, 'Sesiones preparadas, edición, traslado, registro por tandas y persistencia', flush=True)
    p.close()


def probar_guia(browser):
    p, errores = preparar(browser, 390)
    ruta, bid = p.evaluate("""() => {
        const {id} = est.crear({materiaNombre:'Estadística de prueba',nombre:'Guías',fecha:'2026-09-13',
            metaTipo:'ambas',metaEj:3,meta:{min:120},temas:[{t:'Promedios'}],
            config:{horaPref:'08:15',minDia:40,bloqueMin:40,vispera:'normal',repasos:false,
                    ejDia:1,unidadEj:'documentos de ejercicios'}});
        const r = est.ruta(id);
        r.plan.forEach((b,i) => {
            b.ej = 1;
            b.preparada = {titulo:'Guía '+(i+1),mod:Date.now(),curso:'estadistica-demo',
                claves:Array.from({length:4}, (_,j) => 'D'+(i+1)+'-'+(j+1)).concat('D'+(i+2)+'-1'),
                min:40,cantidad:4,guia:4};
        });
        save(); renderAll(); est.abrir(id);
        return [id, r.plan[0].id];
    }""")
    p.locator('#eu-medalla').click()
    p.locator('#med-fin').click()
    agenda = p.locator('#view-agenda .ae-plan')
    hoja = p.locator('#sheet-body')

    def otros():
        return p.evaluate("""([ruta,bid]) => est.ruta(ruta).plan.filter(b=>b.id!==bid)
            .map(b=>[b.id,b.d,b.h,b.min,b.ej,b.preparada])""", [ruta, bid])

    originales = otros()
    assert len(originales) == 2

    def comprobar(dia, n, minutos, documentos):
        resultado = p.evaluate("""([ruta,bid]) => {
            const r = est.ruta(ruta), b = r.plan.find(x=>x.id===bid), a = b.preparada;
            const real = est.real(ruta);
            return [b.d,b.ej,a.min,a.guia,a.cantidad,a.claves,real.min,real.ej,est.ejInfo(ruta).hechos,
                    Object.keys(r.hechos)];
        }""", [ruta, bid])
        assert resultado == [dia, int(n >= 4), 40, 4, n, ['D1-1','D1-2','D1-3','D1-4','D2-1'],
                             minutos, documentos, documentos, [bid] if documentos else []], resultado
        assert otros() == originales

    def editar(dia, hora, n):
        agenda.locator(f'[data-sp-editar="{bid}"]').click()
        hoja.locator('#sp-d').fill(dia)
        hoja.locator('#sp-h').fill(hora)
        hoja.locator('details:has(#sp-n) > summary').click()
        hoja.locator('#sp-n').fill(str(n))
        hoja.locator('#sp-guardar').click()

    def anotar(minutos):
        agenda.locator(f'[data-sp-registrar="{bid}"]').click()
        hoja.locator('#sp-min').fill(str(minutos))
        hoja.locator('#sp-ej').fill('2')
        hoja.locator('#sp-anotar').click()

    p.evaluate("document.querySelector('[data-view=agenda]').click()")
    comprobar(HOY, 4, 0, 0)
    editar(HOY, '08:15', 3)
    comprobar(HOY, 3, 0, 0)
    anotar(15)
    comprobar(HOY, 3, 15, 0)
    editar(MANANA, '07:20', 4)
    comprobar(MANANA, 4, 15, 0)
    expect(agenda.locator(f'[data-sp-registrar="{bid}"]')).to_have_count(0)
    p.clock.set_fixed_time(MANANA + 'T07:00:00-04:00')
    p.reload()
    p.evaluate("document.querySelector('[data-view=agenda]').click()")
    comprobar(MANANA, 4, 15, 0)
    expect(agenda).to_contain_text('15/40 min · 2/4 ejercicios')
    anotar(25)
    comprobar(MANANA, 4, 40, 1)
    p.reload()
    comprobar(MANANA, 4, 40, 1)
    assert not errores, errores
    print(390, 'Guía trasladada, dos tandas en días distintos, un documento y 40 minutos', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw, pw.chromium.launch(executable_path=which('chromium')) as browser:
        for ancho in [320, 390]:
            probar(browser, ancho)
        probar_guia(browser)
