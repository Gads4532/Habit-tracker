import { ejecutar } from "./envio.ts";

Deno.serve(async req => {
  try { return await ejecutar(req); }
  catch { return new Response(null, {status: 503}); }
});
