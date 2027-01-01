"""Tarjetas de progreso. Solo imágenes generadas en memoria y Web Share simulado."""
from base64 import b64decode, b64encode
from struct import unpack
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
        state.habits.push({id:'privado',nombre:'Lectura privada',creado:today(),dias:[0,1,2,3,4,5,6],
            beneficios:[],contras:[],horas:['07:15'],modo:'veces',meta:4,unidadCantidad:'páginas'});
        state.log.privado={[today()]:'full'};
        PT.put('reto:activo',{nombre:'Nombre privado',min:1,desde:today(),dias:7,nivel:0,ids:['privado']});
        save(); PT.ir('areas');
        window.copia=JSON.stringify(state.patrones);
        window.dibujos=[];
        const original=CanvasRenderingContext2D.prototype.fillText;
        CanvasRenderingContext2D.prototype.fillText=function(...args){
            dibujos.push(args[0]);return original.apply(this,args);
        };
        window.envios=[];
        Object.defineProperty(navigator,'canShare',{value:({files})=>files?.[0]?.type==='image/png',configurable:true});
        Object.defineProperty(navigator,'share',{value:async obj=>{
            const f=obj.files[0];envios.push({campos:Object.keys(obj),nombre:f.name,tipo:f.type,tamano:f.size});
        },configurable:true});
    }""")
    p.locator('[data-pt-ir=tarjeta]').first.click()
    c = p.locator('#pt-tarjeta canvas')
    expect(c).to_be_visible()
    assert '1 / 1' in c.get_attribute('aria-label')
    assert p.evaluate("!envios.length")
    p.locator('[data-ptt-modo="1"]').click()
    for nombre in ['Cuerpo', 'Intelecto 100', 'Carrera', 'Vida', 'Disciplina', 'Enfoque']:
        assert nombre in c.get_attribute('aria-label')
    p.locator('[data-ptt-pos="0"]').click()
    primero = c.evaluate("c=>Array.from(c.getContext('2d').getImageData(500,286,1,1).data)")
    p.locator('[data-ptt-pos="2"]').click()
    assert primero != c.evaluate("c=>Array.from(c.getContext('2d').getImageData(500,286,1,1).data)")
    c.scroll_into_view_if_needed()
    box = c.bounding_box()
    x = box['x'] + box['width']/2
    p.mouse.move(x,box['y']+box['height']*.75)
    p.mouse.down()
    p.mouse.move(x,box['y']+box['height']*.08,steps=4)
    p.mouse.up()
    expect(p.locator('[data-ptt-pos="0"]')).to_have_attribute('aria-pressed','true')
    foto = p.locator('#ptt-foto')
    foto.set_input_files({'name':'nombre.png','mimeType':'image/png','buffer':b'no es PNG'})
    expect(p.locator('#ptt-aviso')).to_contain_text('Elige una imagen')
    dato = p.evaluate("""() => {
        const c=document.createElement('canvas'),g=c.getContext('2d');
        g.fillStyle='rgb(213, 11, 150)';g.fillRect(0,0,c.width,c.height);
        return c.toDataURL('image/png').split(',')[1];
    }""")
    foto.set_input_files({'name':'foto-privada.png','mimeType':'image/png','buffer':b64decode(dato)})
    expect(p.locator('#ptt-quitar')).to_be_visible()
    assert c.evaluate("c=>Array.from(c.getContext('2d').getImageData(2,2,1,1).data)") == [213,11,150,255]
    assert p.evaluate("!envios.length && JSON.stringify(state.patrones)===copia")
    assert p.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
    with p.expect_download() as img:
        p.locator('#ptt-bajar').click()
    png = img.value.path().read_bytes()
    assert png.startswith(b'\x89PNG') and unpack('>II',png[16:24])==(1080,1920)
    assert c.evaluate("""async(c,data)=>{
        const bytes=Uint8Array.from(atob(data),x=>x.charCodeAt(0));
        const img=await createImageBitmap(new Blob([bytes],{type:'image/png'}));
        const copy=document.createElement('canvas');
        copy.width=img.width;copy.height=img.height;
        copy.getContext('2d').drawImage(img,0,0);
        const pixels=x=>new Uint32Array(x.getContext('2d').getImageData(0,0,c.width,c.height).data.buffer);
        const a=pixels(c),b=pixels(copy);
        return a.every((v,i)=>v===b[i]);
    }""",b64encode(png).decode())
    p.locator('#ptt-share').click()
    assert p.evaluate('envios') == [{'campos':['files'],'nombre':'mi-progreso-2026-03-15.png',
                                      'tipo':'image/png','tamano':len(png)}]
    p.locator('#ptt-quitar').click()
    expect(p.locator('#ptt-quitar')).to_be_hidden()
    assert c.evaluate("c=>Array.from(c.getContext('2d').getImageData(2,2,1,1).data)") != [213,11,150,255]
    p.evaluate("delete navigator.canShare; delete navigator.share; PT.ir('reto')")
    p.locator('#ptr-compartir').click()
    expect(p.locator('[data-ptt-modo="2"]')).to_have_attribute('aria-pressed','true')
    assert '1 / 7' in c.get_attribute('aria-label')
    expect(p.locator('#ptt-bajar')).to_be_enabled()
    expect(p.locator('#ptt-share')).to_be_hidden()
    assert p.evaluate("!/(privad|07:15)/i.test(JSON.stringify(dibujos)) && JSON.stringify(state.patrones)===copia")
    assert not errores, errores
    print(ancho, 'Tarjeta, datos, privacidad, arrastre, foto y PNG verificados', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw, pw.chromium.launch(executable_path=which('chromium')) as browser:
        for ancho in [320,390,1280]:
            probar(browser, ancho)
