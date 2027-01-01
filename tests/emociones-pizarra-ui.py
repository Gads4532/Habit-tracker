"""Emociones y pizarras en Chromium, sin conectarse a servicios reales."""
import json
from pathlib import Path
from shutil import which

from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
APP = 'https://app.test/?v=emociones'
CAMPOS = {
    'sentimiento': 'Sentí tristeza y alivio',
    'motivo': 'Cambié de equipo',
    'accion': 'Hablar con mi compañera',
    'solucion': 'Acordamos reunirnos los viernes',
}


def comprobar_privacidad(p):
    # Simular un destino de Notion solo al construir la cola, sin ejecutar envíos.
    # La pizarra normal sirve de control para evitar pasar con la integración apagada.
    cola = p.evaluate("""() => {
        const previo = auth, clave = 'rumbo-notion-cuenta:prueba';
        auth = {uid:'prueba'};
        localStorage.setItem(clave, JSON.stringify({connected:true, config:{
            pageId:'abcdefabcdefabcdefabcdefabcdefab'
        }}));
        try { return ntaOpc.lista(); }
        finally { auth = previo; localStorage.removeItem(clave); }
    }""")
    assert [x['tit'] for x in cola if x['tipo'] == 'pizarras'] == ['Mapa base'], cola
    resumen = p.evaluate("cons._t.ia('ver_estado')")
    assert resumen['pizarras'] == ['Mapa base']
    visibles = json.dumps([cola, resumen], ensure_ascii=False)
    for texto in [*CAMPOS.values(), 'Mi reflexión privada']:
        assert texto not in visibles


def probar(browser, ancho):
    movil = ancho < 600
    p = browser.new_page(viewport={'width': ancho, 'height': 820}, is_mobile=movil,
                         has_touch=movil, timezone_id='America/Caracas',
                         service_workers='block', reduced_motion='reduce')
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url == APP else r.fulfill(json={}))
    p.clock.set_fixed_time('2026-12-15T16:00:00Z')
    p.add_init_script("""localStorage.setItem('habit-solo-local','1');
        if (!localStorage.getItem('habit-tracker-v1')) {
            localStorage.setItem('habit-tracker-v1', JSON.stringify({enfoque:{pizarras:[
                {id:'ideas', nombre:'Mapa base', cambiado:Date.now(), els:[
                    {id:'nota1', t:'nota', txt:'Mi texto', x:0, y:0, w:190, h:120, c:2}
                ]}
            ]}}));
        }""")

    def pulsar(boton):
        boton.tap() if movil else boton.click()

    p.goto(APP)
    panel = p.locator('#view-emociones')
    lienzo = p.locator('#view-pizarra')
    abrir = panel.locator('[data-emo-pizarra]')
    soltar = panel.locator('[data-emo-desvincular]')
    titulo = lienzo.locator('#pz-name')
    volver = lienzo.locator('#pz-back')

    def recargar_registro():
        p.reload()
        if ancho < 850:
            pulsar(panel.locator('#emo-tab-historial'))
        pulsar(panel.locator('[data-emo-ver]'))
        expect(abrir).to_be_visible()

    for clave, texto in CAMPOS.items():
        panel.locator('#emo-' + clave).fill(texto)
    pulsar(panel.locator('#emo-guardar'))
    pulsar(abrir)
    pulsar(panel.locator('#emo-crear-pizarra'))
    expect(titulo).to_be_visible()
    expect(lienzo.locator('#pz-g .nt')).to_have_count(4)
    for texto in CAMPOS.values():
        expect(lienzo.locator('#pz-g')).to_contain_text(texto)
    titulo.fill('Mi reflexión privada')
    titulo.press('Enter')
    pulsar(volver)
    expect(panel).to_be_visible()
    expect(abrir).to_be_visible()
    recargar_registro()
    pulsar(abrir)
    expect(titulo).to_have_value('Mi reflexión privada')
    expect(lienzo.locator('#pz-g .nt')).to_have_count(4)
    assert p.evaluate("""state.pizarrasEmociones.length === 1 &&
        state.pizarrasEmociones[0].privadaEmociones &&
        state.pizarrasEmociones[0].id === state.emociones[0].pizarraId""")
    comprobar_privacidad(p)
    pulsar(volver)

    # Quitar el enlace deja intactos los dos datos originales, incluso al recargar.
    pulsar(soltar)
    recargar_registro()
    expect(soltar).to_be_hidden()
    assert p.evaluate('!state.emociones[0].pizarraId')
    assert p.evaluate("state.pizarrasEmociones[0].nombre") == 'Mi reflexión privada'
    pulsar(abrir)
    pulsar(panel.locator('[data-emo-vincular]').filter(has_text='Mapa base'))
    expect(titulo).to_have_value('Mapa base')
    expect(lienzo.locator('#pz-g .nt')).to_have_text('Mi texto')
    pulsar(volver)
    recargar_registro()
    assert p.evaluate("state.emociones[0].pizarraId === 'ideas'")
    pulsar(abrir)
    expect(titulo).to_have_value('Mapa base')
    comprobar_privacidad(p)
    pulsar(volver)
    expect(panel).to_be_visible()
    assert panel.evaluate('e => e.scrollWidth <= e.clientWidth + 1')
    assert not errores, errores
    p.close()
    print(ancho, 'pizarra privada, regreso, recarga, desvinculación y selección de una existente', flush=True)


if __name__ == '__main__':
    with sync_playwright() as pw:
        with pw.chromium.launch(executable_path=which('chromium')) as browser:
            for ancho in (1366, 320, 390):
                probar(browser, ancho)
