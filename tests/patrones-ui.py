"""Prueba de los planes, calendario por intervalos, perfiles y acceso directo a Patrones."""
from pathlib import Path
from shutil import which
from playwright.sync_api import expect, sync_playwright

HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
APP = 'https://app.test/?v=patrones'


def probar(b, ancho):
    p = b.new_page(viewport={'width': ancho, 'height': 850}, is_mobile=ancho<600, has_touch=ancho<600,
                   timezone_id='America/Caracas', service_workers='block', color_scheme='light')
    errores=[]
    p.on('pageerror', lambda e: (print(e.stack),errores.append(e.stack)))
    p.route('**/*',lambda r:r.fulfill(body=HTML,content_type='text/html') if r.request.url.startswith(APP) else r.fulfill(json={}))
    p.set_default_timeout(10000)
    p.add_init_script("localStorage.setItem('habit-solo-local','1')")
    p.clock.set_fixed_time('2026-03-15T10:35:12-04:00')
    p.goto(APP)
    q=p.locator
    expect(q('#pt-total')).to_have_text('—')
    expect(q('.pt-score')).to_have_accessible_name('Áreas de vida · Sin datos')
    expect(q('.pt-score')).to_have_attribute('title','Áreas de vida · Sin datos')
    expect(q('.pt-hex').first).to_have_accessible_name('Cuerpo · Sin datos')
    expect(q('.pt-hex')).to_have_count(6)
    assert p.evaluate("document.documentElement.dataset.estilo==='luz'")
    q('.pt-hex').first.click()
    expect(q('#pt-explica')).to_be_visible()
    q('#pt-areas button.primary[data-pt-ir=rutina]').click()
    q('#pt-rutina [name=area]').select_option('intelecto')
    q('#pt-rutina [name=ritmo]').select_option('6')
    q('#pt-rutina button.primary').click()
    expect(q('#pt-rutina [data-paso]')).to_have_count(6)
    assert p.evaluate("!state.habits.length && !PT.get('reto:activo')")
    q('#pt-rutina [name=frecuencia]').select_option('intervalo')
    q('#pt-rutina [name=cada]').fill('3')
    q('#pt-rutina [data-paso] summary').first.click()
    q('#pt-rutina [name=cantidad]').first.fill('3')
    assert p.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
    q('#pt-rutina button.primary').click()
    expect(q('#pt-metas')).to_be_visible()
    assert p.evaluate("""() => {
      const h=state.habits[1];
      return h.nombre.includes('3') && h.horas[0]==='07:00' && h.meta===3 && state.habits.length===7 &&
       PT.metasArea().length===2 && PT.get('reto:activo').ids.length===6 &&
       isSched(h,today()) && !isSched(h,'2026-03-16') && isSched(h,'2026-03-18');
    }""")
    p.reload()
    p.evaluate("opAbrirPatrones('reto')")
    expect(q('#pt-reto')).to_be_visible()
    assert p.evaluate("state.habits.length===7 && PT.metasArea().length===2")
    p.evaluate("openForm(state.habits[1])")
    expect(q('#hb-frec-int input')).to_have_value('3')
    p.evaluate("document.getElementById('form-dialog').close();openForm()")
    q('#form input[name=nombre]').fill('Leer')
    q('#pt-sugerir').click()
    expect(q('#hb-meta')).to_have_value('5')
    expect(q('#hb-unidad')).to_have_value('páginas')
    p.evaluate("document.getElementById('form-dialog').close();PT.nuevo({nombre:'Practicar',cantidad:9,unidad:'min',min:9})")
    expect(q('#hb-meta')).to_have_value('9')
    assert p.evaluate("""()=>{const l=structuredClone(state),r=structuredClone(state);l.patrones['alias:a']={mod:10,v:5};r.patrones['alias:b']={mod:11,v:4};r.patrones['alias:a']={mod:12,v:null};
     const m=mergeStates(l,r);return m.patrones['alias:a'].v===null && m.patrones['alias:b'].v===4 && m.habits.length===7;}""")
    p.goto(APP+'&pt=lista')
    expect(q('#pt-lista')).to_be_visible()
    q('#pt-lista summary').first.click()
    q('#pt-toque').check()
    q('#pt-lista [data-pt-marca]').first.click()
    assert p.evaluate("progressOf(state.habits[1],today())===1")
    q('#pt-lista [data-elegir]').first.click()
    q('#pt-lista [name=seccion]').fill('Antes de clase')
    q('#pt-lista form button').click()
    expect(q('#pt-lista h3').first).to_have_text('Antes de clase')
    q('#pt-lista summary').first.click()
    q('[data-filtro=orden]').select_option('2')
    q('[data-mover="1"]').first.click()
    assert p.evaluate("PT.get('lista:orden')[1]===state.habits[1].id")
    p.goto(APP+'&pt=diario')
    expect(q('#pt-diario')).to_be_visible()
    assert not errores,errores
    print(ancho, 'plan de 60 días, perfil, intervalo, sugerencias y acceso desde widget')
    p.close()


with sync_playwright() as pw:
    navegador=pw.chromium.launch(executable_path=which('chromium'),args=['--no-sandbox'])
    for ancho in [320,390,1280]:
        probar(navegador,ancho)
    navegador.close()
