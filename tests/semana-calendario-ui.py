"""Prueba local del calendario semanal con datos de ejemplo y sin red."""
import os
from pathlib import Path
from shutil import which

from playwright.sync_api import expect, sync_playwright


def probar():
    html = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            executable_path=os.getenv('CHROMIUM') or which('chromium'),
            args=['--no-sandbox', '--disable-gpu'])
        page = browser.new_page(timezone_id='America/Caracas', service_workers='block',
                                viewport={'width': 360, 'height': 820})
        errores = []
        page.on('pageerror', lambda e: errores.append(str(e)))
        page.route('**/*', lambda r: r.fulfill(body=html, content_type='text/html')
                   if r.request.resource_type == 'document'
                   else r.fulfill(body='{}', content_type='application/json'))
        page.clock.set_fixed_time('2026-12-27T16:00:00-04:00')
        page.add_init_script("localStorage.setItem('habit-solo-local','1')")
        page.goto('https://app.test/?v=prioridades')
        page.evaluate("""() => {
            state.habits = [{id:'h',nombre:'Ensayo',dias:[0,3],creado:'2026-12-01',
                horas:['10:00'],duracionesHora:{'10:00':30}}];
            state.log.h = {'2026-12-24':'full'};
            state.tareas.items = [
                {id:'a',titulo:'Organizar notas',min:20,hecha:false},
                {id:'b',titulo:'Entregar informe',fecha:'2026-12-28',hora:'10:15',min:40,hecha:false}
            ];
            state.enfoque.planes = [{id:'p',titulo:'Reunión',fecha:'2026-12-29',
                hora:'12:00',min:30,con:'',hecho:false}];
            save();
        }""")
        page.reload()
        loc = page.locator
        loc('[data-pr-semana-visual]').click()
        expect(loc('.sv-tira [data-sv-dia]')).to_have_count(7)
        expect(loc('.sv-lista')).to_have_count(1)
        expect(loc('.sv-mapa')).to_have_count(0)
        assert loc('.sv').evaluate('el=>el.scrollWidth<=el.clientWidth')
        loc('[data-sv-dia="2026-12-28"]').click()
        expect(loc('.sv-alerta').first).to_be_visible()
        descanso = loc('[data-sv-sueno] .sv-fila').first
        expect(descanso).to_be_hidden()
        loc('[data-sv-sueno] summary').click()
        expect(descanso).to_be_visible()
        loc('[data-sv-horas]').click()
        expect(loc('.sv-mapa [data-sv-dia]')).to_have_count(7)
        expect(loc('.sv-tira')).to_have_count(0)
        expect(descanso).to_be_visible()
        loc('[data-sv-sueno] summary').click()
        expect(loc('[data-sv-col="2026-12-28"]')).to_be_visible()
        loc('[data-sv-horas]').click()
        expect(loc('[data-sv-dia="2026-12-28"]')).to_have_attribute('aria-pressed','true')
        loc('.sv-fila').filter(has_text='Entregar informe').click()
        form = loc('#sv-editor')
        expect(form.get_by_role('status')).to_contain_text('Coincide con Ensayo')
        form.locator('[data-sv-hueco]').click()
        expect(form.locator('[name=inicio]')).to_have_value('10:30')
        form.locator('[type=submit]').click()
        expect(form).not_to_be_visible()
        loc('.sv-fila').filter(has_text='Ensayo').click()
        form.locator('[data-sv-elegir="2026-12-29"]').click()
        form.locator('[type=submit]').click()
        expect(form).not_to_be_visible()
        loc('.sv-bandeja summary').click()
        loc('[data-sv-pendiente="a"]').click()
        form.locator('[name=inicio]').fill('14:20')
        form.locator('[type=submit]').click()
        expect(form).not_to_be_visible()
        page.set_viewport_size({'width': 1280, 'height': 900})
        page.goto('https://app.test/?v=caldia&modo=semana')
        expect(loc('.sv-lista')).to_have_count(1)
        expect(loc('.sv-tira')).to_be_visible()
        loc('[data-sv-modo=dia]').click()
        expect(loc('.cd-nav')).to_be_visible()
        loc('[data-sv-modo=semana]').click()
        expect(loc('.sv-lista')).to_have_count(1)
        loc('[data-sv-todos]').click()
        expect(loc('.sv-lista')).to_have_count(7)
        assert page.evaluate("""() => {
            const h=state.habits.find(h=>h.id==='h');
            return !isSched(h,'2026-12-28') && isSched(h,'2026-12-29') &&
                isSched(h,'2026-12-31') && state.log.h['2026-12-24']==='full' &&
                state.tareas.items.find(t=>t.id==='b').hora==='10:30' &&
                state.tareas.items.find(t=>t.id==='a').fecha==='2026-12-29';
        }""")
        loc('.sv-fila').filter(has_text='Reunión').drag_to(loc('[data-sv-col="2026-12-30"] .sv-cab'))
        expect(form.locator('[name=fecha]')).to_have_value('2026-12-30')
        form.locator('[type=submit]').click()
        expect(form).not_to_be_visible()
        expect(loc('.sv-fila').filter(has_text='Reunión')).to_have_count(1)
        assert page.evaluate("state.enfoque.planes.find(p=>p.id==='p').fecha==='2026-12-30'")
        assert not errores, errores
        browser.close()


if __name__ == '__main__':
    probar()
