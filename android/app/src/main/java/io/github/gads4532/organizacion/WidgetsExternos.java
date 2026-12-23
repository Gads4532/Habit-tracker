package io.github.gads4532.organizacion;

import android.appwidget.AppWidgetHost;
import android.appwidget.AppWidgetHostView;
import android.appwidget.AppWidgetManager;
import android.appwidget.AppWidgetProviderInfo;
import android.content.Context;
import android.content.SharedPreferences;

import org.json.JSONArray;
import org.json.JSONException;

import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

/** Solo Android gestiona el contenido y los permisos de estos widgets. El puente web recibe un contador. */
final class WidgetsExternos {
    private static final String ARCHIVO = "panel_widgets";
    private static final int HOST = 2490;
    private static final int MAX = 24;
    private AppWidgetHost activo;

    private static SharedPreferences prefs(Context c) {
        return c.getSharedPreferences(ARCHIVO,Context.MODE_PRIVATE);
    }

    static AppWidgetHost host(Context c) { return new AppWidgetHost(c.getApplicationContext(),HOST); }

    static synchronized String sesion(Context c) {
        if (!c.getSharedPreferences(AgendaTelefono.CANAL,Context.MODE_PRIVATE).contains("panel")) return "";
        String actual = prefs(c).getString("sesion","");
        if (actual.isEmpty()) {
            actual = UUID.randomUUID().toString();
            prefs(c).edit().putString("sesion",actual).apply();
        }
        return actual;
    }

    static synchronized List<Integer> ids(Context c) {
        List<Integer> ids = new ArrayList<>();
        try {
            JSONArray a = new JSONArray(prefs(c).getString("ids","[]"));
            for (int i=0; i<a.length() && ids.size()<MAX; i++) {
                int id = a.optInt(i);
                if (id > 0 && !ids.contains(id)) ids.add(id);
            }
        } catch (JSONException ignored) {}
        return ids;
    }

    private static void guardar(Context c, List<Integer> ids) {
        prefs(c).edit().putString("ids",new JSONArray(ids).toString()).apply();
    }

    static synchronized boolean agregar(Context c, int id) {
        if (id <= 0 || sesion(c).isEmpty()) return false;
        List<Integer> ids = ids(c);
        if (ids.contains(id)) return true;
        if (ids.size() >= MAX) return false;
        try {
            AppWidgetProviderInfo info = AppWidgetManager.getInstance(c).getAppWidgetInfo(id);
            if (info == null || info.provider == null || c.getPackageName().equals(info.provider.getPackageName())) return false;
        } catch (RuntimeException e) { return false; }
        ids.add(id);
        guardar(c,ids);
        return true;
    }

    static synchronized void descartar(Context c, int id) {
        if (id <= 0) return;
        List<Integer> ids = ids(c);
        if (ids.remove(Integer.valueOf(id))) guardar(c,ids);
        try { host(c).deleteAppWidgetId(id); } catch (RuntimeException ignored) {}
    }

    static synchronized void limpiar(Context c) {
        if (prefs(c).getAll().isEmpty()) return;
        prefs(c).edit().clear().apply();
        // También libera una solicitud de permiso que hubiera quedado a medias.
        try { host(c).deleteHost(); } catch (RuntimeException ignored) {}
    }

    AppWidgetHostView vista(Context c, int id, AppWidgetProviderInfo info, int anchoDp, int altoDp) {
        if (activo == null) activo = host(c);
        AppWidgetHostView v = activo.createView(c,id,info);
        v.updateAppWidgetSize(null,anchoDp,altoDp,anchoDp,altoDp);
        return v;
    }

    void iniciar() {
        if (activo != null) {
            try { activo.startListening(); } catch (RuntimeException e) { parar(); }
        }
    }

    void parar() {
        if (activo == null) return;
        try { activo.stopListening(); } catch (RuntimeException ignored) {}
        activo = null;
    }
}
