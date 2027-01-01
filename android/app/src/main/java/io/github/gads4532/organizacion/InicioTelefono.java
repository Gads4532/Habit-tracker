package io.github.gads4532.organizacion;

import android.appwidget.AppWidgetManager;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.content.pm.ResolveInfo;
import android.content.pm.ShortcutInfo;
import android.content.pm.ShortcutManager;
import android.graphics.drawable.Icon;
import android.os.Build;

import org.json.JSONArray;
import org.json.JSONObject;

import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Set;

/** Comprueba las prestaciones del inicio actual sin enviar su paquete ni el catálogo de apps a la web. */
final class InicioTelefono {
    private InicioTelefono() {}

    static boolean minimalist(Context c) {
        try {
            Intent inicio = new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_HOME);
            ResolveInfo r = c.getPackageManager().resolveActivity(inicio, PackageManager.MATCH_DEFAULT_ONLY);
            return r != null && r.activityInfo != null
                    && "com.qqlabs.minimalistlauncher".equals(r.activityInfo.packageName);
        } catch (RuntimeException e) {
            return false;
        }
    }

    // Android distingue entre admitir una petición de widget y una de acceso directo.
    static boolean admiteWidgets(Context c) {
        if (Build.VERSION.SDK_INT < 26) return false;
        try {
            AppWidgetManager m = AppWidgetManager.getInstance(c);
            return m != null && m.isRequestPinAppWidgetSupported();
        } catch (RuntimeException e) {
            return false;
        }
    }

    static boolean admiteAccesos(Context c) {
        return PausaAccesos.admite(c);
    }

    static boolean widgetActivo(Context c, String tipo) {
        Class<?> clase;
        if ("agenda".equals(tipo)) clase = AgendaWidget.class;
        else if ("pausa".equals(tipo)) clase = PausaWidget.class;
        else return false;
        return cantidad(c,clase) > 0;
    }

    private static int cantidad(Context c, Class<?> clase) {
        try {
            AppWidgetManager m = AppWidgetManager.getInstance(c);
            return m == null ? 0 : m.getAppWidgetIds(new ComponentName(c, clase)).length;
        } catch (RuntimeException e) {
            return 0;
        }
    }

    private static boolean valido(String tipo) {
        return "widgets".equals(tipo) || WidgetsAgenda.valido(tipo);
    }

    // getPinnedShortcuts también devuelve accesos de otros lanzadores. Un acceso
    // creado antes de pasar a minimalist phone no debe bloquear el nuevo.
    private static String prefijo(boolean minimalist) {
        return minimalist ? "inicio.mp." : "inicio.android.";
    }

    static Set<String> fijados(Context c) {
        return fijados(c, prefijo(minimalist(c)));
    }

    private static Set<String> fijados(Context c, String prefijo) {
        Set<String> tipos = new HashSet<>();
        if (Build.VERSION.SDK_INT < 26) return tipos;
        try {
            ShortcutManager m = c.getSystemService(ShortcutManager.class);
            if (m == null) return tipos;
            for (ShortcutInfo acceso : m.getPinnedShortcuts()) {
                String id = acceso.getId();
                if (!acceso.isEnabled() || !id.startsWith(prefijo)) continue;
                String tipo = id.substring(prefijo.length());
                if (valido(tipo)) tipos.add(tipo);
            }
        } catch (IllegalStateException | SecurityException ignored) { }
        return tipos;
    }

    static String estado(Context c) {
        boolean minimal = minimalist(c);
        Map<String, Object> datos = new LinkedHashMap<>();
        datos.put("minimalist", minimal);
        datos.put("widgets", admiteWidgets(c));
        datos.put("accesos", admiteAccesos(c));
        datos.put("fijados", new JSONArray(fijados(c, prefijo(minimal))));
        int agenda = cantidad(c,AgendaWidget.class), pausa = cantidad(c,PausaWidget.class), mis = cantidad(c,MisWidgets.class);
        datos.put("widgetAgenda", agenda > 0);
        datos.put("widgetPausa", pausa > 0);
        datos.put("misWidgets", mis > 0);
        datos.put("widgetsColocados", agenda + pausa + mis);
        datos.put("externos", WidgetsExternos.ids(c).size());
        return new JSONObject(datos).toString();
    }

    // Se llama tras tocar un botón. Android confirma la colocación fuera de la app.
    // El acceso solo contiene un destino fijo, sin horarios, textos del usuario ni URL.
    static boolean fijar(Context c, String tipo) {
        if (Build.VERSION.SDK_INT < 26 || !valido(tipo) || !admiteAccesos(c)) return false;
        String prefijo = prefijo(minimalist(c));
        if (fijados(c, prefijo).contains(tipo)) return true;
        String titulo;
        Intent destino;
        int icono;
        switch (tipo) {
            case "widgets":
                titulo = "Mis widgets";
                destino = new Intent(c,PanelWidgetsActivity.class).setAction(Intent.ACTION_MAIN);
                icono = R.drawable.inicio_agenda;
                break;
            case "agenda":
                titulo = "Agenda de hoy";
                destino = new Intent(c, AgendaRapidaActivity.class).setAction(Intent.ACTION_MAIN);
                icono = R.drawable.inicio_agenda;
                break;
            case "meditacion":
                titulo = "Meditación";
                destino = new Intent(c, MainActivity.class).setAction(PausaActivity.MEDITAR);
                icono = R.drawable.inicio_meditacion;
                break;
            case "pausa":
                titulo = "Pausa";
                destino = new Intent(c, PausaActivity.class).setAction(Intent.ACTION_MAIN)
                        .addCategory(Intent.CATEGORY_LAUNCHER);
                icono = R.drawable.pausa_perfil;
                break;
            default:
                titulo = WidgetsAgenda.nombre(tipo);
                destino = WidgetsAgenda.destino(c, tipo);
                icono = R.drawable.inicio_agenda;
                break;
        }
        destino.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_SINGLE_TOP
                | Intent.FLAG_ACTIVITY_CLEAR_TOP);
        try {
            ShortcutManager m = c.getSystemService(ShortcutManager.class);
            ShortcutInfo acceso = new ShortcutInfo.Builder(c, prefijo + tipo)
                    .setActivity(new ComponentName(c, MainActivity.class))
                    .setShortLabel(titulo)
                    .setLongLabel(titulo)
                    .setIcon(Icon.createWithResource(c, icono))
                    .setIntent(destino)
                    .build();
            return m != null && m.requestPinShortcut(acceso, null);
        } catch (IllegalArgumentException | IllegalStateException | SecurityException e) {
            return false;
        }
    }
}
