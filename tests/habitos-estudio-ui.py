"""El modo de estudio conserva las rachas sin modificar ni ocultar hábitos."""
from pathlib import Path
from shutil import which

from playwright.sync_api import sync_playwright


HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
APP = 'https://app.test/?v=agenda'


def probar(browser):
    p = browser.new_page(timezone_id='America/Caracas', service_workers='block')
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url == APP else r.fulfill(json={}))
    p.clock.set_fixed_time('2026-11-18T13:00:00Z')
    p.goto(APP)
    datos = p.evaluate("""() => {
        const d = today(), h = {id:'a', nombre:'Guitarra', creado:'2026-11-08', modo:'check',
            horas:['16:00'], dias:[0,1,2,3,4,5,6], beneficios:[], contras:[]};
        state.habits = [h];
        state.log = {a:{'2026-11-08':'full', '2026-11-11':'min', '2026-11-14':'full', '2026-11-15':'skip'}};
        const log = JSON.stringify(state.log);
        const estadisticas = () => {
            const s = stats(h);
            return [s.done, s.streak, s.missedYesterday, bestStreak(h), globalStats().rate,
                rateOf(anaDays(h,h.creado)), dayStatus(h,d)];
        };
        const antes = estadisticas();
        state.enfoque.soloEstudio = {desde:'2026-11-09', mod:Date.now()};
        const durante = estadisticas();
        const visible = agm.filas(d).some(x => x.tipo === 'habito' && x.ref === h.id && x.h === '16:00');
        const intacto = !isJust(h,d) && !isJust(h,'2026-11-17') && JSON.stringify(state.log) === log;
        state.log.a[d] = 'full';
        const hecho = estadisticas();
        const w = {...h, id:'b', semana:2, creado:'2026-11-02'};
        state.habits.push(w);
        state.log.b = {'2026-11-02':'full', '2026-11-03':'min', '2026-11-18':'full'};
        const semana = () => [stats(w).streak, bestStreak(w), hbSemCuenta(w,d), hbSemOk(w,d)];
        const parcial = semana();
        state.log.b['2026-11-17'] = 'full';
        return {antes, durante, visible, intacto, hecho, parcial, completa:semana()};
    }""")
    assert datos['antes'] == [3, 0, True, 1, 17, 30, 'pending'], datos
    assert datos['durante'] == [3, 3, False, 3, 100, 100, 'pending'], datos
    assert datos['visible'] and datos['intacto'], datos
    assert datos['hecho'] == [4, 4, False, 4, 100, 100, 'done'], datos
    assert datos['parcial'] == [1, 1, 1, False], datos
    assert datos['completa'] == [2, 2, 2, True], datos
    # Una pérdida de otro dispositivo se revierte solo si corresponde al modo.
    assert p.evaluate("""() => {
        const e = state.enfoque, marca = () => ({n:10,o:10,t:Date.now()-1});
        e.xpPen = {'2026-11-07':{'ph:h:2026-11-07':marca()},
          '2026-11-17':{'pt:p:2026-11-17':marca(), 'pg:agenda:2026-11-17':marca(),
            'pa:habito:h:2026-11-17':marca(), 'pa:estudio:x:2026-11-17':marca()}};
        xpPenLevantar();
        return Object.values(e.xpPen).flatMap(d=>Object.values(d).map(v=>v.n));
    }""") == [10, 0, 0, 0, 10]
    assert not errores, errores
    p.close()
    print('Hábitos disponibles, estadísticas y rachas diarias y semanales verificadas.')


if __name__ == '__main__':
    with sync_playwright() as pw:
        with pw.chromium.launch(executable_path=which('chromium')) as browser:
            probar(browser)
