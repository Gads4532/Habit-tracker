// Trabajo privado de Supabase Cron. La clave de envío solo se crea y se utiliza aquí.
import webpush from "npm:web-push@3.6.7";
import { avisos, avisosPersonales } from "../../../plan-avisos.mjs";

const origen = "https://gads4532.github.io/Habit-tracker/";
const motores = new Set(["fcm.googleapis.com", "updates.push.services.mozilla.com", "web.push.apple.com"]);
export function destinoValido(url: string) {
  try {
    const u = new URL(url);
    return u.protocol === "https:" && !u.port && !u.username && !u.password &&
      (motores.has(u.hostname) || u.hostname.endsWith(".notify.windows.com") ||
       u.hostname.endsWith(".push.apple.com") || u.hostname.endsWith(".push.services.mozilla.com"));
  } catch { return false; }
}

async function datos(path: string, method = "GET", data?: object) {
  const clave = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY") ||
    JSON.parse(Deno.env.get("SUPABASE_SECRET_KEYS") || "{}").default;
  if (!clave) throw new Error("Falta la credencial del servicio");
  const res = await fetch(Deno.env.get("SUPABASE_URL") + "/rest/v1/" + path, {
    method,
    headers: {
      "Content-Type": "application/json", apikey: clave,
      ...(clave.startsWith("eyJ") ? { Authorization: "Bearer " + clave } : {}),
    },
    body: data && JSON.stringify(data), signal: AbortSignal.timeout(6000),
  });
  if (!res.ok) throw new Error("Error de datos " + res.status);
  if (method === "GET") return await res.json();
  await res.body?.cancel();
}
type Aviso = {tag: string; desconexion?: string; inicio?: number; fin?: number};
async function enviar(s: any, aviso: Aviso, cfg: any) {
  if (!destinoValido(s.endpoint)) return 400;
  const opciones: {TTL: number; urgency?: "high"; topic?: string} = {TTL: 900};
  if (aviso.tag === "op-desconexion") {
    // El servicio de push sustituye cualquier anticipo pendiente del mismo teléfono.
    // Calculamos la vigencia justo al enviar, por si el lote cruzó el cambio de fase.
    const vence = aviso.desconexion === "antes" ? aviso.inicio : aviso.fin;
    const ahora = Date.now();
    if (!vence || vence <= ahora) return null;
    opciones.TTL = Math.floor((vence - ahora) / 1000);
    opciones.urgency = "high";
    opciones.topic = aviso.tag;
  }
  const { headers, body } = webpush.generateRequestDetails(
    {endpoint: s.endpoint, keys: {auth: s.auth, p256dh: s.p256dh}},
    JSON.stringify(aviso), { ...opciones, vapidDetails: {
      subject: origen, publicKey: cfg.public_key, privateKey: cfg.private_key,
    }});
  const res = await fetch(s.endpoint, {method: "POST", headers, body, redirect: "error", signal: AbortSignal.timeout(6000)});
  await res.body?.cancel();
  return res.status;
}

export async function ejecutar(req: Request) {
  const token = req.headers.get("x-op-cron") || "";
  if (req.method !== "POST" || !/^[a-f0-9]{64}$/.test(token)) return new Response(null, {status: 403});
  const bytes = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(token));
  const hash = Array.from(new Uint8Array(bytes), x => x.toString(16).padStart(2, "0")).join("");
  const [cfg] = await datos("op_push_config?select=public_key,private_key&cron_hash=eq." + hash);
  if (!cfg) return new Response(null, {status: 403});
  if (!cfg.public_key) {
    const par = webpush.generateVAPIDKeys();
    await datos("op_push_config?public_key=is.null", "PATCH", {public_key: par.publicKey, private_key: par.privateKey});
    return Response.json({listo: true});
  }
  const inicio = Date.now();
  const dispositivos = await datos("op_push_devices?select=*&order=ultimo.asc&limit=100");
  let enviados = 0, errores = 0;
  // El siguiente minuto retomará desde la última hora completamente procesada.
  for (const s of dispositivos) {
    if (Date.now() - inicio > 40000) break;
    const filtro = "op_push_devices?endpoint=eq." + encodeURIComponent(s.endpoint) + "&user_id=eq." + s.user_id;
    try {
      const [estado] = await datos("estados?select=data&user_id=eq." + s.user_id);
      const desde = Math.max(Date.parse(s.ultimo), inicio - 15 * 60000);
      // Una cuenta recién creada ya puede programar avisos antes de su primera sincronización.
      const lote = estado?.data ? avisos(estado.data, s.tz, s.prefs, desde, inicio)
        : avisosPersonales({}, s.tz, s.prefs, desde, inicio);
      let baja = false;
      for (const [i, a] of lote.entries()) {
        const status = await enviar(s, a, cfg);
        if (status === null) continue;
        if ([404, 410].includes(status)) {
          await datos(filtro, "DELETE");
          baja = true;
          break;
        }
        if (status >= 500 || status === 408 || status === 429) throw new Error("Temporal");
        if (status < 200 || status >= 300) errores++;
        else enviados++;
        // El límite inferior es abierto. Si dos avisos coinciden, avanzar tras el primero
        // dejaría fuera del reintento al segundo si su envío falla.
        if (lote[i + 1]?.previsto > a.previsto) {
          await datos(filtro, "PATCH", {ultimo: new Date(a.previsto).toISOString()});
        }
      }
      if (!baja) await datos(filtro, "PATCH", {ultimo: new Date(inicio).toISOString()});
    } catch { errores++; }
  }
  return Response.json({enviados, errores}, {status: errores ? 502 : 200});
}
