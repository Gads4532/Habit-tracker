"""Hábitos de cada meta SMART y proyecto. Datos sintéticos, sin cuenta ni red."""
from pathlib import Path
from shutil import which

from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
APP = 'https://app.test/?v=prioridades'
HABITOS = {
    'lectura': ('Leer <img src=x> & resumir', 'Hecho hoy'),
    'repaso': ('Repasar el vocabulario', 'Pendiente'),
    'notas': ('Ordenar las notas', 'Hecho hoy'),
    'fichas': ('Crear fichas', 'Pendiente'),
    'otro': ('Estudiar otra materia', 'Pendiente'),
}


def probar(browser, ancho):
    page = browser.new_page(viewport={'width': ancho, 'height': 844},
                            is_mobile=ancho < 600, has_touch=ancho < 600,
                            timezone_id='America/Caracas', service_workers='block')
    errores = []
    page.on('pageerror', lambda e: errores.append(e.stack))
    page.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
               if r.request.url == APP else r.fulfill(json={}))
    page.set_default_timeout(10000)
    page.add_init_script("localStorage.setItem('habit-solo-local','1')")
    page.clock.set_fixed_time('2026-12-27T15:00:00-04:00')
    page.goto(APP)
    q = page.locator
    ficha = q('#sheet-body')
    lista = ficha.locator('.ph-habitos')
    expect(q('#pr-progreso .pr-empezar')).to_be_visible()
    page.evaluate("""nombres => {
      const hoy=today(), ayer=hbDiaMas(hoy,-1);
      const base={cat:'estudio',modo:'check',meta:1,creado:ayer,dias:[0,1,2,3,4,5,6],horas:[]};
      state.habits=[{id:'rutina',rutina:true,nombre:'Mi rutina de estudio'},
        ...Object.entries(nombres).map(([id,nombre],orden)=>({...base,id,nombre,orden,
          padre:id==='repaso'?'rutina':''}))];
      state.log={lectura:{[hoy]:'full'},repaso:{[ayer]:'full'},notas:{[hoy]:'min'},fichas:{},otro:{}};
      state.enfoque.proyectos=[{id:'pr1',nombre:'Proyecto de clase',prioridad:2,
        paso:'Preparar la exposición',pasos:[],creado:hoy}];
      const vinc=ref=>({id:'v-'+ref,tipo:'habito',ref,t:'Nombre anterior'});
      const meta={cat:'estudio',modo:'numero',meta:12,unidad:'sesiones',fecha:hbDiaMas(hoy,30)};
      state.enfoque.metas=mtNorm([
        {...meta,id:'m1',t:'Aprender francés',vinc:[vinc('lectura'),vinc('repaso'),
          {...vinc('eliminado'),t:'Hábito eliminado'}]},
        {...meta,id:'m2',t:'Preparar los apuntes',vinc:[vinc('notas')]},
        {...meta,id:'m3',t:'Presentar el informe',vinc:[
          {id:'v-proyecto',tipo:'proyecto',ref:'pr1'}]}
      ]);
      save();
    }""", {k: v[0] for k, v in HABITOS.items()})
    def recargar_metas():
        page.reload()
        individuales = q('#pr-progreso [data-pr-individuales][aria-pressed="false"]')
        if individuales.count():
            individuales.click()

    recargar_metas()

    def abrir_meta(meta):
        q(f'.pr-widget[data-clave="smart:{meta}"] [data-pr-ficha]').click()
        expect(ficha.locator('#mt-f-edit')).to_be_visible()

    def comprobar(*ids):
        expect(lista).to_be_visible()
        expect(lista.locator('[data-ph-ver]')).to_have_count(len(ids))
        expect(lista.locator('img')).to_have_count(0)
        expect(lista).not_to_contain_text('Hábito eliminado')
        expect(lista).not_to_contain_text('Estudiar otra materia')
        for ident in ids:
            fila = lista.locator(f'[data-ph-ver="{ident}"]')
            expect(fila).to_be_visible()
            nombre, estado = HABITOS[ident]
            expect(fila).to_contain_text(nombre)
            expect(fila).to_contain_text(estado)
        assert lista.evaluate('el => el.scrollWidth <= el.clientWidth + 1')

    def ver_y_volver(ident, origen):
        lista.locator(f'[data-ph-ver="{ident}"]').click()
        expect(ficha.locator('#hs-focus')).to_be_visible()
        expect(ficha.locator('h2').first).to_have_text(HABITOS[ident][0])
        expect(ficha.locator('img')).to_have_count(0)
        ficha.locator('[data-ph-volver]').click()
        expect(ficha.locator(origen)).to_be_visible()

    def abrir_proyecto():
        ficha.locator('[data-mt-v="v-proyecto"]').click()
        expect(ficha.locator('#ps-edit')).to_be_visible()
        expect(ficha.locator('#ps-focus')).to_be_visible()
        expect(ficha).to_contain_text('Proyecto de clase')

    abrir_meta('m1')
    comprobar('lectura', 'repaso')
    ver_y_volver('lectura', '#mt-f-edit')
    comprobar('lectura', 'repaso')
    ver_y_volver('repaso', '#mt-f-edit')
    comprobar('lectura', 'repaso')
    ficha.locator('#mt-f-x').click()

    abrir_meta('m2')
    comprobar('notas')
    ficha.locator('#mt-f-x').click()
    abrir_meta('m3')
    abrir_proyecto()
    expect(ficha.locator('[data-ph-ver]')).to_have_count(0)
    ficha.locator('[data-ph-elegir]').click()
    expect(ficha.locator('[data-ph-opcion]:checked')).to_have_count(0)
    expect(ficha.locator('[data-ph-opcion="repaso"]')).to_be_visible()
    expect(ficha.locator('img')).to_have_count(0)
    for ident in ['notas', 'fichas']:
        ficha.locator(f'input[type="checkbox"][data-ph-opcion="{ident}"]').check()
    ficha.locator('[data-ph-guardar]').click()
    expect(ficha.locator('#ps-edit')).to_be_visible()
    comprobar('notas', 'fichas')
    ver_y_volver('fichas', '#ps-edit')
    comprobar('notas', 'fichas')

    recargar_metas()
    abrir_meta('m1')
    comprobar('lectura', 'repaso')
    ficha.locator('#mt-f-x').click()
    abrir_meta('m2')
    comprobar('notas')
    ficha.locator('#mt-f-x').click()
    abrir_meta('m3')
    comprobar('notas', 'fichas')
    abrir_proyecto()
    comprobar('notas', 'fichas')
    ficha.locator('[data-ph-elegir]').click()
    expect(ficha.locator('[data-ph-opcion]:checked')).to_have_count(2)
    for ident in ['notas', 'fichas']:
        expect(ficha.locator(f'[data-ph-opcion="{ident}"]')).to_be_checked()

    # El proyecto aporta fichas a m2. Notas también está vinculada directamente y se cuenta una vez.
    page.evaluate("""() => {
      state.enfoque.metas.find(m=>m.id==='m2').vinc.push({id:'v-proyecto2',tipo:'proyecto',ref:'pr1'});
      save();
    }""")
    recargar_metas()
    abrir_meta('m2')
    comprobar('notas', 'fichas')
    assert not errores, errores
    print(ancho, 'metas y proyectos con hábitos independientes, navegación y persistencia')
    page.close()


if __name__ == '__main__':
    with sync_playwright() as pw, pw.chromium.launch(executable_path=which('chromium')) as browser:
        for ancho in [320, 1280]:
            probar(browser, ancho)
