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

    private static SharedPreferences prefs(Context c) {
        return c.getSharedPreferences("objetivo_whatsapp", Context.MODE_PRIVATE);
    }

    static final class Estado {
        final AgendaTelefono.Dia dia;
        final String fecha;
        final boolean instalada, activa, permiso, confirmada, cumplida;
        final int cantidad, hechas, total;
        private final long revision;

        private Estado(Context c) {
            SharedPreferences p = prefs(c);
            activa = p.contains("cantidad");
            cantidad = p.getInt("cantidad", 3);
            revision = p.getLong("revision", 0);
            instalada = c.getPackageManager().getLaunchIntentForPackage(PAQUETE) != null;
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

    static synchronized Estado estado(Context c) { return new Estado(c); }

    static synchronized void activar(Context c, int cantidad) {
        if (cantidad < 1 || cantidad > 99) throw new IllegalArgumentException("Objetivo de 1 a 99");
        SharedPreferences p = prefs(c);
        p.edit().remove("confirmada").putInt("cantidad", cantidad)
                .putLong("revision", p.getLong("revision", 0) + 1).apply();
    }

    static synchronized void desactivar(Context c) {
        SharedPreferences p = prefs(c);
        if (p.contains("cantidad")) p.edit().clear().putLong("revision", p.getLong("revision", 0) + 1).apply();
    }

    static synchronized void agendaActualizada(Context c) {
        SharedPreferences p = prefs(c);
        if (!p.contains("cantidad")) return;
        Estado actual = estado(c);
        if (!actual.cumplida) {
            // Deshacer una actividad también invalida una cuenta atrás que esté en marcha.
            p.edit().remove("confirmada").putLong("revision", actual.revision + 1).apply();
        } else if (!actual.confirmada && p.contains("confirmada")) {
            p.edit().remove("confirmada").apply();
        }
    }

    static synchronized boolean confirmar(Context c, Estado inicial, long inicio) {
        if (inicial == null || !inicial.cumplida || inicio < 0 ||
                SystemClock.elapsedRealtime() - inicio < SEGUNDOS * 1000L) return false;
        Estado ahora = estado(c);
        if (!ahora.cumplida || inicial.revision != ahora.revision || !inicial.fecha.equals(ahora.fecha)) return false;
        prefs(c).edit().putString("confirmada", ahora.fecha).apply();
        return true;
    }

    static boolean bloqueado(Context c) {
        return prefs(c).contains("cantidad") && !estado(c).confirmada;
    }

    static Intent pantalla(Context c) {
        return new Intent(c, WhatsAppPausaActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK
                | Intent.FLAG_ACTIVITY_CLEAR_TASK | Intent.FLAG_ACTIVITY_EXCLUDE_FROM_RECENTS);
    }

    static void abrir(Context c) {
        if (bloqueado(c)) return;
        Intent destino = c.getPackageManager().getLaunchIntentForPackage(PAQUETE);
        if (destino != null) try {
            c.startActivity(destino);
            return;
        } catch (ActivityNotFoundException | SecurityException ignored) {}
        Toast.makeText(c, "No se pudo abrir WhatsApp en este teléfono.", Toast.LENGTH_LONG).show();
    }

    static void inicio(Activity a) {
        try {
            a.startActivity(new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_HOME)
                    .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
        } catch (ActivityNotFoundException | SecurityException ignored) {}
        a.finish();
    }
}
