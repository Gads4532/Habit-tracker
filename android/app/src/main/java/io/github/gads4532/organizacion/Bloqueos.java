package io.github.gads4532.organizacion;

import android.content.Context;
import android.content.SharedPreferences;

import java.util.ArrayList;
import java.util.Calendar;
import java.util.Collections;
import java.util.HashSet;
import java.util.Locale;
import java.util.Set;

/** Reglas del teléfono, independientes por app. Basta que una impida el acceso. */
final class Bloqueos {
    final String paquete;
    int meta, desde, hasta, dias, minutos, aperturas;
    boolean siempre;
    long finPausa;

    private static SharedPreferences indice(Context c) {
        return c.getSharedPreferences("bloqueos_elegidos", Context.MODE_PRIVATE);
    }

    static Set<String> activas(Context c) {
        Set<String> ids = new HashSet<>(indice(c).getStringSet("apps", Collections.emptySet()));
        if (WhatsAppRegla.prefs(c, WhatsAppRegla.PAQUETE).contains("cantidad")) ids.add(WhatsAppRegla.PAQUETE);
        return ids;
    }

    Bloqueos(Context c, String paquete) {
        this.paquete = paquete;
        SharedPreferences p = WhatsAppRegla.prefs(c, paquete);
        meta = p.getInt("cantidad", 0);
        siempre = p.getBoolean("siempre", false);
        finPausa = p.getLong("finPausa", 0);
        dias = p.getInt("dias", 0);
        desde = p.getInt("desde", 22*60);
        hasta = p.getInt("hasta", 7*60);
        minutos = p.getInt("minutos", 0);
        aperturas = p.getInt("aperturas", 0);
    }

    boolean conUso() { return minutos > 0 || aperturas > 0; }
    boolean activa() {
        return meta > 0 || siempre || finPausa > System.currentTimeMillis() || dias != 0 || conUso();
    }

    boolean reduce(Bloqueos previa) {
        return (previa.siempre && !siempre) || meta < previa.meta
                || (previa.finPausa > System.currentTimeMillis() && finPausa < previa.finPausa)
                || (previa.minutos > 0 && (minutos == 0 || minutos > previa.minutos))
                || (previa.aperturas > 0 && (aperturas == 0 || aperturas > previa.aperturas))
                || (previa.dias != 0 && (desde != previa.desde || hasta != previa.hasta || (previa.dias & dias) != previa.dias));
    }

    void guardar(Context c) {
        if (meta < 0 || meta > 99 || minutos < 0 || minutos >= 1440 || aperturas < 0 || aperturas > 999
                || dias < 0 || dias > 127 || desde < 0 || desde >= 1440 || hasta < 0 || hasta >= 1440
                || (dias != 0 && desde == hasta)) throw new IllegalArgumentException("Revisa los límites");
        if (!activa()) { borrar(c); return; }
        synchronized (WhatsAppRegla.class) {
            SharedPreferences p = WhatsAppRegla.prefs(c, paquete);
            SharedPreferences.Editor ed = p.edit().putBoolean("siempre", siempre).putLong("finPausa", finPausa)
                    .putInt("dias", dias).putInt("desde", desde).putInt("hasta", hasta)
                    .putInt("minutos", minutos).putInt("aperturas", aperturas);
            if (meta != p.getInt("cantidad", 0))
                ed.remove("confirmada").putLong("revision", p.getLong("revision", 0) + 1);
            if (meta > 0) ed.putInt("cantidad", meta); else ed.remove("cantidad");
            ed.apply();
            Set<String> ids = activas(c);
            ids.add(paquete);
            indice(c).edit().putStringSet("apps", ids).apply();
        }
        WhatsAppServicio.actualizar();
    }

    void borrar(Context c) {
        synchronized (WhatsAppRegla.class) {
            SharedPreferences p = WhatsAppRegla.prefs(c, paquete);
            p.edit().clear().putLong("revision", p.getLong("revision", 0) + 1).apply();
            Set<String> ids = activas(c);
            ids.remove(paquete);
            indice(c).edit().putStringSet("apps", ids).apply();
        }
        WhatsAppServicio.actualizar();
    }

    static void borrarTodo(Context c) {
        for (String id : activas(c)) new Bloqueos(c, id).borrar(c);
    }

    // Los días indican cuándo comienza el intervalo. El final ya permite entrar.
    boolean enHorario(Calendar ahora) {
        int dia = (ahora.get(Calendar.DAY_OF_WEEK) + 5) % 7;
        int m = ahora.get(Calendar.HOUR_OF_DAY) * 60 + ahora.get(Calendar.MINUTE);
        if (desde > hasta && m < hasta) dia = (dia + 6) % 7;
        return (dias & (1 << dia)) != 0 && (desde < hasta ? m >= desde && m < hasta : m >= desde || m < hasta);
    }

    long proximoInicio(Calendar ahora) {
        if (dias == 0) return Long.MAX_VALUE;
        Calendar inicio = (Calendar) ahora.clone();
        inicio.set(Calendar.HOUR_OF_DAY, desde / 60);
        inicio.set(Calendar.MINUTE, desde % 60);
        inicio.set(Calendar.SECOND, 0);
        inicio.set(Calendar.MILLISECOND, 0);
        for (int i = 0; i <= 7; i++) {
            int dia = (inicio.get(Calendar.DAY_OF_WEEK) + 5) % 7;
            if ((dias & (1 << dia)) != 0 && inicio.after(ahora))
                return inicio.getTimeInMillis() - ahora.getTimeInMillis();
            inicio.add(Calendar.DATE, 1);
        }
        return Long.MAX_VALUE;
    }

    static String hora(int m) {
        return String.format(Locale.US, "%d:%02d %s", (m/60 + 11) % 12 + 1, m%60, m < 720 ? "AM" : "PM");
    }

    static String resumen(Context c, String paquete) {
        if (!activas(c).contains(paquete)) return "";
        Bloqueos r = new Bloqueos(c, paquete);
        ArrayList<String> etiquetas = new ArrayList<>();
        if (r.siempre) etiquetas.add("Bloqueo total");
        if (r.finPausa > System.currentTimeMillis()) etiquetas.add("Pausa temporal");
        if (r.meta > 0) etiquetas.add("Agenda · " + r.meta + (r.meta == 1 ? " actividad" : " actividades"));
        if (r.dias != 0) etiquetas.add(hora(r.desde) + " – " + hora(r.hasta));
        if (r.minutos > 0) etiquetas.add(r.minutos + " min al día");
        if (r.aperturas > 0) etiquetas.add(r.aperturas + (r.aperturas == 1 ? " apertura" : " aperturas"));
        return android.text.TextUtils.join(" · ", etiquetas);
    }

    String motivoHorario(Calendar ahora) {
        if (siempre) return "Bloqueo total activo";
        if (finPausa > ahora.getTimeInMillis()) return "Pausa temporal · quedan "
                + ((finPausa - ahora.getTimeInMillis() + 59999) / 60000) + " min";
        if (dias != 0 && enHorario(ahora)) return "Horario de bloqueo hasta las " + hora(hasta);
        return null;
    }

    String motivoUso(long uso, int entradas, boolean abierta) {
        if (uso < 0 || entradas < 0) return "Falta acceso a los datos de uso. Revisa los permisos de Android.";
        if (minutos > 0 && uso >= minutos * 60000L) return "Alcanzaste el límite de " + minutos + " min de hoy.";
        if (aperturas > 0 && (abierta ? entradas > aperturas : entradas >= aperturas))
            return "Alcanzaste el límite de aperturas de hoy.";
        return null;
    }

    String motivo(Context c, boolean abierta) {
        String horario = motivoHorario(Calendar.getInstance());
        if (horario != null || !conUso()) return horario;
        UsoDiario.Lectura uso = UsoDiario.consultar(c, paquete);
        return motivoUso(uso.usado, uso.aperturas, abierta);
    }

    boolean pendiente(Context c) {
        return meta > 0 && !WhatsAppRegla.estado(c, paquete).confirmada;
    }

    static boolean bloqueada(Context c, String id, boolean abierta) {
        if (!activas(c).contains(id) || PausaConfig.reservadas(c).contains(id)) return false;
        Bloqueos r = new Bloqueos(c, id);
        return r.motivo(c, abierta) != null || r.pendiente(c);
    }
}
