package io.github.gads4532.organizacion;

import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.os.SystemClock;
import android.widget.Toast;

import org.json.JSONException;
import org.json.JSONObject;

import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.Locale;

/** Regla voluntaria local. La única fuente de progreso es la Agenda de la fecha local. */
final class WhatsAppRegla {
    static final String PAQUETE = "com.whatsapp";
    static final int SEGUNDOS = 30;

    private WhatsAppRegla() {}

    // Conserva la meta y confirmación de las instalaciones anteriores.
    static SharedPreferences prefs(Context c, String paquete) {
        return c.getSharedPreferences(PAQUETE.equals(paquete) ? "objetivo_whatsapp" : "objetivo_app_" + paquete,
                Context.MODE_PRIVATE);
    }

    static final class Estado {
        final AgendaTelefono.Dia dia;
        final String fecha, paquete;
        final boolean instalada, activa, permiso, confirmada, cumplida;
        final int cantidad, hechas, total;
        private final long revision;

        private Estado(Context c, String paquete) {
            this.paquete = paquete;
            SharedPreferences p = prefs(c, paquete);
            activa = p.contains("cantidad");
            cantidad = p.getInt("cantidad", 3);
            revision = p.getLong("revision", 0);
            instalada = c.getPackageManager().getLaunchIntentForPackage(paquete) != null;
            permiso = WhatsAppServicio.conectado();
            dia = AgendaTelefono.hoy(c);
            fecha = new SimpleDateFormat("yyyy-MM-dd", Locale.US).format(new Date());
            total = dia == null ? 0 : dia.filas.size();
            int n = 0;
            if (dia != null && fecha.equals(dia.fecha))
                for (AgendaTelefono.Fila fila : dia.filas) if (fila.hecha) n++;
            hechas = n;
            cumplida = activa && hechas >= cantidad;
            confirmada = cumplida && fecha.equals(p.getString("confirmada", ""));
        }

        String json() {
            try {
                return new JSONObject().put("activa", activa).put("permiso", permiso)
                        .put("cantidad", cantidad).put("hechas", hechas).put("total", total)
                        .put("confirmada", confirmada).toString();
            } catch (JSONException e) { return "{}"; }
        }
    }

    static Estado estado(Context c) { return estado(c, PAQUETE); }
    static synchronized Estado estado(Context c, String paquete) { return new Estado(c, paquete); }

    static void activar(Context c, int cantidad) {
        if (cantidad < 1 || cantidad > 99) throw new IllegalArgumentException("Objetivo de 1 a 99");
        Bloqueos r = new Bloqueos(c, PAQUETE);
        r.meta = cantidad;
        r.guardar(c);
    }

    static void desactivar(Context c) { new Bloqueos(c, PAQUETE).borrar(c); }

    static synchronized void agendaActualizada(Context c) {
        for (String paquete : Bloqueos.activas(c)) {
            SharedPreferences p = prefs(c, paquete);
            if (!p.contains("cantidad")) continue;
            Estado actual = estado(c, paquete);
            if (!actual.cumplida) {
                // Deshacer una actividad también invalida una cuenta atrás en marcha.
                p.edit().remove("confirmada").putLong("revision", actual.revision + 1).apply();
            } else if (!actual.confirmada && p.contains("confirmada")) {
                p.edit().remove("confirmada").apply();
            }
        }
    }

    static synchronized boolean confirmar(Context c, Estado inicial, long inicio) {
        if (inicial == null || !inicial.cumplida || inicio < 0 ||
                SystemClock.elapsedRealtime() - inicio < SEGUNDOS * 1000L) return false;
        Estado ahora = estado(c, inicial.paquete);
        if (!ahora.cumplida || inicial.revision != ahora.revision || !inicial.fecha.equals(ahora.fecha)) return false;
        prefs(c, inicial.paquete).edit().putString("confirmada", ahora.fecha).apply();
        return true;
    }

    static boolean bloqueado(Context c) {
        return Bloqueos.bloqueada(c, PAQUETE, false);
    }

    static Intent pantalla(Context c, String paquete) {
        return new Intent(c, WhatsAppPausaActivity.class).putExtra("paquete", paquete).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK
                | Intent.FLAG_ACTIVITY_CLEAR_TASK | Intent.FLAG_ACTIVITY_EXCLUDE_FROM_RECENTS);
    }

    static void abrir(Context c, String paquete) {
        if (Bloqueos.bloqueada(c, paquete, false)) return;
        Intent destino = PausaConfig.destino(c, paquete);
        if (destino != null) try {
            c.startActivity(destino);
            return;
        } catch (ActivityNotFoundException | SecurityException ignored) {}
        Toast.makeText(c, "No se pudo abrir la aplicación en este teléfono.", Toast.LENGTH_LONG).show();
    }

    static void inicio(Activity a) {
        try {
            a.startActivity(new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_HOME)
                    .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
        } catch (ActivityNotFoundException | SecurityException ignored) {}
        a.finish();
    }
}
