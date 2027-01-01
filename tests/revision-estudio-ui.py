"""Lector de ejercicios con cuenta, índice y páginas ficticios. Todo el tráfico se simula."""
from base64 import b64encode
import json
from pathlib import Path
from shutil import which
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright


ROOT = Path(__file__).resolve().parents[1]
APP = 'https://app.test/?v=estudio'
CUENTA = '00000000-0000-4000-8000-000000000001'
INDICE = {
    'titulo': 'Ejercicios de prueba', 'autor': 'Prueba', 'inicio': 12, 'fin': 13,
    'plan': 'Álgebra', 'capitulos': {'1': 'Rectas'},
    'grupos': [{'icono': '1', 'nombre': 'Álgebra', 'detalle': 'Primer parcial', 'ids': ['1.1']}],
    'secciones': [{'id': '1.1', 'name': 'Pendientes', 'start': 12, 'end': 13,
                   'ex': [{'n': 1, 'p': 12, 'x': .10, 'y': .20},
                          {'n': 2, 'p': 13, 'x': .10, 'y': .20}]}],
}


def probar(browser, ancho):
    errores = []
    p = browser.new_page(viewport={'width': ancho, 'height': 820}, has_touch=ancho<600, is_mobile=ancho<600,
                         timezone_id='America/Caracas', service_workers='block')
    p.set_default_timeout(20000)
    p.on('pageerror', lambda e: errores.append(str(e)))
    # Dos páginas de distinto ancho para comprobar qué ejercicio se abrió al volver.
    imagenes = p.evaluate("""() => [12,13].map((pagina,i) => {
        const c = document.createElement('canvas'), ctx = c.getContext('2d');
        c.width = 300 + pagina; c.height = 440;
        ctx.fillStyle = 'white'; ctx.fillRect(0,0,c.width,c.height);
        ctx.fillStyle = 'black'; ctx.font = '16px sans-serif';
        ctx.fillText((i+1) + '. Halla la pendiente de y = ' + (i+2) + 'x.',32,100);
        return c.toDataURL('image/png').split(',')[1];
    })""")

    def responder(r):
        url = urlsplit(r.request.url)
        if url.netloc == 'app.test' and url.path == '/':
            return r.fulfill(body=(ROOT / 'index.html').read_bytes(), content_type='text/html')
        if url.netloc == 'app.test' and url.path in ('/revision-estudio.mjs', '/plan-avisos.mjs'):
            return r.fulfill(body=(ROOT / url.path[1:]).read_bytes(), content_type='text/javascript')
        if url.path == '/rest/v1/estudio_material':
            q = parse_qs(url.query)
            assert r.request.headers.get('authorization') == 'Bearer ' + CUENTA
            assert q['user_id'] == ['eq.' + CUENTA] and q['curso'] == ['eq.demo']
            clave = q['clave'][0].removeprefix('eq.')
            if clave == 'indice':
                contenido = b64encode(json.dumps(INDICE, ensure_ascii=False).encode()).decode()
            elif clave in ('p12', 'p13'):
                contenido = imagenes[int(clave[-2:]) - 12]
            else:
                return r.fulfill(json=[])
            return r.fulfill(json=[{'contenido': contenido}])
        return r.fulfill(json=[] if '/rest/v1/' in url.path else {})

    p.route('**/*', responder)
    p.clock.set_fixed_time('2026-09-10T07:00:00-04:00')
    sesion = json.dumps({'uid': CUENTA, 'access_token': CUENTA, 'expires_at': 4102444800000})
    p.add_init_script('localStorage.setItem("habit-auth",' + json.dumps(sesion) + ')')
    p.goto(APP)
    ruta = p.evaluate("""() => {
        const r = est.crear({materiaNombre:'Álgebra',nombre:'Rectas',fecha:'2026-09-12',
          metaTipo:'ambas',metaEj:2,meta:{min:80},temas:[{t:'Pendientes'}],
          config:{horaPref:'09:00',minDia:40,bloqueMin:40,vispera:'normal',repasos:false}});
        state.enfoque.revisionEstudio = {demo:{nombre:'Álgebra',ruta:r.id,total:2,mod:Date.now(),hechos:{}}};
        save(); renderAll(); est.abrir(r.id);
        return r.id;
    }""")
    p.locator('#eu-medalla').click()
    p.locator('#med-fin').click()

    lector = p.locator('revision-privada')

    def pagina(n):
        expect(lector.locator('header')).to_contain_text(f'Ejercicio {n - 11} · 1.1')
        imagen = lector.locator('.hoja img').first
        expect(imagen).to_be_visible()
        expect(imagen).to_have_js_property('naturalWidth', 300 + n)
        expect(lector.locator('[data-a=hecho]')).to_be_visible()
        assert lector.locator('dialog').evaluate('el => el.scrollWidth <= el.clientWidth + 1')

    def ver_teoria(vista, pendiente):
        marcas = 'state.enfoque.revisionEstudio.demo.hechos'
        antes = p.evaluate(marcas)
        acceso = p.locator(f'#view-{vista} [data-ri-teoria=demo]')
        expect(acceso).to_contain_text('Ver teoría')
        assert acceso.evaluate("""el => el.offsetHeight >= 44 &&
            el.parentElement.scrollWidth <= el.parentElement.clientWidth + 1""")
        acceso.click()
        expect(lector.get_by_role('tab', name='Teoría')).to_have_attribute('aria-selected', 'true')
        # La lectura de ambos ejercicios empieza en la página 12.
        imagen = lector.locator('.hoja img')
        expect(imagen).to_be_visible()
        expect(imagen).to_have_js_property('naturalWidth', 312)
        expect(lector.locator('[data-a=hecho]')).to_be_hidden()
        ejercicio = lector.get_by_role('tab', name='Ejercicio', exact=True)
        ejercicio.click()
        expect(ejercicio).to_have_attribute('aria-selected', 'true')
        pagina(pendiente)
        expect(lector.locator('[data-a=hecho]')).to_have_attribute('aria-pressed', 'false')
        lector.locator('[data-a=cerrar]').click()
        expect(lector).to_have_count(0)
        assert p.evaluate(marcas) == antes

    estudio = p.locator('#view-estudio [data-revisar=demo]')
    expect(estudio).to_contain_text('0 de 2')
    ver_teoria('estudio', 12)
    estudio.click()
    continuar = lector.locator('[data-a=seguir]')
    expect(continuar).to_contain_text('Ej. 1')
    continuar.click()
    pagina(12)
    p.clock.set_fixed_time('2026-09-10T23:59:58.123-04:00')
    lector.locator('[data-a=hecho]').click()
    expect(lector.locator('[data-a=hecho]')).to_have_attribute('aria-pressed', 'true')
    # La fecha que cuenta para el ejercicio puede corregirse, la hora de anotación no.
    # El lector sigue abierto a medianoche. Repetir usa el día local nuevo.
    p.clock.set_fixed_time('2026-09-11T00:01:03.456-04:00')
    lector.locator('[data-a=repetir]').click()
    lector.locator('[data-a=intentos]').click()
    filas = lector.locator('[data-registro]')
    expect(filas).to_have_count(2)
    expect(filas.first).to_contain_text('00:01:03')
    expect(filas.last).to_contain_text('23:59:58')
    expect(filas.first.locator('time')).to_have_attribute('datetime', '2026-09-11T04:01:03.456Z')
    expect(lector.locator('h2 time').first).to_have_attribute('datetime', '2026-09-11')
    filas.first.locator('[data-a=fecha]').click()
    fecha = filas.first.locator('[type=date]')
    expect(fecha).to_have_attribute('max', '2026-09-11')
    fecha.fill('2026-09-10')
    p.clock.set_fixed_time('2026-09-11T00:03:04.123-04:00')
    lector.locator('[data-a=guardarFecha]').click()
    expect(filas.first).to_contain_text('00:01:03')
    expect(filas.first).to_contain_text('00:03:04')
    expect(lector.locator('h2 time')).to_have_attribute('datetime', '2026-09-10')
    p.clock.set_fixed_time('2026-09-11T00:05:06.789-04:00')
    filas.first.locator('[data-a=quitar]').click()
    expect(filas).to_have_count(1)
    lector.locator('#ri-retirados summary').click()
    expect(lector.locator('#ri-retirados')).to_contain_text('00:05:06')
    expect(lector.locator('#ri-retirados')).to_contain_text('00:01:03')
    assert lector.locator('main').evaluate('el => el.scrollWidth <= el.clientWidth + 1')
    lector.locator('[data-a=cerrar]').click()
    expect(lector).to_have_count(0)
    expect(estudio).to_contain_text('1 de 2')
    p.reload()
    p.locator('#view-estudio [data-auditar=demo]').click()
    expect(filas).to_have_count(1)
    expect(filas.first).to_contain_text('23:59:58')
    lector.locator('#ri-retirados summary').click()
    expect(lector.locator('#ri-retirados')).to_contain_text('00:05:06')
    assert p.evaluate("""() => {
      const l=state.registroActividad.filter(x=>x.tipo==='Ejercicio');
      return l.length===4 && new Set(l.map(x=>x.intento)).size===2 &&
        l.every(x=>x.z===240) && l.map(x=>x.accion).join(',')==='Anotado,Anotado,Corregido,Retirado' &&
        new Date(l[1].en).toISOString()==='2026-09-11T04:01:03.456Z' &&
        new Date(l[3].en).toISOString()==='2026-09-11T04:05:06.789Z';
    }""")
    lector.locator('.busqueda').fill('00:05:06')
    expect(filas).to_have_count(0)
    expect(lector.locator('#ri-retirados article')).to_be_visible()
    lector.locator('.busqueda').fill('23:59:58')
    expect(filas).to_have_count(1)
    lector.locator('[data-a=cerrar]').click()
    expect(lector).to_have_count(0)
    p.evaluate("document.querySelector('[data-view=agenda]').click()")
    agenda = p.locator('#view-agenda [data-revisar=demo]')
    expect(agenda).to_contain_text('1 de 2')
    ver_teoria('agenda', 13)
    assert p.evaluate("""id => {
        const marcas = state.enfoque.revisionEstudio.demo.hechos;
        const real = est.real(id);
        return [Object.keys(marcas),marcas['1.1-1']?.d,est.ejInfo(id).hechos,real.ej,real.min];
    }""", ruta) == [['1.1-1'], '2026-09-10', 1, 1, 0]
    agenda.click()
    pagina(13)
    # Una sección de libro cuenta ejercicios sueltos y mantiene la fecha previa.
    lector.locator('[data-a=atras]').click()
    lector.get_by_role('button', name='Marcar todos como hechos').press('Enter')
    expect(lector.locator('.cab')).to_contain_text('2 de 2 hechos')
    assert p.evaluate('id=>[est.real(id).ej,est.real(id).min]',ruta) == [2,0]
    lector.get_by_role('button',name='Deshacer',exact=True).press('Enter')
    expect(lector.locator('.cab')).to_contain_text('1 de 2 hechos')
    assert p.evaluate('id=>[est.real(id).ej,est.real(id).min]',ruta) == [1,0]
    lector.locator('[data-a=cerrar]').click()
    expect(lector).to_have_count(0)
    assert not errores, errores
    print(ancho, 'Teoría, ejercicio pendiente, marca, recarga y continuación desde Agenda verificados', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw, pw.chromium.launch(executable_path=which('chromium')) as browser:
        for ancho in [320, 390, 1280]:
            probar(browser, ancho)
