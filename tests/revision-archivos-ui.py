"""Lector de PDF dividido en partes. Todo el material, la sesión y la red se simulan."""
from base64 import b64encode
import json
from pathlib import Path
from shutil import which
from urllib.parse import parse_qs, urlsplit

import fitz
from playwright.sync_api import expect, sync_playwright


ROOT = Path(__file__).resolve().parents[1]
CUENTA = '00000000-0000-4000-8000-000000000003'
MODULOS = {
    '/revision-estudio.mjs', '/revision-pdf.mjs', '/plan-avisos.mjs',
    '/vendor/pdfjs/pdf.min.mjs', '/vendor/pdfjs/pdf.worker.min.mjs',
}
INDICE = {
    'titulo': 'Biblioteca de prueba', 'inicio': 1, 'fin': 3,
    'archivos': [{'nombre': 'Libro de figuras', 'tipo': 'Libro', 'formato': 'pdf',
                  'partes': ['libro-00', 'libro-01'], 'start': 1, 'end': 3, 'tema': 'Texto'}],
    'grupos': [{'icono': '2', 'nombre': 'Figuras', 'detalle': 'Práctica', 'ids': ['L2.1']}],
    'secciones': [{'id': 'L2.1', 'name': 'Colores', 'start': 2, 'end': 3,
                   'ex': [{'n': 1, 'label': '2-1', 'p': 2, 'x': .18, 'y': .3},
                          {'n': 2, 'label': '2-2', 'p': 3, 'x': .18, 'y': .3}]}],
}


def material():
    # El color del centro identifica la página renderizada incluso si se cambia la escala.
    with fitz.open() as pdf:
        for i, texto in enumerate(['Portada', '2-1. Identifica el color.', '2-2. Dibuja la figura.']):
            pagina = pdf.new_page(width=400, height=600)
            pagina.insert_text((72, 191), texto, fontsize=11)
            color = [(1, 0, 0), (0, 1, 0), (0, 0, 1)][i]
            pagina.draw_rect(fitz.Rect(120, 220, 280, 380), color=color, fill=color)
        datos = pdf.tobytes()
    # El primer trozo tiene relleno en base64. Hay que decodificar antes de concatenar.
    corte = len(datos) // 6 * 3 + 1
    return {
        'indice55': b64encode(json.dumps(INDICE, ensure_ascii=False).encode()).decode(),
        'libro-00': b64encode(datos[:corte]).decode(),
        'libro-01': b64encode(datos[corte:]).decode(),
    }


def probar(browser, ancho):
    datos, pedidos, errores = material(), [], []
    ctx = browser.new_context(viewport={'width': ancho, 'height': 820}, has_touch=True,
                              is_mobile=True, timezone_id='America/Caracas', service_workers='block')

    def responder(r):
        url = urlsplit(r.request.url)
        if url.netloc == 'app.test' and url.path == '/':
            return r.fulfill(body=(ROOT / 'index.html').read_bytes(), content_type='text/html')
        if url.netloc == 'app.test' and url.path in MODULOS:
            return r.fulfill(body=(ROOT / url.path[1:]).read_bytes(), content_type='text/javascript')
        if url.path == '/rest/v1/estudio_material':
            q = parse_qs(url.query)
            assert r.request.headers.get('authorization') == 'Bearer ' + CUENTA
            assert q['user_id'] == ['eq.' + CUENTA] and q['curso'] == ['eq.demo']
            clave = q['clave'][0].removeprefix('eq.')
            pedidos.append(clave)
            if clave == 'libro-01' and pedidos.count(clave) == 1:
                return r.fulfill(json=[])
            return r.fulfill(json=[{'contenido': datos[clave]}] if clave in datos else [])
        return r.fulfill(json=[] if '/rest/v1/' in url.path else {})

    # La interceptación del contexto también cubre las peticiones del worker de PDF.js.
    ctx.route('**/*', responder)
    p = ctx.new_page()
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.clock.set_fixed_time('2026-09-10T09:00:00-04:00')
    sesion = json.dumps({'uid': CUENTA, 'access_token': CUENTA, 'expires_at': 4102444800000})
    p.add_init_script('localStorage.setItem("habit-auth",' + json.dumps(sesion) + ')')
    p.goto('https://app.test/?v=estudio')
    p.evaluate("""() => {
        const r = est.crear({materiaNombre:'Figuras',nombre:'Colores',fecha:'2026-09-14',
          metaTipo:'ambas',metaEj:2,meta:{min:80},temas:[{t:'Colores'}],
          config:{horaPref:'10:00',minDia:40,bloqueMin:40,vispera:'normal',repasos:false}});
        state.enfoque.revisionEstudio = {demo:{nombre:'Figuras',ruta:r.id,total:2,
            indice:'indice55',mod:Date.now(),hechos:{}}};
        save(); renderAll();
    }""")
    lector = p.locator('revision-privada')
    estudio = p.locator('#view-estudio [data-revisar=demo]')
    imagen = lector.locator('.hoja img')
    marca = lector.locator('.hoja .marca')

    def comprobar_pagina(numero, ejercicio=False):
        expect(imagen).to_be_visible(timeout=20000)
        pixel = imagen.evaluate("""img => {
            const c = document.createElement('canvas'), ctx = c.getContext('2d');
            ctx.drawImage(img, img.naturalWidth/2, img.naturalHeight/2, 1, 1, 0, 0, 1, 1);
            return Array.from(ctx.getImageData(0,0,1,1).data).slice(0,3);
        }""")
        assert pixel[numero - 1] > 200 and sum(pixel) < 330, (numero, pixel)
        if ejercicio:
            expect(lector.locator('header')).to_contain_text(f'2-{numero - 1}')
            expect(marca).to_be_visible()
        else:
            expect(marca).to_have_count(0)
            expect(lector.locator('#ri-pag')).to_have_value(str(numero))

    estudio.click()
    continuar = lector.locator('[data-a=seguir]')
    expect(continuar).to_be_visible()
    assert pedidos == ['indice55'], pedidos
    expect(lector.locator('[data-a=evaluacion]')).to_have_count(0)
    continuar.click()
    lector.get_by_role('button', name='Reintentar').click()
    comprobar_pagina(2, ejercicio=True)
    assert 'libro-00' in pedidos and pedidos.count('libro-01') >= 2, pedidos
    lector.locator('[data-a=hecho]').click()
    expect(lector.locator('[data-a=hecho]')).to_have_attribute('aria-pressed', 'true')
    lector.locator('[data-a=sig]').click()
    comprobar_pagina(3, ejercicio=True)
    expect(lector.locator('[data-a=hecho]')).to_have_attribute('aria-pressed', 'false')
    lector.locator('[data-a=inicio]').click()
    lector.locator('[data-a=archivos]').click()
    libro = lector.locator('[data-archivo="0"]')
    expect(libro).to_contain_text('Libro de figuras')
    libro.click()
    comprobar_pagina(1)
    campo = lector.locator('#ri-pag')
    campo.fill('3')
    campo.press('Enter')
    comprobar_pagina(3)
    expect(lector.locator('[data-a=masPagina]')).to_be_disabled()
    lector.locator('[data-a=cerrar]').click()
    expect(lector).to_have_count(0)
    expect(estudio).to_contain_text('1 de 2')
    assert not errores, errores
    print(ancho, 'PDF por partes, reintento, ejercicios resaltados y salto de página verificados', flush=True)
    ctx.close()


if __name__ == '__main__':
    with sync_playwright() as pw, pw.chromium.launch(executable_path=which('chromium')) as browser:
        for ancho in [320, 390]:
            probar(browser, ancho)
