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
  let cuerpo = false;
  const minuto = Date.parse("2026-12-11T07:30:01Z");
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
        return new Response(null,{status});
      }
      if (ruta === "op_push_config") {
        if (init?.method === "PATCH") Object.assign(cfg, JSON.parse(String(init.body)));
        return Response.json([cfg]);
      }
      if (ruta === "estados") return Response.json([{data:{}}]);
      if (ruta !== "op_push_devices") throw Error("Solicitud inesperada");
      if (init?.method === "DELETE") bajas++;
      if (init?.method === "PATCH") avance++;
      return Response.json([{endpoint, p256dh: cliente.publicKey, auth: "x".repeat(22), tz: "UTC", ultimo:new Date(minuto-60000).toISOString()}]);
    };
    check((await ejecutar(new Request("https://local.test"))).status === 403, "Sin permiso");
    check((await ejecutar(peticion())).ok && cfg.public_key && cfg.private_key, "Inicialización");
    const publica = cfg.public_key;
    const r = await ejecutar(peticion());
    check(r.ok && mensajes === 1 && cuerpo && avance === 1 && publica === cfg.public_key, "Envío cifrado");
    status = 503;
    check(!(await ejecutar(peticion())).ok && avance === 1, "Conservar el turno");
    status = 410;
    check((await ejecutar(peticion())).ok && bajas === 1, "Caducada");
  } finally { globalThis.fetch = antes; Date.now = reloj; }
});
