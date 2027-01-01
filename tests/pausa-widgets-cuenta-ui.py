"""Pausa única de widgets con Android, preferencias y cuenta simulados."""
import json
from pathlib import Path
from runpy import run_path
from shutil import which
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright


agenda = run_path(str(Path(__file__).with_name('agenda-widget-ui.py')))
CUENTA = '00000000-0000-4000-8000-000000000001'
OTRA = '00000000-0000-4000-8000-000000000002'
SOLICITUD = {'para': CUENTA, 'solicitada': 1798721940000}
PUENTE = """
    window.OrgAndroid = {
      inicioTelefono:()=>JSON.stringify({minimalist:true, widgets:true, widgetsColocados:2,
        accesos:true, fijados:[], externos:0, misWidgets:true}),
      verMisWidgets:()=>{}, versionInstalada:()=>'1.0.37',
      estadoFlotante:()=> 'apagado', flotanteContinua:()=>false, canalFlotantePermitido:()=>true,
      widgetsInicioVisibles:()=>sessionStorage.pausa!=='si',
      desactivarWidgets:()=>{
        sessionStorage.llamadas = Number(sessionStorage.llamadas || 0) + 1;
        if (!window.sinEfecto) sessionStorage.pausa = 'si';
      },
      reactivarWidgets:()=>{sessionStorage.pausa='no'},
      agendaTelefono:json=>{
        if (!json) sessionStorage.limpieza='si';
        sessionStorage.agenda=json;
        return true;
      },
      avisosPermitidos:()=>true, canalAgendaPermitido:()=>true, canalActividadPermitido:()=>true,
      canalSuenoPermitido:()=>true, canalDesconexionPermitido:()=>true,
      avisoExacto:()=>true, configurarDesconexion:()=>true, programarAviso:()=>{},
      cancelarAviso:()=>{}, avisoDado:()=>false
    };
"""


def comprobar(browser, uid=CUENTA, android=True, sin_efecto=False):
    errores = []
    fila = {'updated_at': '2026-12-31T12:59:00Z', 'data': {
        'pausaWidgets': dict(SOLICITUD),
        'enfoque': {'agendaHoy': {'fecha': '2026-12-31', 'organizado': 1798721940000, 'items': [
            {'id': 'prueba', 'tipo': 'libre', 't': 'Repasar apuntes', 'h': '11:00', 'min': 30}
        ]}}
    }}

    def responder(r):
        ruta = urlsplit(r.request.url)
        if ruta.path != '/rest/v1/estados':
            return agenda['responder'](r)
        filtros = parse_qs(ruta.query)
        assert filtros['user_id'] == ['eq.' + uid]
        if r.request.method == 'PATCH':
            assert filtros['updated_at'] == ['eq.' + fila['updated_at']]
            fila.update(r.request.post_data_json)
            return r.fulfill(json=[{'updated_at': fila['updated_at']}])
        return r.fulfill(json=[fila])

    p = browser.new_page(viewport={'width': 390, 'height': 820}, has_touch=True, is_mobile=True,
                         timezone_id='America/Caracas', service_workers='block',
                         user_agent='Android OrgPersonalAndroid/1' if android else agenda['CHROME_ANDROID'])
    p.set_default_timeout(7000)
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.route('**/*', responder)
    p.clock.set_fixed_time('2026-12-31T09:00:00-04:00')
    sesion = json.dumps({'uid': uid, 'access_token': uid, 'expires_at': 4102444800000})
    p.add_init_script('localStorage.setItem("habit-auth", ' + json.dumps(sesion) + ')')
    if android:
        p.add_init_script('window.sinEfecto=' + json.dumps(sin_efecto) + ';' + PUENTE)
    p.goto(agenda['APP'], timeout=30000)
    p.wait_for_function('nubeLista && !writing && !dirty')
    if sin_efecto:
        assert p.evaluate('sessionStorage.llamadas && OrgAndroid.widgetsInicioVisibles()')
        assert not fila['data']['pausaWidgets'].get('aplicada')
        assert not p.evaluate('state.pausaWidgets.aplicada')
    elif android and uid == CUENTA:
        assert p.evaluate('sessionStorage.llamadas') == '1', 'No se aplicó una sola pausa'
        assert p.evaluate("!OrgAndroid.widgetsInicioVisibles()")
        assert fila['data']['pausaWidgets']['aplicada'] == p.evaluate('Date.now()')
        assert any(it['id'] == 'prueba' for it in fila['data']['enfoque']['agendaHoy']['items'])
        p.locator('#av-campana').tap()
        expect(p.locator('#mw-todos')).to_have_accessible_name('Reactivar widgets')
        p.locator('#mw-todos').tap()
        assert p.evaluate('OrgAndroid.widgetsInicioVisibles()')
        p.reload()
        p.wait_for_function('nubeLista && !writing && !dirty')
        assert p.evaluate('OrgAndroid.widgetsInicioVisibles() && sessionStorage.llamadas==="1"')
        assert p.evaluate("!sessionStorage.limpieza && sessionStorage.agenda.includes('Repasar apuntes')")
    else:
        assert not p.evaluate('sessionStorage.llamadas')
        assert not fila['data'].get('pausaWidgets', {}).get('aplicada')
        if uid == CUENTA:
            assert fila['data']['pausaWidgets']['solicitada'] == SOLICITUD['solicitada']
    assert not errores, errores
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which('chromium'))
        try:
            comprobar(browser)
            comprobar(browser, sin_efecto=True)
            comprobar(browser, android=False)
            comprobar(browser, uid=OTRA)
            print('Pausa, reactivación, agenda y aislamiento por cuenta verificados')
        finally:
            browser.close()
