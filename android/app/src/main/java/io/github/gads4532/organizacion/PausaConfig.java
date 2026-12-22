package io.github.gads4532.organizacion;

import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.ActivityInfo;
import android.content.pm.PackageManager;
import android.content.pm.ResolveInfo;
import android.telecom.TelecomManager;

import java.util.HashSet;
import java.util.Set;

/** Preferencias locales de los accesos de este dispositivo. Sin historial de aperturas. */
final class PausaConfig {
    private PausaConfig() {}
    static final int[] TIEMPOS = {3, 5, 10, 15, 30};

    private static SharedPreferences prefs(Context c) {
        return c.getSharedPreferences("pausa_apps", Context.MODE_PRIVATE);
    }

    static int segundos(Context c) {
        int valor = prefs(c).getInt("segundos", 5);
        for (int t : TIEMPOS) if (valor == t) return t;
        return 5;
    }

    static void segundos(Context c, int valor) {
        for (int t : TIEMPOS) if (valor == t)
            prefs(c).edit().putInt("segundos", t).apply();
    }

    static Set<String> seleccion(Context c) {
        return new HashSet<>(prefs(c).getStringSet("elegidas", java.util.Collections.emptySet()));
    }

    static boolean elegida(Context c, String paquete) {
        return paquete != null && seleccion(c).contains(paquete) && destino(c, paquete) != null;
    }

    static synchronized void guardar(Context c, Set<String> lista) {
        prefs(c).edit().putStringSet("elegidas",new HashSet<>(lista)).apply();
        PausaWidget.actualizar(c);
    }

    static synchronized void elegir(Context c, String paquete, boolean activar) {
        Set<String> lista = seleccion(c);
        if (activar && destino(c, paquete) == null) return;
        if (activar ? lista.add(paquete) : lista.remove(paquete)) {
            guardar(c, lista);
        }
    }

    static Intent lanzables() {
        return new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER);
    }

    // El teléfono, el lanzador y los ajustes siguen siempre accesibles.
    static Set<String> reservadas(Context c) {
        Set<String> protegidas = new HashSet<>();
        protegidas.add(c.getPackageName());
        protegidas.add("android");
        protegidas.add("com.android.settings");
        protegidas.add("com.android.systemui");
        protegidas.add("com.android.phone");
        protegidas.add("com.android.dialer");
        protegidas.add("com.google.android.dialer");
        protegidas.add("com.android.permissioncontroller");
        protegidas.add("com.google.android.permissioncontroller");
        protegidas.add("com.android.emergency");
        protegidas.add("com.google.android.apps.safetyhub");
        try {
            TelecomManager tel = c.getSystemService(TelecomManager.class);
            if (tel != null) protegidas.add(tel.getDefaultDialerPackage());
            Intent home = new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_HOME);
            for (ResolveInfo info : c.getPackageManager().queryIntentActivities(home, 0))
                if (info.activityInfo != null) protegidas.add(info.activityInfo.packageName);
        } catch (SecurityException ignored) { }
        return protegidas;
    }

    static boolean admite(ActivityInfo a, Set<String> reservadas) {
        return a != null && a.exported && a.enabled && a.packageName != null && a.name != null
                && !reservadas.contains(a.packageName);
    }

    // Ni un enlace ni los extras del acceso pueden introducir otra acción o una URL.
    // Se revalida MAIN/LAUNCHER al tocar Continuar por si se desinstaló la aplicación.
    static Intent destino(Context c, String paquete) {
        if (paquete == null || paquete.isEmpty() || paquete.length() > 255) return null;
        PackageManager pm = c.getPackageManager();
        Set<String> protegidas = reservadas(c);
        if (protegidas.contains(paquete)) return null;
        try {
            for (ResolveInfo r : pm.queryIntentActivities(lanzables().setPackage(paquete), 0)) {
                ActivityInfo a = r.activityInfo;
                if (admite(a, protegidas) && paquete.equals(a.packageName)) {
                    return lanzables().setComponent(new ComponentName(paquete, a.name))
                            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_RESET_TASK_IF_NEEDED);
                }
            }
        } catch (SecurityException ignored) { }
        return null;
    }
}
