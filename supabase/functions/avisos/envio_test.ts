import webpush from "npm:web-push@3.6.7";
import { destinoValido, ejecutar } from "./envio.ts";

function check(ok: unknown, msg: string) { if (!ok) throw Error(msg); }
Deno.test("Solo proveedores de Web Push por HTTPS", () => {
  for (const host of ["fcm.googleapis.com", "updates.push.services.mozilla.com", "web.push.apple.com", "wns2-bl.notify.windows.com"]) {
    check(destinoValido("https://" + host + "/a"), host);
  }
  for (const x of ["http://fcm.googleapis.com/", "https://example.org/", "https://web.push.apple.com.example.org", "https://fcm.googleapis.com:8080/"]) {
    check(!destinoValido(x), x);
  }
});
Deno.test("Programador privado, claves persistentes, cifrado, caducidad y reintento", async () => {
  const antes = fetch, reloj = Date.now;
  const cfg: Record<string, string> = {};
  const endpoint = "https://fcm.googleapis.com/fake";
  const token = "b".repeat(64), cliente = webpush.generateVAPIDKeys();
  let status = 201, mensajes = 0, bajas = 0, avance = 0;
  const respuestas: number[] = [];
  let cuerpo = false;
  const minuto = Date.parse("2026-12-11T07:30:01Z");
  let conEstado = true, ultimo = minuto - 60000;
  const personal = {id:"p1", texto:"Ejemplo", fecha:"2026-12-11", hora:"07:30", dias:[], desde:1};
  const personales: (typeof personal)[] = [];
  const peticion = () => new Request("https://local.test/", {method:"POST", headers:{"x-op-cron": token}});
  try {
    Deno.env.set("SUPABASE_URL", "https://mock.test");
    Deno.env.set("SUPABASE_SERVICE_ROLE_KEY", "solo-prueba");
    Date.now = () => minuto;
    globalThis.fetch = async (input, init) => {
      const url = new URL(String(input)), ruta = url.pathname.split("/").pop();
      if (String(input) === endpoint) {
        const h = new Headers(init?.headers);
        cuerpo = !!h.get("authorization")?.startsWith("vapid ") && h.get("content-encoding") === "aes128gcm" &&
          !new TextDecoder().decode(init?.body as Uint8Array).includes("Buenos días");
        mensajes++;
        return new Response(null,{status: respuestas.shift() ?? status});
      }
      if (ruta === "op_push_config") {
        if (init?.method === "PATCH") Object.assign(cfg, JSON.parse(String(init.body)));
        return Response.json([cfg]);
      }
      if (ruta === "estados") return Response.json(conEstado ? [{data:{}}] : []);
      if (ruta !== "op_push_devices") throw Error("Solicitud inesperada");
      if (init?.method === "DELETE") bajas++;
      if (init?.method === "PATCH") {
        avance++;
        ultimo = Date.parse(JSON.parse(String(init.body)).ultimo);
      }
      return Response.json([{endpoint, p256dh: cliente.publicKey, auth: "x".repeat(22), tz: "UTC",
        ultimo:new Date(ultimo).toISOString(), prefs:{personales}}]);
    };
    check((await ejecutar(new Request("https://local.test"))).status === 403, "Sin permiso");
    check((await ejecutar(peticion())).ok && cfg.public_key && cfg.private_key, "Inicialización");
    const publica = cfg.public_key;
    const r = await ejecutar(peticion());
    check(r.ok && mensajes === 1 && cuerpo && avance === 1 && publica === cfg.public_key, "Envío cifrado");
    ultimo = minuto - 60000;
    status = 503;
    check(!(await ejecutar(peticion())).ok && avance === 1, "Conservar el turno");
    status = 201;
    personales.push(personal);
    conEstado = false;
    const nuevo = await ejecutar(peticion());
    check(nuevo.ok && (await nuevo.json()).enviados === 1, "Sin estado llega solo el aviso personal");
    const repetido = await ejecutar(peticion());
    check(repetido.ok && (await repetido.json()).enviados === 0, "No repetir un aviso entregado");

    conEstado = true;
    ultimo = minuto - 120000;
    personales.push({...personal, id:"p2", hora:"07:29"});
    // El aviso de las 07:29 sale bien. A las 07:30 coinciden el resumen y el aviso personal.
    respuestas.push(201, 201, 429);
    const pendiente = await ejecutar(peticion());
    check(!pendiente.ok && (await pendiente.json()).enviados === 2, "Fallo temporal del segundo aviso simultáneo");
    check(ultimo === Date.parse("2026-12-11T07:29:00Z"), "Solo avanza la hora sin errores");
    const reintento = await ejecutar(peticion());
    check(reintento.ok && (await reintento.json()).enviados === 2 && ultimo === minuto,
      "Reintentar los dos avisos simultáneos sin repetir el anterior");
    ultimo = minuto - 60000;
    status = 410;
    check((await ejecutar(peticion())).ok && bajas === 1, "Caducada");
  } finally { globalThis.fetch = antes; Date.now = reloj; }
});

Deno.test("Desconexión urgente, reemplazo del anticipo y caducidad de cada fase", async () => {
  const antes = fetch, reloj = Date.now;
  const cfg = webpush.generateVAPIDKeys(), cliente = webpush.generateVAPIDKeys();
  const endpoint = "https://web.push.apple.com/prueba";
  const inicio = Date.parse("2026-12-12T00:07:00-04:00"), aviso = inicio - 15 * 60000;
  const fin = Date.parse("2026-12-12T06:15:00-04:00");
  const prefs = {
    manana:false, habitos:false, planes:false, proyectos:false, agenda:false,
    constantes:false, mediodia:false, noche:false, semana:false,
    desconexion: {dias:[null, null, null, null, null, {inicio:"00:07", fin:"06:15"}, null], antes:15, desde:1},
    personales: [{id:"p", texto:"Prueba", fecha:"2026-12-12", hora:"00:07", dias:[], desde:1}]
  };
  let ahora = aviso + 1100, ultimo = aviso - 60000, demora = 0, conEstado = false;
  const enviados: Headers[] = [];
  const pasada = async (cantidad: number) => {
    const res = await ejecutar(new Request("https://local.test/", {
      method:"POST", headers:{"x-op-cron":"a".repeat(64)}
    }));
    check(res.ok && (await res.json()).enviados === cantidad, "Número de envíos por pasada");
  };
  try {
    Deno.env.set("SUPABASE_URL", "https://mock.test");
    Deno.env.set("SUPABASE_SERVICE_ROLE_KEY", "solo-prueba");
    Date.now = () => ahora;
    globalThis.fetch = async (input, init) => {
      if (String(input) === endpoint) {
        enviados.push(new Headers(init?.headers));
        return new Response(null, {status:201});
      }
      const ruta = new URL(String(input)).pathname.split("/").pop();
      if (ruta === "op_push_config")
        return Response.json([{public_key:cfg.publicKey, private_key:cfg.privateKey}]);
      if (ruta === "estados") {
        ahora += demora;
        return Response.json(conEstado ? [{data:{}}] : []);
      }
      if (ruta !== "op_push_devices") throw Error("Solicitud inesperada");
      if (init?.method === "PATCH") ultimo = Date.parse(JSON.parse(String(init.body)).ultimo);
      return Response.json([{endpoint, p256dh:cliente.publicKey, auth:"x".repeat(22), tz:"America/Caracas",
        ultimo:new Date(ultimo).toISOString(), prefs}]);
    };

    // El sábado empieza a las 00:07. El aviso anticipado se recibe el viernes.
    await pasada(1);
    check(enviados[0].get("ttl") === "898", "El anticipo caduca al comenzar la desconexión");
    await pasada(0);
    ahora = inicio + 4500;
    conEstado = true;
    await pasada(2);
    await pasada(0);
    const urgentes = enviados.filter(h => h.get("urgency") === "high");
    check(urgentes.length === 2 && urgentes.every(h => h.get("topic") === "op-desconexion"),
      "Inicio y anticipo comparten tema y prioridad alta");
    check(urgentes[1].get("ttl") === String(Math.floor((fin - ahora) / 1000)), "El inicio caduca al terminar la franja");
    const normal = enviados.find(h => h.get("urgency") === "normal");
    check(normal?.get("ttl") === "900" && !normal.has("topic"), "El recordatorio simultáneo conserva su entrega habitual");

    // La lectura de datos tarda un segundo. El anticipo ya habría caducado al enviarse.
    enviados.length = 0;
    ultimo = aviso - 2000;
    ahora = inicio - 1000;
    demora = 1000;
    await pasada(0);
    check(enviados.length === 0 && ultimo === inicio - 1000, "No se envía el anticipo vencido");
    demora = 0;
    await pasada(2);
    check(enviados.filter(h => h.get("topic") === "op-desconexion").length === 1,
      "El siguiente ciclo entrega el inicio una sola vez");
  } finally { globalThis.fetch = antes; Date.now = reloj; }
});
