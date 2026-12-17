"""Agendar mañana y revisar un día del calendario sin tocar las demás fechas."""
from pathlib import Path
from shutil import which

from playwright.sync_api import expect, sync_playwright


HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
APP = 'https://app.test/?v='
MANANA = '2026-12-14'
MARTES = '2026-12-15'
VIERNES = '2026-12-18'
ENERO = '2027-01-07'


def preparar(p):
    p.evaluate("""([manana, enero]) => {
        const e = state.enfoque;
        state.habits = [{
          id:'leer', nombre:'Leer en la biblioteca', accionNombre:'', modo:'check', meta:1,
          horas:['08:15'], duracionesHora:{'08:15':25}, dias:[0,1,2,3,5,6],
          creado:'2026-12-01', beneficios:[], contras:[]
        }];
        Object.assign(e.agendaHoy, {organizado:Date.now(), vistos:['habito:leer'],
          items:[{id:'hoy', tipo:'habito', ref:'leer', t:'Leer en la biblioteca',
                  h:'08:15', hf:'08:15', min:25}]});
        state.tareas.items.push({id:'informe', titulo:'Terminar el informe de laboratorio',
          lista:'inbox', hecha:false, fecha:manana, hora:'14:30', min:35});
        e.agendaPlanes[enero] = {fecha:enero, organizado:Date.now(), items:[
          {id:'clase', tipo:'libre', t:'Clase de dibujo', h:'17:10', min:45}
        ]};
        save();
    }""", [MANANA, ENERO])


def comprobar_otras_fechas(p):
    datos = p.evaluate("""enero => {
        const a = state.enfoque.agendaHoy, h = state.habits.find(x=>x.id==='leer');
        const hoy = a.items.find(x=>x.ref==='leer');
        const clase = window.planDuraciones(enero).items.find(x=>x.id==='clase');
        return [!!a.organizado, hoy.h, hoy.min, h.horas, h.duracionesHora, clase.h, clase.min];
    }""", ENERO)
    assert datos == [True, '08:15', 25, ['08:15'], {'08:15': 25}, '17:10', 45], datos


def comprobar_manana(p):
    datos = p.evaluate("""dia => {
        const plan = window.planDuraciones(dia);
        return [!!plan?.organizado, plan?.items.filter(x=>['leer','informe'].includes(x.ref))
            .map(x=>[x.ref, x.h, x.min]).sort()];
    }""", MANANA)
    assert datos == [True, [['informe', '14:30', 35], ['leer', '09:20', 40]]], datos
    comprobar_otras_fechas(p)


def probar(browser, ancho):
    movil = ancho < 600
    p = browser.new_page(viewport={'width': ancho, 'height': 820}, has_touch=movil,
                         is_mobile=movil, timezone_id='America/Caracas', service_workers='block')
    p.set_default_navigation_timeout(45000)
    p.set_default_timeout(10000)
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url.startswith(APP) else r.fulfill(json={}))
    p.clock.set_fixed_time('2026-12-13T14:00:00Z')
    p.goto(APP + 'agenda')
    preparar(p)
    p.goto(APP + 'estudio')

    manana = p.locator('#as-manana')
    calendario = p.locator('#as-calendario')
    mes = p.locator('#ac-mes')
    revision = p.locator('#ac-revisar')
    inicios = revision.locator('[data-ac-inicio]')
    finales = revision.locator('[data-ac-fin]')
    confirmar = p.locator('#ac-confirmar')

    def tocar(control):
        control.tap() if movil else control.click()

    def sin_desbordar(control):
        assert control.evaluate("""el => {
            const caja = el.getBoundingClientRect();
            return caja.left >= -1 && caja.right <= innerWidth+1 && el.scrollWidth <= el.clientWidth+1;
        }"""), (ancho, control)

    def accesos(confirmado=False):
        boton = p.locator('[aria-controls="ag-util-semana"]')
        if boton.is_visible() and boton.get_attribute('aria-expanded') == 'false':
            tocar(boton)
            expect(boton).to_have_attribute('aria-expanded', 'true')
        expect(manana).to_be_visible()
        expect(manana).to_be_in_viewport()
        expect(manana).to_contain_text('Editar mañana' if confirmado else 'Agendar mañana')
        expect(calendario).to_be_visible()
        expect(calendario).to_be_in_viewport()
        sin_desbordar(manana)
        sin_desbordar(calendario)

    def revisar(dia):
        expect(revision).to_be_visible()
        expect(revision).to_have_attribute('data-fecha', dia)
        expect(revision).to_contain_text('Leer en la biblioteca')
        if dia == MANANA:
            expect(revision).to_contain_text('Terminar el informe de laboratorio')
        assert inicios.count() == finales.count() >= 2
        sin_desbordar(revision)
        sin_desbordar(p.locator('#sheet-body'))
        for campo in [*inicios.all(), *finales.all(), confirmar]:
            sin_desbordar(campo)

    def intervalo(inicio, fin):
        valores = inicios.evaluate_all('xs => xs.map(x=>x.value)')
        assert valores.count(inicio) == 1, valores
        indice = valores.index(inicio)
        expect(finales.nth(indice)).to_have_value(fin)
        return inicios.nth(indice), finales.nth(indice)

    def abrir_viernes():
        accesos(confirmado=True)
        tocar(calendario)
        tocar(mes.locator(f'[data-ac-fecha="{VIERNES}"]'))
        expect(revision).to_have_attribute('data-fecha', VIERNES)
        expect(revision).not_to_contain_text('Leer en la biblioteca')
        horas = revision.locator('#ac-horas [data-ac-hora]')
        if not horas.first.is_visible():
            tocar(revision.locator('#ac-horas summary'))
        expect(horas.last).to_be_visible()
        assert sorted(horas.evaluate_all('xs => xs.map(x=>x.dataset.acHora)')) == [
            f'{i:02d}:00' for i in range(24)]
        sin_desbordar(revision)

    # El acceso sigue visible en Estudio aunque hoy esté confirmado.
    accesos()
    tocar(manana)
    revisar(MANANA)
    otro_dia = revision.locator('[data-ac-ir="0"]')
    tocar(otro_dia)
    tocar(mes.locator(f'[data-ac-fecha="{MARTES}"]'))
    expect(revision).to_have_attribute('data-fecha', MARTES)
    expect(revision).not_to_contain_text('Terminar el informe de laboratorio')
    tocar(revision.locator('[data-ac-ir="-1"]'))
    revisar(MANANA)
    inicio, fin = intervalo('08:15', '08:40')
    inicio.fill('11:00')
    fin.fill('11:40')
    # Rechazar el descarte conserva el borrador y aceptar deja intacta la agenda.
    avisos = []

    def responder(dialogo):
        avisos.append((dialogo.type, dialogo.message))
        if len(avisos) == 1:
            dialogo.dismiss()
        else:
            dialogo.accept()

    p.once('dialog', responder)
    tocar(otro_dia)
    assert len(avisos) == 1 and avisos[0][0] == 'confirm' and 'descartar' in avisos[0][1].lower(), avisos
    expect(revision).to_have_attribute('data-fecha', MANANA)
    intervalo('11:00', '11:40')
    p.once('dialog', responder)
    tocar(revision.locator('[data-ac-ir="1"]'))
    assert len(avisos) == 2 and avisos[1] == avisos[0], avisos
    expect(revision).to_have_attribute('data-fecha', MARTES)
    tocar(p.locator('#ac-cancelar'))
    expect(revision).to_be_hidden()
    assert p.evaluate('d => !window.planDuraciones(d)', MANANA)
    comprobar_otras_fechas(p)

    # Desde Agenda, cambiar una sola fila conserva la hora de la tarea.
    p.goto(APP + 'agenda')
    tocar(p.locator('#ag-detalles'))
    expect(p.locator('[aria-controls="ag-util-semana"]')).to_have_attribute('aria-expanded', 'false')
    expect(manana).to_be_hidden()
    accesos()
    tocar(manana)
    revisar(MANANA)
    intervalo('14:30', '15:05')
    inicio, fin = intervalo('08:15', '08:40')
    inicio.fill('09:20')
    fin.fill('10:00')
    tocar(confirmar)
    expect(revision).to_be_hidden()
    p.reload()
    comprobar_manana(p)

    # El selector permite reabrir el día ya confirmado sin duplicar sus filas.
    accesos(confirmado=True)
    semana = p.locator('#ag-fechas [data-as-fecha]')
    expect(semana).to_have_count(7)
    expect(semana.first).to_have_class('lista')
    tocar(semana.first)
    revisar(MANANA)
    intervalo('09:20', '10:00')
    tocar(p.locator('#ac-cancelar'))
    tocar(calendario)
    expect(mes).to_be_visible()
    sin_desbordar(mes)
    sin_desbordar(p.locator('#sheet-body'))
    tocar(mes.locator(f'[data-ac-fecha="{MANANA}"]'))
    revisar(MANANA)
    intervalo('09:20', '10:00')
    intervalo('14:30', '15:05')
    tocar(confirmar)
    expect(revision).to_be_hidden()
    p.reload()
    comprobar_manana(p)

    # Un viernes sin actividades admite borradores que no se guardan al cancelar.
    abrir_viernes()
    tocar(revision.locator('#ac-agregar'))
    nueva = revision.locator('[data-ac-nueva]')
    titulo = nueva.locator('input[type=text]')
    titulo.fill('Borrador sin guardar')
    sin_desbordar(nueva)
    tocar(p.locator('#ac-cancelar'))
    expect(revision).to_be_hidden()
    p.reload()
    assert p.evaluate("""d => !window.planDuraciones(d) &&
        !state.tareas.items.some(t => t.titulo==='Borrador sin guardar')""", VIERNES)
    abrir_viernes()
    tocar(revision.locator('#ac-horas [data-ac-hora="07:00"]'))
    expect(nueva.locator('[data-ac-inicio]')).to_have_value('07:00')
    titulo.fill('Preparar apuntes')
    nueva.locator('[data-ac-fin]').fill('07:45')
    tocar(confirmar)
    expect(revision).to_be_hidden()
    p.reload()
    datos = p.evaluate("""d => {
        const tareas = state.tareas.items.filter(x=>x.titulo==='Preparar apuntes');
        const items = window.planDuraciones(d)?.items.filter(x=>x.ref===tareas[0]?.id);
        return [tareas.map(x=>x.fecha), items?.map(x=>[x.h,x.min])];
    }""", VIERNES)
    assert datos == [[VIERNES], [['07:00', 45]]], datos
    comprobar_manana(p)

    # Cruzar diciembre en Estudio y conservar una actividad que ya estaba en enero.
    p.goto(APP + 'estudio')
    accesos(confirmado=True)
    tocar(calendario)
    tocar(p.locator('#ac-siguiente'))
    sin_desbordar(mes)
    tocar(mes.locator(f'[data-ac-fecha="{ENERO}"]'))
    revisar(ENERO)
    expect(revision).to_contain_text('Clase de dibujo')
    intervalo('08:15', '08:40')
    intervalo('17:10', '17:55')
    tocar(confirmar)
    expect(revision).to_be_hidden()
    p.reload()
    comprobar_manana(p)
    assert not errores, errores
    print(ancho, 'mañana, cancelar, revisar, recargar, día vacío, 24 horas y cambio de año', flush=True)
    p.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which('chromium'))
        try:
            for ancho in [320, 390, 1280]:
                probar(browser, ancho)
        finally:
            browser.close()
