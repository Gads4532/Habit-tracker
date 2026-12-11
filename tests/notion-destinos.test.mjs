import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import vm from 'node:vm';

const html = readFileSync(new URL('../index.html', import.meta.url), 'utf8');
function fragmento(desde, hasta) {
  const a = html.indexOf(desde), b = html.indexOf(hasta, a);
  assert.ok(a >= 0 && b > a, 'Falta el código que se prueba: ' + desde);
  return html.slice(a, b);
}
const modulo = [
  fragmento('const ntUrl =', '// Propiedades de la entrada'),
  fragmento('const NT_SEC =', 'const NT_PUENTE_PASOS'),
  ...['quiero', 'tareas'].map(k => html.split('\n').find(l => l.startsWith(`if (!NT_SEC.some(x => x.k === '${k}')) NT_SEC.push`))),
  'this.descubrir = ntDescubrirDestinos;',
].join('\n');
const texto = t => [{ plain_text: t }];
const pagina = (id, t, parent = { type: 'workspace' }) => ({ object: 'page', id, parent,
  properties: { Name: { type: 'title', title: texto(t) } }, url: 'https://notion.so/' + id });
const base = (id, t, parent = { type: 'workspace' }) => ({ object: 'database', id, parent, title: texto(t),
  properties: { 'Tema de hoy': { type: 'title' }, Fecha: { type: 'date' } } });
const padre = page_id => ({ type: 'page_id', page_id });
const hijo = o => { const type = o.object === 'database' ? 'child_database' : 'child_page';
  return { type, id: o.id, [type]: { title: (o.title || o.properties.Name.title)[0].plain_text } }; };
const lista = (results, next_cursor = null) => ({ results, has_more: !!next_cursor, next_cursor });
function entorno({ paginas = [], objetos = [], hijos = {}, config = {}, fallo = null }) {
  const todos = new Map([...paginas.flatMap(p => p.results), ...objetos].map(o => [o.id, o]));
  const contexto = { auth: { uid: 'prueba' }, ntCfg: () => config, ntSesion: uid => assert.equal(uid, 'prueba'),
    notion: async (ruta, metodo = 'GET', body) => {
      if (fallo?.ruta === ruta) throw fallo;
      if (ruta === 'search') { assert.equal(metodo, 'POST'); return paginas[Number(body.start_cursor || 0)] || lista([]); }
      assert.equal(metodo, 'GET', 'El descubrimiento solo lee');
      const [tipo, id] = ruta.split('/');
      if (tipo === 'blocks') return hijos[id]?.[Number(new URL('https://prueba/' + ruta).searchParams.get('start_cursor') || 0)] || lista([]);
      if (todos.has(id)) return todos.get(id);
      throw Object.assign(new Error('El destino ya no existe'), { status: 404, code: 'object_not_found' });
    } };
  vm.runInNewContext(modulo, contexto);
  return async () => JSON.parse(JSON.stringify(await contexto.descubrir()));
}

test('respeta mapeos manuales y reconoce cinco sectores, con paginación, esquemas y preferencia de raíz', async () => {
  const raiz = pagina('raiz', 'Mi espacio'), carpeta = pagina('carpeta', 'Actual', padre('raiz'));
  const diario = base('diario', '📙 Journal', padre('carpeta'));
  const estudio = pagina('estudio', '🍃 Física y matemáticas'); // destino manual que el índice todavía no contiene
  const tareas = base('tareas', '✅ MY TASKS', padre('raiz'));
  const quiero = pagina('quiero', '🌱 Quiero desarrollar y hacer', padre('raiz'));
  const ideas = pagina('ideas', 'Ideas and whiteboards');
  const personal = pagina('personal', 'Diario', { type: 'database_id', database_id: 'agenda' });
  const r = await entorno({ config: { raiz: { id: raiz.id }, estudio: { id: estudio.id, db: false } },
    paginas: [lista([raiz, base('otro', 'Diario'), personal, carpeta], '1'), lista([ideas, diario, pagina('detalle', 'Journal de María')])],
    hijos: { raiz: [lista([hijo(carpeta), hijo(tareas)], '1'), lista([hijo(quiero)])] }, objetos: [estudio, quiero, tareas] })();
  assert.deepEqual(Object.fromEntries(Object.entries(r.destinos).map(([k, v]) => [k, v.id])), { diario:'diario', estudio:'estudio', pizarras:'ideas', quiero:'quiero', tareas:'tareas' });
  assert.deepEqual(r.dentro.sort(), ['diario', 'quiero', 'tareas']);
  assert.equal(r.destinos.tareas.props.title, 'Tema de hoy');
  assert.equal(r.destinos.estudio.t, '🍃 Física y matemáticas');
  assert.equal(r.raiz.id, 'raiz'); assert.deepEqual(r.ambiguos, []);
});

test('no adivina entre homónimos, tipos incompatibles, filas, páginas personales o dos posibles raíces', async () => {
  const r = await entorno({ paginas: [lista([pagina('r1','Organización Personal'), pagina('r2','Habit Tracker'),
    base('d1','Journaling'), base('d2','Diario'), base('ideas','Pizarras'), base('q','Quiero de Juan'),
    pagina('persona','Quiero',{ type:'database_id',database_id:'personas' }), pagina('privada','Tareas',padre('persona')),
    { ...base('rotabase', 'Estudio'), properties:{ Fecha:{ type:'date' } } }, { ...base('papelera','Quiero'), archived:true }])] })();
  assert.equal(r.raiz, null); assert.equal(r.raizAmbigua, true);
  assert.deepEqual(r.ambiguos.sort(), ['diario','estudio','pizarras'].sort());
  assert.deepEqual(r.destinos, {});
});

test('los fallos de lectura y una paginación rota se propagan para no crear duplicados', async () => {
  const fallo = { ruta:'pages/configurado', status:503, message:'sin red' };
  await assert.rejects(entorno({ config:{ estudio:{ id:'configurado',db:false } }, paginas:[lista([])], fallo }), e => e === fallo);
  await assert.rejects(entorno({ paginas:[lista([], '1'),lista([], '1')] }), /completar la búsqueda/);
});

test('comprueba el nombre y la ubicación actuales antes de adoptar objetos de un índice antiguo', async () => {
  const raiz = pagina('raiz', 'Organización Personal'), fila = pagina('fila','Ana',{ type:'database_id', database_id:'personas' });
  const anterior = pagina('antes','📙 Diario',padre('raiz')), trasladada = pagina('movida','Estudio',padre('raiz'));
  const r = await entorno({ paginas:[lista([raiz, fila, anterior, trasladada, pagina('sombra','Habit Tracker',padre('fila'))])],
    objetos:[pagina('antes','Diario de Ana',padre('raiz')), pagina('movida','Estudio',padre('fila'))] })();
  assert.equal(r.raiz.id,'raiz'); assert.equal(r.raizAmbigua,false);
  assert.deepEqual(r.destinos,{}); assert.deepEqual(r.ambiguos.sort(),['diario','estudio']);
});
