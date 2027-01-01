"""Usuarios ficticios. El intercambio de Círculo es explícito y no usa cuentas externas."""
from pathlib import Path
from shutil import which
import json
from base64 import b64decode

from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
APP = 'https://app.test/?v=patrones'


def miembro(browser, apodo, ancho):
    p = browser.new_page(viewport={'width': ancho, 'height': 820}, service_workers='block',
                         timezone_id='America/Caracas', color_scheme='dark' if ancho < 390 else 'light',
                         is_mobile=True, has_touch=True, accept_downloads=True)
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url.startswith(APP) else r.fulfill(json={}))
    p.set_default_timeout(7000)
    p.add_init_script("localStorage.setItem('habit-solo-local','1')")
    p.clock.set_fixed_time('2026-03-15T10:35:12-04:00')
    p.goto(APP)
    p.evaluate("""() => {
      state.nombre='Privado';
      state.habits.push({id:'privado',nombre:'Lectura',creado:today(),dias:[0,1,2,3,4,5,6],
        beneficios:['Solo para mí'],contras:[],horas:['07:15'],modo:'veces',meta:4,unidadCantidad:'páginas'});
      state.log.privado={[today()]:'full'};
      save();
      PT.ir('comunidad');
    }""")
    p.locator('#pt-comunidad [name=alias]').fill(apodo)
    p.locator('#pt-comunidad [type=submit]').click()
    return p


def pulsar(p, k):
    p.locator(f'#pt-comunidad [data-cir="{k}"]').first.click()


def crear(p, tipo):
    p.locator(f'#pt-comunidad [data-cir=crear][data-val="{tipo}"]').click()


def codigo(p):
    pulsar(p, 'preparar')
    s = p.locator('#cir-codigo').input_value()
    assert all(x not in s for x in ('Privado', 'privado', 'Solo para mí', '07:15'))
    assert p.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
    return s


def recibir(p, s):
    pulsar(p, 'recibir')
    p.locator('#pt-comunidad [name=codigo]').fill(s)
    p.locator('#pt-comunidad [type=submit]').click()


def probar(browser):
    a = miembro(browser, 'Nube', 320)
    b = miembro(browser, 'Mar', 390)
    errores = []
    for p in (a, b):
        p.on('pageerror', lambda e: errores.append(e.stack))
    pulsar(a, 'fotos')
    a.locator('#pt-comunidad [name=texto]').fill('Archivo local de fotos')
    img = a.evaluate("document.createElement('canvas').toDataURL('image/png').split(',')[1]")
    archivo = {'name': 'ejemplo.png', 'mimeType': 'image/png', 'buffer': b64decode(img)}
    fotos = a.locator('#pt-comunidad [name=fotos]')
    enviar = a.locator('#pt-comunidad [type=submit]')
    fotos.set_input_files([archivo] * 5)
    enviar.click()
    expect(a.locator('#cir-estado')).to_contain_text('cuatro')
    fotos.set_input_files({**archivo, 'buffer': b'no es una imagen'})
    enviar.click()
    expect(a.locator('#cir-estado')).to_contain_text('válidas')
    fotos.set_input_files([archivo] * 4)
    enviar.click()
    expect(a.locator('#cir-fotos img')).to_have_count(4)
    with a.expect_download() as foto:
        pulsar(a, 'guardar-fotos')
    raw = foto.value.path().read_bytes()
    contenido = json.loads(raw)
    assert len(raw) < 850000 and all(x.startswith('data:image/jpeg;base64,') for x in contenido['fotos'])
    assert b'Solo para' not in raw and b'ejemplo.png' not in raw
    pulsar(b, 'recibir')
    f = {'name': 'fotos.json', 'mimeType': 'application/json', 'buffer': raw}
    b.locator('#cir-archivo').set_input_files({**f, 'buffer': json.dumps({**contenido, 'fotos':['data:image/svg+xml;base64,aA==']}).encode()})
    expect(b.locator('#cir-estado')).to_contain_text('No se pudo leer')
    b.locator('#cir-archivo').set_input_files(f)
    expect(b.locator('#cir-fotos img')).to_have_count(4)
    for p in (a, b):
        pulsar(p, 'inicio')
        assert p.evaluate("!JSON.stringify(state).includes('Archivo local de fotos') && !PT.keys('circulo:m:').length")
    crear(a, 'perfil')
    alias = codigo(a)
    with a.expect_download() as descarga:
        pulsar(a, 'archivo')
    assert descarga.value.path().read_text() == alias
    pulsar(b, 'recibir')
    b.locator('#cir-archivo').set_input_files({'name': 'ejemplo.json', 'mimeType': 'application/json',
                                               'buffer': alias.encode()})
    expect(b.locator('[data-cir=aceptar]')).to_be_visible()
    assert not b.evaluate('PT.keys("circulo:amigo:").length')
    pulsar(b, 'aceptar')
    assert b.evaluate('PT.keys("circulo:amigo:").length') == 1
    recibir(b, alias)
    expect(b.locator('#cir-estado')).to_contain_text('ya se recibió')
    pulsar(b, 'inicio')
    recibir(b, '{"app":"circulo-1","autor":"<img src=x onerror=alert()>"}')
    expect(b.locator('[data-cir=aceptar]')).to_have_count(0)
    expect(b.locator('#cir-estado')).to_contain_text('inválido')
    pulsar(b, 'inicio')
    pulsar(a, 'inicio')
    crear(a, 'habito')
    a.locator('#pt-comunidad [type=submit]').click()
    plantilla = json.loads(codigo(a))
    assert plantilla['t'] == a.evaluate('state.habits[0].nombre') and plantilla['cantidad'] == 4 and plantilla['unidad'] == 'páginas', plantilla
    pulsar(a, 'inicio')
    crear(a, 'encuesta')
    a.locator('#pt-comunidad [name=texto]').fill('¿Cuándo <img src=x>?')
    for i, t in enumerate(['Esta semana', 'El mes próximo']):
        a.locator('#pt-comunidad [name=op]').nth(i).fill(t)
    a.locator('#pt-comunidad [type=submit]').click()
    encuesta = codigo(a)
    recibir(b, encuesta)
    pulsar(b, 'aceptar')
    expect(b.locator('#pt-comunidad article img')).to_have_count(0)
    pulsar(b, 'votar')
    voto = codigo(b)
    assert 'Cuándo' not in voto
    pulsar(a, 'inicio')
    recibir(a, voto)
    pulsar(a, 'aceptar')
    expect(a.locator('#pt-comunidad article').filter(has_text='¿Cuándo')).to_contain_text('1 voto')
    a.locator('#cir-ranking summary').click()
    crear(a, 'puntos')
    puntos = codigo(a)
    assert json.loads(puntos)['p'] == 100
    with a.expect_download() as imagen:
        pulsar(a, 'imagen')
    assert imagen.value.path().read_bytes().startswith(b'\x89PNG')
    pulsar(b, 'inicio')
    recibir(b, puntos)
    pulsar(b, 'aceptar')
    b.locator('#cir-ranking summary').click()
    expect(b.locator('#cir-ranking')).to_contain_text('100/100')
    pulsar(a, 'inicio')
    a.locator('#cir-ranking summary').click()
    pulsar(a, 'salir')
    retiro = codigo(a)
    recibir(b, retiro)
    pulsar(b, 'aceptar')
    b.locator('#cir-ranking summary').click()
    expect(b.locator('#cir-ranking')).not_to_contain_text('100/100')
    pulsar(a, 'inicio')
    a.evaluate("""PT.put('reto:activo', {nombre:'Mi reto',min:1,desde:today(),
        dias:20,nivel:1,ids:['privado']})""")
    crear(a, 'reto')
    reto = codigo(a)
    assert 'ids' not in json.loads(reto)
    recibir(b, reto)
    pulsar(b, 'aceptar')
    pulsar(b, 'unir')
    expect(b.locator('#pt-comunidad [name=ids]')).to_have_count(1)
    b.locator('#pt-comunidad [name=ids]').check()
    b.locator('#pt-comunidad [type=submit]').click()
    expect(b.locator('#ptr-avance')).to_have_text('1 de 20 días')
    b.evaluate("PT.ir('comunidad')")
    b.locator('#pt-comunidad summary').first.click()
    pulsar(b, 'bloquear')
    pulsar(b, 'confirmar')
    expect(b.locator('#pt-comunidad article')).to_have_count(0)
    recibir(b, alias)
    expect(b.locator('#cir-estado')).to_contain_text('bloqueado')
    assert not errores, errores
    print('Dos perfiles. Archivo, privacidad, plantilla, votación, puntos, imagen, bloqueo y entradas inválidas OK.')


if __name__ == '__main__':
    with sync_playwright() as pw, pw.chromium.launch(executable_path=which('chromium')) as browser:
        probar(browser)
