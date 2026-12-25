"""Propósito y sus metas SMART en dos copias locales, sin cuentas ni red."""
from pathlib import Path
from shutil import which
from playwright.sync_api import sync_playwright


HTML = (Path(__file__).resolve().parents[1] / 'index.html').read_bytes()
URL = 'https://app.test/?v=metas'


def probar(browser):
    p = browser.new_page(service_workers='block', timezone_id='America/Caracas')
    errores = []
    p.on('pageerror', lambda e: errores.append(str(e)))
    p.route('**/*', lambda r: r.fulfill(body=HTML, content_type='text/html')
            if r.request.url == URL else r.fulfill(json={}))
    p.add_init_script("localStorage.setItem('habit-solo-local','1')")
    p.clock.set_fixed_time('2026-12-10T14:00:00Z')
    p.goto(URL)
    assert p.evaluate("state.enfoque.proposito.global.frase === ''")
    p.evaluate("""() => {
      const e = state.enfoque;
      e.proposito = {
        global:{frase:'Mi propósito', sentido:'Por qué', aporte:'A quién', paso:'Hoy',
          corto:'Este mes', medio:'Este año', largo:'En tres años', cambiado:5},
        areas:{1:{nombre:'Área uno', frase:'Primero', cambiado:4}, 15:{nombre:'Área quince'}}
      };
      e.metas = Array.from({length:45}, (_,i) => ({
        id:'meta-'+i, t:'Meta '+i, modo:'numero', meta:10, cambiado:1,
        proposito:{area:1+Math.floor(i/3), horizonte:['corto','medio','largo'][i%3]}
      }));
      e.metas.push({id:'anterior', t:'Meta anterior', meta:10,
        avances:[{id:'registro', d:'2026-12-08', n:2}]});
      save();
    }""")
    p.reload()
    assert p.evaluate("""() => {
      const {proposito:{global:g,areas},metas} = state.enfoque;
      return g.frase==='Mi propósito' && g.sentido==='Por qué' && g.aporte==='A quién' &&
        g.paso==='Hoy' && g.corto==='Este mes' && g.medio==='Este año' && g.largo==='En tres años' &&
        areas[1].frase==='Primero' && areas[15].nombre==='Área quince' &&
        metas.length===46 && metas[45].avances[0].n===2 && !metas[45].proposito &&
        metas.slice(0,45).every(({proposito:p},i) =>
          p.area===1+Math.floor(i/3) && p.horizonte===['corto','medio','largo'][i%3]);
    }""")
    # El dispositivo más reciente puede tener una ficha más antigua que su pareja.
    # La sincronización repetida conserva tanto el nombre como los avances únicos.
    fusion = p.evaluate("""() => {
      const a=structuredClone(state), b=structuredClone(state);
      a.cambiado=100; b.cambiado=90;
      a.enfoque.proposito.global={frase:'Revisión', cambiado:9};
      b.enfoque.proposito.areas[1]={frase:'Cambio', cambiado:7};
      b.enfoque.proposito.areas[2]={nombre:'Área dos', aporte:'Ayudar', cambiado:6};
      a.enfoque.metas[0].avances=[{id:'a',d:today(),n:4}];
      b.enfoque.metas[0].avances=[{id:'b',d:today(),n:6}];
      b.enfoque.metas[0].proposito={area:2,horizonte:'largo'};
      b.enfoque.metas[0].cambiado=8;
      const s=mergeStates(mergeStates(a,b),b);
      const {proposito:{global:g,areas},metas} = s.enfoque;
      const m=metas.find(x=>x.id==='meta-0');
      return [g.frase, areas[1].nombre, areas[1].frase, areas[2].aporte, areas[15].nombre,
              metas.length, m.hecho, m.avances.length, m.proposito.area, m.proposito.horizonte];
    }""")
    assert fusion == ['Revisión', 'Área uno', 'Cambio', 'Ayudar', 'Área quince',
                      46, True, 2, 2, 'largo'], fusion
    assert p.evaluate("""() => {
      const antes=structuredClone(state), despues=structuredClone(state);
      despues.enfoque.proposito.areas[1]={frase:'', cambiado:10};
      despues.borrados.push('meta-0');
      const e=mergeStates(despues,antes).enfoque;
      return e.proposito.areas[1].frase==='' && e.proposito.areas[1].nombre==='Área uno' &&
        !e.metas.some(m=>m.id==='meta-0');
    }""")
    # Una copia sin soporte para Propósito mantiene el vínculo si no cambió la meta.
    # Al desvincular de forma explícita se respeta la nueva revisión.
    assert p.evaluate("""() => {
      const a=structuredClone(state), b=structuredClone(state);
      a.cambiado=100; b.cambiado=90;
      delete a.enfoque.proposito;
      delete a.enfoque.metas[0].proposito;
      const e=mergeStates(a,b).enfoque;
      a.enfoque.metas[0].cambiado=2;
      return e.proposito.global.frase==='Mi propósito' && e.metas[0].proposito.area===1 &&
        !mergeStates(a,b).enfoque.metas[0].proposito;
    }""")
    # Una importación incompleta no debe asociar hábitos ni medallas al área equivocada.
    assert p.evaluate("""() => {
      const proposito={area:1,horizonte:'corto'};
      const e=normalize({enfoque:{
        proposito:{global:{frase:'x'.repeat(800), paso:{}, cambiado:-1},
          areas:{0:{frase:'mal'},16:{frase:'mal'},3:{nombre:'z'.repeat(200)},4:null}},
        metas:[{id:'h',plazo:'medio',proposito},
          {id:'m',modo:'etapas',metrica:'Medalla de estudio',etapas:[{id:'1'},{id:'2'}],
           vinc:[{tipo:'ruta',ref:'r'}],proposito},
          {id:'n',proposito:{area:16,horizonte:'largo'}},
          {id:'p',proposito:{area:1,horizonte:'falso'}}]
      }}).enfoque;
      const {global:g,areas}=e.proposito;
      return g.frase.length===500 && g.paso==='' && g.cambiado===0 &&
        Object.keys(areas).join()==='3' && areas[3].nombre.length===100 &&
        e.metas.length===4 && e.metas.every(m=>!m.proposito) &&
        e.metas[0].plazo==='medio' && e.metas[1].vinc[0].ref==='r' && e.metas[1].etapas.length===2 &&
        mtNorm(Array.from({length:130},(_,i)=>({id:String(i)}))).length===120;
    }""")
    assert not errores, errores
    p.close()
    print('Propósito, 45 vínculos SMART, recarga, corrección y fusión comprobados.')


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=which('chromium'))
        try:
            probar(browser)
        finally:
            browser.close()
