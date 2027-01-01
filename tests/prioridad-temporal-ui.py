"""Prioridades por fecha en Hábitos y Prioridades. Datos ficticios, solo tráfico local."""
from pathlib import Path
import re
from shutil import which

from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
APP = 'https://app.test/?v='


def preparar(p):
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url.startswith(APP) else r.fulfill(json={}))
    p.add_init_script("localStorage.setItem('habit-solo-local','1')")
    p.clock.set_fixed_time('2026-12-26T15:00:00-04:00')
    p.goto(APP + 'prioridades')
    assert p.evaluate("""() => {
        const base = {modo:'check', meta:1, dias:[0,1,2,3,4,5,6], horas:[], creado:'2026-12-20', icono:'libro'};
        state.habits = [
            {...base,id:'leer',nombre:'Leer un capítulo'},
            {...base,id:'estudio',nombre:'Resolver ejercicios',cat:'estudio'}
        ];
        state.log.estudio = {'2026-12-24':'full'};
        state.enfoque.metas = mtNorm([{id:'libros',t:'Leer diez libros',meta:10,modo:'numero',
            unidad:'libros',inicio:'2026-12-20',fecha:'2027-03-01'}]);
        state.enfoque.profundas = mpNorm([{
            id:'plan', t:'Preparar los exámenes', inicio:'2026-12-20',
            fases:[{id:'uno',t:'Práctica',refs:['estudio'],n:10,fecha:'2027-02-20'}]
        }]);
        return PT.write({
            'metas:g:examen':{id:'examen',t:'Hacer simulacros',a:0,b:4,u:'veces',area:'intelecto',
                              inicio:'2026-12-20',fin:'2027-02-01',vinc:['estudio'],auto:[]},
            'prioridad:destacada':'smart:libros',
            'prioridad:temporal':{desde:'2026-12-27',hasta:'2027-01-30',titulo:'Estudio',
                meta:'profunda:plan',habitos:['estudio'],metas:['profunda:plan','patron:examen']}
        });
    }""")


def comprobar(p, fecha, activa):
    p.clock.set_fixed_time(fecha + 'T15:00:00-04:00')
    p.goto(APP + 'prioridades')
    p.locator('[data-pr-individuales]').click()
    q = p.locator
    expect(q('.pr-widget')).to_have_count(3)
    expect(q('.pr-widget').first).to_have_attribute('data-clave', 'profunda:plan' if activa else 'smart:libros')
    if activa:
        cartel = q('.pr-temporal').first
        expect(cartel).to_be_visible()
        expect(cartel).to_contain_text('Estudio')
        expect(cartel).to_contain_text(re.compile(r'30(?: de |[ ./-])(?:ene|01)|2027-01-30', re.I))
        assert cartel.evaluate("e=>e.scrollWidth<=e.clientWidth+1")
    else:
        expect(q('.pr-temporal:visible')).to_have_count(0)
    p.goto(APP + 'hoy')
    expect(q('#list .habit[data-id]').first).to_have_attribute('data-id', 'estudio' if activa else 'leer')
    if activa:
        expect(q('#list .habit[data-id="estudio"] .hb-prioridad').first).to_be_visible()
    else:
        expect(q('#list .hb-prioridad:visible')).to_have_count(0)
    assert p.evaluate("""() => PT.get('prioridad:destacada')==='smart:libros'
        && state.log.estudio['2026-12-24']==='full' && !state.log.estudio[today()]
        && state.habits.map(h=>h.id).join(',')==='leer,estudio'""")


def comprobar_permanente(p):
    # La tercera meta es independiente de la estrella y de la prioridad temporal.
    assert p.evaluate("""() => {
        state.habits.push({id:'arte',nombre:'Practicar dibujo',creado:'2026-12-20',
            modo:'check',meta:1,dias:[0,1,2,3,4,5,6],horas:[],icono:'libro'});
        state.enfoque.profundas.push(...mpNorm([{id:'taller',t:'Completar un cuaderno',
            inicio:'2026-12-20',fases:[{id:'pintar',t:'Dibujar',refs:['arte'],n:40}]}]));
        return PT.write({'prioridad:permanente':{titulo:'Dibujo',meta:'profunda:taller',
                         habitos:['arte'],metas:['profunda:taller']}});
    }""")
    for fecha in ['2027-01-30', '2027-01-31']:
        p.clock.set_fixed_time(fecha + 'T15:00:00-04:00')
        p.goto(APP + 'prioridades')
        p.locator('[data-pr-individuales]').click()
        q = p.locator
        expect(q('.pr-widget').first).to_have_attribute('data-clave', 'profunda:taller')
        expect(q('.pr-permanente').first).to_be_visible()
        expect(q('.pr-permanente').first).to_contain_text('Dibujo')
        if fecha == '2027-01-30':
            expect(q('.pr-temporal').first).to_be_visible()
            expect(q('.pr-widget').nth(1)).to_have_attribute('data-clave', 'profunda:plan')
        else:
            expect(q('.pr-temporal:visible')).to_have_count(0)
        p.goto(APP + 'hoy')
        expect(q('#list .habit[data-id]').first).to_have_attribute('data-id', 'arte')
        expect(q('#list .habit[data-id="arte"] .hb-prioridad').first).to_be_visible()
        assert p.evaluate("""() => PT.get('prioridad:destacada')==='smart:libros'
            && state.log.estudio['2026-12-24']==='full'""")


def probar(b, ancho):
    p = b.new_page(viewport={'width':ancho,'height':844}, timezone_id='America/Caracas',
                   is_mobile=ancho<600, has_touch=ancho<600, service_workers='block')
    errores = []
    p.on('pageerror', lambda e: errores.append(e.stack))
    preparar(p)
    comprobar(p, '2026-12-26', False)
    comprobar(p, '2026-12-27', True)
    comprobar(p, '2027-01-30', True)
    comprobar(p, '2027-01-31', False)
    comprobar_permanente(p)
    assert not errores, errores
    print(ancho, 'Prioridad temporal inclusiva, orden, meta fijada e historial')
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw, pw.chromium.launch(executable_path=which('chromium')) as browser:
        for ancho in [320, 390, 1280]:
            probar(browser, ancho)
