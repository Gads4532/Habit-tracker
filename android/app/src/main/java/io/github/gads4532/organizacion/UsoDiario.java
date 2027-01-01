package io.github.gads4532.organizacion;

import android.Manifest;
import android.app.AppOpsManager;
import android.app.usage.UsageEvents;
import android.app.usage.UsageStatsManager;
import android.content.Context;
import android.content.pm.PackageManager;
import android.os.Process;
import android.os.UserManager;

import java.util.Calendar;

/** Solo contadores de hoy para el paquete solicitado. No se guarda ningún historial. */
final class UsoDiario {
    private UsoDiario() {}

    static final class Lectura {
        final long usado;
        final int aperturas;
        final boolean enPrimerPlano;

        private Lectura(long usado, int aperturas, boolean enPrimerPlano) {
            this.usado = usado;
            this.aperturas = aperturas;
            this.enPrimerPlano = enPrimerPlano;
        }
    }

    private static final Lectura SIN_DATOS = new Lectura(-1, -1, false);
    // Al cambiar de pantalla dentro de la misma app Android suele pausar una
    // actividad y reanudar otra. El salto nunca suma tiempo de uso.
    private static final long CAMBIO_INTERNO_MS = 1000;

    @SuppressWarnings("deprecation") // checkOpNoThrow sigue disponible desde API 24.
    static boolean permitido(Context c) {
        try {
            AppOpsManager permisos = c.getSystemService(AppOpsManager.class);
            if (permisos == null) return false;
            int modo = permisos.checkOpNoThrow(AppOpsManager.OPSTR_GET_USAGE_STATS,
                    Process.myUid(), c.getPackageName());
            return modo == AppOpsManager.MODE_ALLOWED || (modo == AppOpsManager.MODE_DEFAULT
                    && c.checkSelfPermission(Manifest.permission.PACKAGE_USAGE_STATS)
                    == PackageManager.PERMISSION_GRANTED);
        } catch (RuntimeException e) {
            return false;
        }
    }

    static long usado(Context c, String paquete) { return consultar(c, paquete).usado; }
    static int aperturas(Context c, String paquete) { return consultar(c, paquete).aperturas; }
    static boolean enPrimerPlano(Context c, String paquete) {
        return consultar(c, paquete).enPrimerPlano;
    }

    static Lectura consultar(Context c, String paquete) {
        return consultar(c, paquete, System.currentTimeMillis());
    }

    static Lectura consultar(Context c, String paquete, long ahora) {
        if (paquete == null || paquete.isEmpty() || !permitido(c)) return SIN_DATOS;
        try {
            UserManager usuario = c.getSystemService(UserManager.class);
            UsageStatsManager uso = c.getSystemService(UsageStatsManager.class);
            if (uso == null || usuario == null || !usuario.isUserUnlocked()) return SIN_DATOS;
            Calendar dia = Calendar.getInstance();
            dia.setTimeInMillis(ahora);
            dia.set(Calendar.HOUR_OF_DAY, 0);
            dia.set(Calendar.MINUTE, 0);
            dia.set(Calendar.SECOND, 0);
            dia.set(Calendar.MILLISECOND, 0);
            long inicio = dia.getTimeInMillis();
            // Una sesión que ya estaba abierta a medianoche cuenta solo desde
            // las 00:00 locales y no constituye una nueva apertura.
            dia.add(Calendar.DAY_OF_MONTH, -1);
            UsageEvents eventos = uso.queryEvents(dia.getTimeInMillis(), ahora + 1);
            if (eventos == null) return SIN_DATOS;
            return contar(eventos, paquete, inicio, ahora);
        } catch (RuntimeException e) {
            // El usuario puede retirar el permiso mientras Android entrega los eventos.
            return SIN_DATOS;
        }
    }

    @SuppressWarnings("deprecation") // MOVE_TO_* y ACTIVITY_RESUMED/PAUSED son los mismos eventos.
    private static Lectura contar(UsageEvents eventos, String paquete, long inicio, long ahora) {
        UsageEvents.Event evento = new UsageEvents.Event();
        long acumulado = 0, desde = -1, pausa = -1;
        int entradas = 0;
        String pantalla = null;
        while (eventos.getNextEvent(evento)) {
            long t = evento.getTimeStamp();
            if (t > ahora) break;
            int tipo = evento.getEventType();
            boolean propia = paquete.equals(evento.getPackageName());
            if (tipo == UsageEvents.Event.MOVE_TO_FOREGROUND && propia) {
                if (desde < 0) {
                    if (t >= inicio && (pausa < 0 || t - pausa > CAMBIO_INTERNO_MS)) entradas++;
                    desde = Math.max(t, inicio);
                }
                pantalla = evento.getClassName();
                continue;
            }
            if (tipo == UsageEvents.Event.MOVE_TO_FOREGROUND
                    || tipo == UsageEvents.Event.SCREEN_NON_INTERACTIVE
                    || tipo == UsageEvents.Event.KEYGUARD_SHOWN
                    || tipo == UsageEvents.Event.DEVICE_SHUTDOWN
                    || tipo == UsageEvents.Event.DEVICE_STARTUP) {
                pausa = -1; // Salir a otra app o bloquear el teléfono separa dos visitas.
            } else if (propia && desde >= 0 && (tipo == UsageEvents.Event.MOVE_TO_BACKGROUND
                    || tipo == UsageEvents.Event.ACTIVITY_STOPPED)) {
                if (pantalla != null && evento.getClassName() != null
                        && !pantalla.equals(evento.getClassName())) continue;
                pausa = t;
            } else continue;
            if (desde >= 0) acumulado += Math.max(0, t - desde);
            desde = -1;
        }
        if (desde >= 0) acumulado += ahora - desde;
        return new Lectura(acumulado, entradas, desde >= 0);
    }
}
