"""Dos perfiles de navegador de la misma cuenta. API de la app simulada, sin Google."""
import json
from pathlib import Path
from shutil import which
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
APP = 'https://app.test/?v=tareas'
UID = '00000000-0000-4000-8000-000000000001'


def probar(browser):
    fila, errores, filtros = {}, [], []
    revision = 0

    def api(r):
        nonlocal revision
        req = r.request
        url = urlsplit(req.url)
        if req.url == APP:
            return r.fulfill(body=HTML, content_type='text/html')
        if url.path != '/rest/v1/estados':
            return r.fulfill(json=[] if '/rest/v1/' in url.path else {})
        assert req.headers['authorization'] == 'Bearer simulada'
        if req.method == 'POST':
            assert req.post_data_json['user_id'] == UID
            revision += 1
            fila.update(req.post_data_json, updated_at=f'2026-12-15T15:00:00.{revision:03}Z')
        else:
            query = parse_qs(url.query)
            assert query['user_id'] == ['eq.' + UID]
            if 'updated_at' in query:
                filtros.append(query['updated_at'][0])
                if filtros[-1] == 'neq.' + fila.get('updated_at', ''):
                    return r.fulfill(json=[])
        return r.fulfill(json=[fila] if fila else [])

    def abrir(ancho):
        p = browser.new_page(viewport={'width': ancho, 'height': 850}, service_workers='block',
                             has_touch=ancho < 600, timezone_id='America/Caracas')
        p.on('pageerror', lambda e: errores.append(str(e)))
        p.route('**/*', api)
        p.clock.install(time='2026-12-15T15:00:00Z')
        p.clock.pause_at('2026-12-15T15:00:01Z')
        sesion = json.dumps(dict(uid=UID, access_token='simulada', expires_at=4102444800000))
        p.add_init_script('localStorage.setItem("habit-auth",' + json.dumps(sesion) + ')')
        p.goto(APP)
        p.clock.run_for(2000)
        expect(p.locator('#sync')).to_contain_text('Guardado en la nube')
        return p

    movil = abrir(390)
    laptop = abrir(1366)
    entrada = laptop.locator('#tadd-input')
    entrada.fill('Un borrador de la laptop')
    movil.locator('#tadd-input').fill('Una tarea desde el teléfono')
    movil.locator('#tadd-input').press('Enter')
    movil.clock.run_for(2000)
    expect(movil.locator('#sync')).to_contain_text('Guardado en la nube')
    laptop.clock.run_for(8000)
    expect(laptop.locator('[data-task]')).to_have_count(1)
    expect(laptop.locator('[data-task]')).to_contain_text('Una tarea desde el teléfono')
    expect(entrada).to_have_value('Un borrador de la laptop')
    expect(entrada).to_be_focused()
    laptop.clock.run_for(8000)
    assert filtros and filtros[-1].startswith('neq.')
    assert not errores, errores
    print('Teléfono → laptop sin recargar, con borrador y consulta incremental', flush=True)


if __name__ == '__main__':
    with sync_playwright() as pw:
        with pw.chromium.launch(executable_path=which('chromium')) as browser:
            probar(browser)
