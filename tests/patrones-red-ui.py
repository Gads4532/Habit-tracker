"""Círculo en línea con datos ficticios. PT.red se sustituye antes de abrir el panel."""
from pathlib import Path
from shutil import which

from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
APP = 'https://app.test/?v=patrones'


def probar(browser, ancho):
    p = browser.new_page(viewport={'width': ancho, 'height': 820}, service_workers='block',
                         timezone_id='America/Caracas', color_scheme='dark' if ancho == 390 else 'light',
                         is_mobile=ancho < 600, has_touch=ancho < 600)
    errores = []
    p.on('pageerror', lambda e: errores.append(e.stack))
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
        const uuid=()=>crypto.randomUUID();
        const yo={id:uuid(),nombre:'Yo',codigo:uuid()}, amiga={id:uuid(),nombre:'Amiga',puntos:75};
        const pub=(x,contenido)=>({id:uuid(),autor:x.id,nombre:x.nombre,fecha:new Date().toISOString(),
            likes:0,like:false,votos:[0,0],voto:-1,contenido});
        const r=window.ficticio={yo:null,mensajes:[],amigos:[],solicitudes:[amiga],bloqueados:[]};
        window.movimientos=[];
        PT.red=async(k,d)=>{
            movimientos.push([k,d]);
            if (k==='perfil')r.yo={...yo,...d};
            if (k==='aceptar'){
                r.amigos.push(amiga);r.solicitudes=[];
                r.mensajes=[pub(amiga,{texto:'<b>Votar</b>',opciones:['Uno','Dos']}),pub(amiga,{texto:'Inválido',opciones:[]}),
                  pub({id:uuid(),nombre:'Ajeno'},{texto:'Oculto'}),pub(amiga,{texto:'Caminar',tipo:'habito',unidad:'km',cantidad:2,min:15})];
            }
            if(k==='ver' && r.amigos.length)r.mensajes.unshift(pub(amiga,{texto:'Mensaje nuevo'}));
            if(k==='like'){const m=r.mensajes.find(m=>m.id===d.id); m.likes=1;m.like=true;}
            if(k==='votar'){const m=r.mensajes.find(m=>m.id===d.id); m.voto=d.voto;m.votos[d.voto]++;}
            if(k==='publicar')r.mensajes.unshift(pub(yo,d.contenido));
            if(k==='borrar')r.mensajes=r.mensajes.filter(m=>m.id!==d.id);
            if(k==='bloquear'){r.bloqueados=[amiga];r.amigos=[];}
            if(k==='salir')r.yo=null;
            return structuredClone(r);
        };
        PT.ir('comunidad');
    }""")
    p.locator('[data-pt-ir="red"]').click()
    red = p.locator('#pt-red')

    def clic(k):
        red.locator(f'[data-red="{k}"]').first.click()

    expect(red.locator('[name=nombre]')).to_be_visible()
    assert p.evaluate("movimientos.length===1 && movimientos[0][0]==='ver'")
    red.locator('[name=nombre]').fill('Mi apodo')
    red.locator('button[type=submit]').click()
    assert p.evaluate("movimientos.at(-1)[1].puntos===null && !movimientos.at(-1)[1].visible")
    clic('aceptar')
    expect(red.locator('article')).to_have_count(2)
    expect(red).to_contain_text('<b>Votar</b>')
    expect(red).not_to_contain_text('Inválido')
    expect(red).not_to_contain_text('Oculto')
    clic('ver')
    expect(red.locator('.ptrd-nuevo')).to_have_count(1)
    clic('like')
    expect(red.locator('[data-red="like"]').first).to_have_attribute('aria-pressed', 'true')
    clic('votar')
    expect(red.locator('[data-red="votar"]').first).to_have_attribute('aria-pressed', 'true')
    clic('escribir')
    expect(red.locator('[name="habito"]')).not_to_be_visible()
    red.locator('[name=tipo]').select_option('encuesta')
    red.locator('[name=texto]').fill('¿Qué día?')
    red.locator('[name=op]').nth(0).fill('Martes')
    red.locator('[name=op]').nth(1).fill('Jueves')
    red.locator('button[type=submit]').click()
    expect(red.locator('#ptrd-previa')).to_contain_text('Martes')
    assert p.evaluate("!movimientos.some(([k])=>k==='publicar')")
    clic('editar')
    expect(red.locator('[name=texto]')).to_have_value('¿Qué día?')
    red.locator('button[type=submit]').click()
    clic('publicar')
    assert p.evaluate("movimientos.at(-1)[1].contenido.opciones.length===2")
    assert p.evaluate("!/(Privado|Solo para mí|Lectura|07:15)/.test(JSON.stringify(movimientos))")
    assert p.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
    clic('borrar')
    clic('confirmar')
    expect(red).not_to_contain_text('¿Qué día?')
    p.evaluate("""() => {
        PT.put('metas:g:ejemplo',{id:'ejemplo',inicio:'2026-03-15',fin:'2026-03-29',area:'cuerpo',
          t:'Correr',a:1,b:20,u:'km',auto:[],vinc:[],privado:'No enviar'});
    }""")
    clic('escribir')
    red.locator('[name=tipo]').select_option('meta')
    red.locator('button[type=submit]').click()
    expect(red.locator('#ptrd-previa')).to_contain_text('14 días')
    clic('publicar')
    assert p.evaluate("!JSON.stringify(movimientos.at(-1)).includes('No enviar')")
    p.evaluate("ficticio.mensajes[0].autor=ficticio.amigos[0].id")
    clic('ver')
    clic('meta')
    expect(p.locator('#pt-metas [name=t]')).to_have_value('Correr')
    assert p.evaluate("PT.keys('metas:g:').length===1")
    p.evaluate("PT.ir('red')")
    clic('escribir')
    red.locator('[name=tipo]').select_option('evento')
    red.locator('[name=texto]').fill('Lectura en grupo')
    red.locator('[name=inicio]').fill('2026-03-18T16:30')
    red.locator('button[type=submit]').click()
    expect(red.locator('#ptrd-previa')).to_contain_text('60 min')
    clic('publicar')
    with p.expect_download() as ev:
        clic('evento')
    ics = ev.value.path().read_text()
    assert 'DTSTART:20260318T203000Z' in ics and 'DTEND:20260318T213000Z' in ics and 'SUMMARY:Lectura en grupo' in ics
    clic('escribir')
    red.locator('[name=tipo]').select_option('sugerencia')
    red.locator('[name=texto]').fill('Try meditation')
    red.locator('button[type=submit]').click()
    p.evaluate('''() => Object.defineProperty(window,"Translator",{value:{
        availability:async()=>"available",
        create:async()=>({translate:async t=>t==="Try meditation"?"Prueba la meditación":"Otro",destroy:()=>{}})
    }})''')
    clic('publicar')
    expect(red.locator('article').first).to_contain_text('Sugerencia')
    clic('traducir')
    expect(red.locator('article').first).to_contain_text('Prueba la meditación')
    red.locator('details > summary').first.click()
    clic('bloquear')
    clic('confirmar')
    expect(red.locator('article')).to_have_count(2)
    clic('perfil')
    red.locator('[name=visible]').check()
    red.locator('button[type=submit]').click()
    assert p.evaluate("movimientos.at(-1)[1].puntos===Math.round(PT.resumenReto(today()).puntaje) && movimientos.at(-1)[1].visible")
    clic('perfil')
    clic('salir')
    assert p.evaluate("ficticio.yo!=null")
    clic('confirmar')
    expect(red.locator('[name=nombre]')).to_be_visible()
    assert p.evaluate("ficticio.yo==null && state.habits.some(h=>h.id==='privado')")
    assert not errores, errores
    print(ancho, 'Perfil, amigos, publicaciones, privacidad y salida verificados', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw, pw.chromium.launch(executable_path=which('chromium')) as browser:
        for ancho in [320, 390, 1280]:
            probar(browser, ancho)
