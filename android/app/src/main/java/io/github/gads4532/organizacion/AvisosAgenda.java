package io.github.gads4532.organizacion;

import android.app.AlarmManager;
import android.app.PendingIntent;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.regex.Pattern;

/** Una sola alarma del sistema por semana de citas. La siguiente se arma incluso con la app cerrada. */
final class AvisosAgenda {
    static final String ACCION = "io.github.gads4532.organizacion.CITAS";
    private static final String SEMANA = "citas_pendientes";
    private static final int ID = 2452;
    private static final Pattern CLAVE = Pattern.compile("agenda\\|[0-9]{4}-[0-9]{2}-[0-9]{2}\\|.+");
    private static final long MARGEN = 15 * 60_000L;

    private AvisosAgenda() {}

    private static SharedPreferences prefs(Context c) {
        return c.getSharedPreferences(SEMANA, Context.MODE_PRIVATE);
    }

    private static String texto(JSONObject o, String k, int limite) throws JSONException {
        if (!(o.get(k) instanceof String)) throw new JSONException("Texto no válido");
        String s = o.getString(k);
        if (s.length() <= limite) return s;
        return s.substring(0, Character.isHighSurrogate(s.charAt(limite - 1)) ? limite - 1 : limite);
    }

    private static final class Cita {
        final String id, titulo, texto;
        final long cuando;

        Cita(JSONObject o) throws JSONException {
            id = o.getString("id");
            if (id.length() > 300 || !CLAVE.matcher(id).matches()) throw new JSONException("Clave no válida");
            cuando = o.getLong("cuando");
            if (!(o.get("cuando") instanceof Number) || cuando <= 0) throw new JSONException("Hora no válida");
            titulo = texto(o, "titulo", 200);
            texto = texto(o, "texto", 400);
        }
    }

    private static List<Cita> leer(String json) throws JSONException {
        if (json == null || json.length() > 1024 * 1024) throw new JSONException("Agenda demasiado larga");
        JSONArray datos = new JSONArray(json);
        if (datos.length() > 700) throw new JSONException("Demasiadas citas");
        List<Cita> citas = new ArrayList<>();
        Set<String> claves = new HashSet<>();
        for (int i = 0; i < datos.length(); i++) {
            Cita cita = new Cita(datos.getJSONObject(i));
            if (!claves.add(cita.id)) throw new JSONException("Clave repetida");
            citas.add(cita);
        }
        citas.sort(Comparator.comparingLong(c -> c.cuando));
        return citas;
    }

    static boolean guardar(Context c, String json) {
        return guardar(c, json, System.currentTimeMillis());
    }

    static boolean guardar(Context c, String json, long ahora) {
        synchronized (AvisoReceptor.class) {
            try {
                List<Cita> citas = leer(json);
                // Una alarma inexacta puede llegar minutos tarde. Solo conservar la cita pasada
                // si estaba en la copia anterior con la misma hora y sigue pendiente en la web.
                Set<String> pendientes = new HashSet<>();
                if (!citas.isEmpty() && citas.get(0).cuando <= ahora) {
                    for (Cita a : copia(c)) {
                        if (a.cuando > ahora) break;
                        if (ahora - a.cuando <= MARGEN) pendientes.add(a.cuando + "|" + a.id);
                    }
                }
                citas.removeIf(a -> (a.cuando <= ahora && !pendientes.contains(a.cuando + "|" + a.id))
                        || AvisoReceptor.enSilencio(c, a.cuando) || AvisoReceptor.dado(c, a.id, a.cuando));
                if (!programar(c, citas)) return false;
                // Migrar de la alarma individual sin quitar temporizadores, avisos personales ni pruebas.
                for (String id : AvisoReceptor.prefs(c).getStringSet(AvisoReceptor.K_ACTIVAS, Collections.emptySet())) {
                    if (CLAVE.matcher(id).matches()) AvisoReceptor.cancelar(c, id);
                }
                return true;
            } catch (JSONException e) {
                return false; // Se conserva íntegra la última copia válida.
            }
        }
    }

    static void borrar(Context c) {
        synchronized (AvisoReceptor.class) {
            programar(c, Collections.emptyList());
        }
    }

    private static List<Cita> copia(Context c) {
        try {
            return leer(prefs(c).getString(SEMANA, "[]"));
        } catch (JSONException e) {
            return Collections.emptyList();
        }
    }

    static int pendientes(Context c) {
        long ahora = System.currentTimeMillis();
        int n = 0;
        for (Cita cita : copia(c)) if (ahora - cita.cuando <= MARGEN && !AvisoReceptor.enSilencio(c, cita.cuando)) n++;
        return n;
    }

    // Ni los textos ni las claves viajan en la alarma. Un disparo anterior a una edición
    // consulta siempre el lote actual, con el mismo cerrojo que cancelarAviso al cerrar sesión.
    static void actualizar(Context c, long ahora) {
        synchronized (AvisoReceptor.class) {
            List<Cita> siguientes = new ArrayList<>();
            for (Cita a : copia(c)) {
                if (a.cuando > ahora) siguientes.add(a);
                else if (ahora - a.cuando <= MARGEN && !AvisoReceptor.dado(c, a.id, a.cuando))
                    AvisoReceptor.entregar(c, a.id, a.cuando, a.titulo, a.texto, true);
            }
            programar(c, siguientes);
        }
    }

    private static boolean programar(Context c, List<Cita> citas) {
        AlarmManager am = c.getSystemService(AlarmManager.class);
        if (am == null && !citas.isEmpty()) return false;
        PendingIntent pi = PendingIntent.getBroadcast(c, ID, new Intent(c, AgendaTelefono.class)
                .setAction(ACCION), PendingIntent.FLAG_IMMUTABLE);
        if (citas.isEmpty()) {
            prefs(c).edit().remove(SEMANA).apply();
            if (am != null) am.cancel(pi);
            return true;
        }
        JSONArray datos = new JSONArray();
        try {
            for (Cita a : citas) datos.put(new JSONObject().put("id", a.id).put("cuando", a.cuando)
                    .put("titulo", a.titulo).put("texto", a.texto));
        } catch (JSONException e) {
            return false;
        }
        AvisoReceptor.fijar(c, am, citas.get(0).cuando, pi);
        prefs(c).edit().putString(SEMANA, datos.toString()).apply();
        return true;
    }
}
