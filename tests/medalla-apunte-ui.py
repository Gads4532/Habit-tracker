"""Registro de avance de una medalla. Dos materias ficticias, sin conexión."""
from pathlib import Path
from shutil import which
from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
URL = 'https://app.test/?v=estudio'


def probar(browser, ancho):
    p = browser.new_page(viewport={'width': ancho, 'height': 850}, timezone_id='America/Caracas',
                         service_workers='block', is_mobile=ancho < 600, has_touch=ancho < 600)
    p.set_default_timeout(15000)
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url == URL else r.fulfill(json={}))
    p.add_init_script("localStorage.setItem('habit-solo-local','1')")
    p.clock.set_fixed_time('2026-09-10T12:15:00Z')
    p.goto(URL)

    def crear(nombre, unidad):
        identificador = p.evaluate("""([materiaNombre,unidadEj])=>{
            const r=est.crear({materiaNombre,nombre:'Práctica',fecha:'2026-09-13',
                metaTipo:'ambas',metaEj:7,meta:{min:120},temas:[{t:'Práctica'}],
                config:{horaPref:'08:15',minDia:40,bloqueMin:40,vispera:'normal',repasos:false,unidadEj}});
            est.abrir(r.id);
            return r.id;
        }""", [nombre, unidad])
        p.locator('#eu-medalla').click()
        p.locator('#med-fin').click()
        return identificador

    mat = crear('Cálculo de prueba', 'ejercicios')
    datos = crear('Estadística de prueba', 'documentos de ejercicios')
    p.reload()
    tarjeta = p.locator(f'#view-estudio [data-med-ruta="{mat}"]')
    guias = p.locator(f'#view-estudio [data-med-ruta="{datos}"]')

    def avance(ruta, minutos, cantidad, registros):
        valores = p.evaluate("""id=>{
            const r=est.ruta(id), a=est.real(id);
            return [a.min,a.ej,a.sesiones,Object.keys(r.hechos).length,
                (r.sesiones||[]).every(x=>x.d===today() && x.anotadoEn===Date.now() && x.desfase===240)];
        }""", ruta)
        assert valores == [minutos, cantidad, registros, 0, True], valores

    expect(tarjeta).to_be_visible()
    expect(guias).to_contain_text('+1 documento')
    for el in [tarjeta, guias]:
        assert el.evaluate("e=>e.scrollWidth<=e.clientWidth+1")
    tarjeta.locator('[data-med-min="40"]').click()
    avance(mat, 40, 0, 1)
    tarjeta.locator('[data-med-otro]').click()
    tarjeta.locator('[data-med-guardar]').click()
    expect(tarjeta.locator('[role=alert]')).to_contain_text('Indica minutos o cantidad')
    expect(tarjeta.locator('[data-med-deshacer]')).to_be_visible()
    avance(mat, 40, 0, 1)
    tarjeta.locator('[data-med-ej="5"]').click()
    avance(mat, 40, 5, 2)
    guias.locator('[data-med-ej="1"]').click()
    avance(datos, 0, 1, 1)
    # Un fallo de escritura no debe perder el apunte ni impedir reintentar.
    p.evaluate("""() => {
        window.escritura=Storage.prototype.setItem;
        Storage.prototype.setItem=()=>{throw new Error('Sin espacio')};
    }""")
    tarjeta.locator('[data-med-deshacer]').click()
    p.evaluate("() => {Storage.prototype.setItem=window.escritura}")
    expect(tarjeta.locator('[role=alert]')).to_contain_text('No se pudo deshacer')
    avance(mat, 40, 5, 2)
    tarjeta.locator('[data-med-deshacer]').click()
    avance(mat, 40, 0, 1)
    avance(datos, 0, 1, 1)
    tarjeta.locator('[data-med-otro]').click()
    tarjeta.locator('[data-med-m]').fill('80')
    tarjeta.locator('[data-med-e]').fill('7')
    tarjeta.locator('[data-med-guardar]').click()
    avance(mat, 120, 7, 2)
    estado = p.locator(f'[data-rk-id="{mat}"] .med-estudio')
    expect(estado).to_contain_text('Medalla desbloqueada')
    assert p.evaluate("""id=>state.enfoque.xpLog[today()]['sa:'+id+':'+today()].n""", mat) == 10
    tarjeta.locator('[data-med-deshacer]').click()
    expect(estado).to_contain_text('Medalla en progreso')
    avance(mat, 40, 0, 1)
    p.reload()
    avance(mat, 40, 0, 1)
    p.evaluate('id=>est.abrir(id)', mat)
    hoja = p.locator('#sheet-body')
    hoja.locator('[data-med-min="20"]').click()
    avance(mat, 60, 0, 2)
    hoja.locator('[data-med-deshacer]').click()
    avance(mat, 40, 0, 1)
    hoja.locator('#eu-medalla').click()
    hoja.locator('[data-med-min="10"]').click()
    avance(mat, 50, 0, 2)
    hoja.locator('[data-med-deshacer]').click()
    avance(mat, 40, 0, 1)
    hoja.locator('#med-fin').click()
    p.evaluate("document.querySelector('[data-view=metas]').click()")
    expect(p.locator('.mt-card [data-med-ruta]')).to_have_count(0)
    assert p.evaluate("""id=>{
        const L=est.ruta(id).sesiones;
        while(L.length<300) L.push({...L[0],id:crypto.randomUUID()});
        const antes=JSON.stringify(L);
        try { est.sesionCrear(id,{min:10}); }
        catch (e) { return e.message.includes('300') && antes===JSON.stringify(L); }
        return false;
    }""", mat)
    assert not errores, errores
    print(ancho, 'Avance rápido, sesión personal, historial y deshacer verificados', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw, pw.chromium.launch(executable_path=which('chromium')) as browser:
        for ancho in [320, 1280]:
            probar(browser, ancho)
