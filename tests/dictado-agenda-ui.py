"""Dictado desde Agenda con reconocimiento web y puente Android simulados. Sin micrófono real."""
import re
from pathlib import Path
from shutil import which
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


ROOT = Path(__file__).resolve().parents[1]
APP = 'https://app.test/?v=agenda'
WEB = """
    class DictadoPrueba extends EventTarget {
      emitir(tipo, extras={}) {
        const evento=Object.assign(new Event(tipo), extras);
        this.dispatchEvent(evento);
        this['on'+tipo]?.(evento);
      }
      start() {
        window.solicitudes.push(this);
        this.emitir('start');
      }
      abort(){ this.emitir('error',{error:'aborted'}); this.emitir('end') }
      stop(){ this.emitir('end') }
    }
    window.SpeechRecognition=window.webkitSpeechRecognition=DictadoPrueba;
    window.responderVoz=(i, texto, estado)=>{
      const r=window.solicitudes[i];
      if (estado==='ok'){
        const fila=Object.assign([{transcript:texto,confidence:1}],{isFinal:true});
        r.emitir('result',{results:[fila],resultIndex:0});
      } else r.emitir('error',{error:estado==='cancelado'?'aborted':'not-allowed'});
      r.emitir('end');
    };
"""
ANDROID = """
    window.SpeechRecognition=window.webkitSpeechRecognition=undefined;
    window.OrgAndroid={dictar:id=>{window.solicitudes.push(id);return true}};
    window.responderVoz=(i,texto,estado)=>window.opDictado(window.solicitudes[i],texto,estado);
"""


def probar(browser, android):
    ancho = 390 if android else 320
    opciones = {'user_agent': 'Mozilla/5.0 (Android) OrgPersonalAndroid/1.0'} if android else {}
    p = browser.new_page(viewport={'width': ancho, 'height': 820}, has_touch=True, is_mobile=True,
                         timezone_id='America/Caracas', service_workers='block', **opciones)
    p.set_default_timeout(25000)
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))

    def responder(r):
        url = urlsplit(r.request.url)
        if url.netloc == 'app.test' and url.path == '/':
            return r.fulfill(body=(ROOT / 'index.html').read_bytes(), content_type='text/html')
        if url.netloc == 'app.test' and url.path.endswith('.mjs'):
            modulo = ROOT / url.path[1:]
            if modulo.is_file() and modulo.resolve().is_relative_to(ROOT.resolve()):
                return r.fulfill(body=modulo.read_bytes(), content_type='text/javascript')
        return r.fulfill(json={})

    p.route('**/*', responder)
    p.add_init_script("localStorage.setItem('habit-solo-local','1'); window.solicitudes=[]; "
                      + (ANDROID if android else WEB))
    p.clock.set_fixed_time('2026-12-11T14:15:00Z')
    p.goto(APP)
    p.evaluate("""() => {
      Object.assign(state.enfoque.agendaHoy, {
        fecha:today(), organizado:Date.now(), ocultos:['sueno:bajar'], completa:false,
        items:[{id:'leer', tipo:'libre', t:'Leer el capítulo', h:'09:40', min:20, hecho:false}]
      });
      save();
    }""")
    p.reload()
    hoja = p.locator('#sheet-body')
    nota, paso = hoja.locator('#seg-nota'), hoja.locator('#seg-paso')
    micro = hoja.locator('[data-dictar="seg-nota"]')
    micro_paso = hoja.locator('[data-dictar="seg-paso"]')

    def solicitar():
        p.locator('#ag-seguir').tap()
        hoja.locator('[data-seg-abrir="leer"]').tap()
        hoja.locator('[data-seg-resp=evite]').tap()
        expect(micro).to_be_visible()
        expect(micro_paso).to_be_visible()
        expect(hoja.locator('[data-dictar="seg-motivo"]')).to_have_count(0)
        assert hoja.evaluate('el=>el.scrollWidth<=el.clientWidth+1')

    def iniciar(boton):
        i = p.evaluate('window.solicitudes.length')
        boton.tap()
        p.wait_for_function('n=>window.solicitudes.length>n', arg=i)
        assert p.evaluate('window.solicitudes.length') == i + 1
        if android:
            assert p.evaluate("""()=>{
                const ids=window.solicitudes;
                return !!ids.at(-1) && new Set(ids).size===ids.length;
            }""")
        else:
            expect(p.locator('[data-voz-cancelar]:visible')).to_have_count(1)
        return i

    def responder_voz(i, texto='', estado='ok'):
        p.evaluate('args=>window.responderVoz(...args)', [i, texto, estado])

    def registros():
        return p.evaluate("""() => Object.values(state.enfoque.seguimiento?.registros || {})
          .filter(x=>x.dia===today()).map(x=>[x.estado,x.nota,x.paso])""")

    solicitar()
    nota.fill('Primero leí.')
    assert p.evaluate('window.solicitudes.length') == 0
    anterior = iniciar(micro)
    if android:
        responder_voz(anterior, '', 'cancelado')
    else:
        hoja.locator('[data-voz-cancelar]:visible').tap()
    expect(nota).to_have_value('Primero leí.')
    assert registros() == []
    actual = iniciar(micro)
    responder_voz(anterior, 'Resultado de una solicitud cancelada.')
    expect(nota).to_have_value('Primero leí.')
    responder_voz(actual, 'Después me distraje.')
    expect(nota).to_have_value(re.compile(r'^Primero leí\.\s+Después me distraje\.$'))
    assert registros() == [], 'Dictar no guarda una respuesta ni cambia la actividad.'
    nota.fill('Primero leí. Después miré el teléfono.')
    responder_voz(iniciar(micro_paso), 'Volveré a la página cinco.')
    expect(paso).to_have_value('Volveré a la página cinco.')
    expect(nota).to_have_value('Primero leí. Después miré el teléfono.')
    assert registros() == []
    hoja.locator('#seg-ok').tap()
    esperado = [['evite', 'Primero leí. Después miré el teléfono.', 'Volveré a la página cinco.']]
    assert registros() == esperado
    p.reload()
    assert registros() == esperado

    # Una respuesta a una hoja anterior no debe rellenar una nueva con los mismos atributos.
    solicitar()
    tarde = iniciar(micro)
    p.keyboard.press('Escape')
    expect(nota).to_be_hidden()
    solicitar()
    nota.fill('Otro borrador.')
    responder_voz(tarde, 'Transcripción de otra hoja.')
    expect(nota).to_have_value('Otro borrador.')
    responder_voz(iniciar(micro), '', 'error')
    expect(nota).to_have_value('Otro borrador.')
    assert registros() == esperado
    # Una explicación de un hábito pendiente usa su almacenamiento habitual.
    p.keyboard.press('Escape')
    expect(nota).to_be_hidden()
    p.evaluate("""() => {
      state.habits.push({id:'h',nombre:'Practicar',modo:'check',creado:today(),meta:1,
        dias:[0,1,2,3,4,5,6],horas:['10:00'],beneficios:[],contras:[]});
      missForm('h',today());
    }""")
    motivo=p.locator('#msg-dialog #motivo')
    voz=p.locator('#msg-dialog [data-dictar=motivo]')
    expect(voz).to_have_count(1)
    responder_voz(iniciar(voz), 'Una reunión se alargó.')
    expect(motivo).to_have_value('Una reunión se alargó.')
    assert not p.evaluate('state.motivos.h?.[today()]')
    p.locator('#msg-dialog [data-save-motivo]').tap()
    assert p.evaluate('state.motivos.h?.[today()]') == 'Una reunión se alargó.'
    assert not p.evaluate('state.log.h?.[today()]')
    assert not errores, errores
    print(ancho, 'Android' if android else 'Web', 'dictado, cancelación, edición, recarga y respuesta tardía', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw, pw.chromium.launch(executable_path=which('chromium')) as browser:
        for android in (False, True):
            probar(browser, android)
