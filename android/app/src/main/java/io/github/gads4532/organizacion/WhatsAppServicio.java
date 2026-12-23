package io.github.gads4532.organizacion;

import android.accessibilityservice.AccessibilityService;
import android.accessibilityservice.AccessibilityServiceInfo;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.os.Handler;
import android.os.Looper;
import android.view.accessibility.AccessibilityEvent;

import java.util.Calendar;
import java.util.Set;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/** Conserva el componente habilitado en las versiones anteriores. Solo recibe los paquetes elegidos. */
public final class WhatsAppServicio extends AccessibilityService {
    private static volatile WhatsAppServicio servicio;
    private final Handler ui = new Handler(Looper.getMainLooper());
    private final ExecutorService lecturas = Executors.newSingleThreadExecutor();
    private int turno;
    private String pendiente;
    private final Runnable revisar = () -> evaluar(pendiente, true);

    static boolean conectado() { return servicio != null; }

    static void actualizar() {
        WhatsAppServicio actual = servicio;
        if (actual != null) actual.ui.post(actual::filtrar);
    }

    private void filtrar() {
        if (servicio != this) return;
        ++turno;
        ui.removeCallbacks(revisar);
        AccessibilityServiceInfo info = getServiceInfo();
        if (info == null) return;
        Set<String> apps = Bloqueos.activas(this);
        apps.removeAll(PausaConfig.reservadas(this));
        apps.removeIf(id -> !new Bloqueos(this, id).activa());
        // Un array vacío significaría «todas» para Android.
        info.packageNames = apps.isEmpty() ? new String[]{getPackageName()} : apps.toArray(new String[0]);
        setServiceInfo(info);
    }

    @Override protected void onServiceConnected() {
        servicio = this;
        filtrar();
    }

    private void detener() {
        if (servicio == this) servicio = null;
        turno++;
        ui.removeCallbacksAndMessages(null);
    }

    @Override public boolean onUnbind(Intent intent) {
        detener();
        return super.onUnbind(intent);
    }

    @Override public void onDestroy() {
        detener();
        lecturas.shutdownNow();
        super.onDestroy();
    }

    @Override public void onInterrupt() {}

    @Override public void onAccessibilityEvent(AccessibilityEvent evento) {
        if (evento == null || evento.getEventType() != AccessibilityEvent.TYPE_WINDOW_STATE_CHANGED
                || evento.getPackageName() == null) return;
        evaluar(evento.getPackageName().toString(), false);
    }

    private void evaluar(String id, boolean vencimiento) {
        if (servicio != this || !Bloqueos.activas(this).contains(id) || PausaConfig.reservadas(this).contains(id)) return;
        int actual = ++turno;
        ui.removeCallbacks(revisar);
        Bloqueos r = new Bloqueos(this, id);
        if (!r.activa()) return;
        if (!vencimiento && (r.motivoHorario(Calendar.getInstance()) != null || r.pendiente(this))) {
            interceptar(id);
            return;
        }
        // Sin acceso de uso, solo se comprueba la franja al abrir o cambiar de pantalla.
        if (!r.conUso() && (r.dias == 0 || !UsoDiario.permitido(this))) return;
        lecturas.execute(() -> {
            UsoDiario.Lectura uso = UsoDiario.consultar(this, id);
            ui.post(() -> {
                if (servicio != this || actual != turno) return;
                if (!uso.enPrimerPlano && uso.usado >= 0) {
                    // Android puede publicar el evento de primer plano después del de Accesibilidad.
                    // Nunca tapar otra aplicación por una consulta que llegó tarde.
                    if (!vencimiento) programar(id, 700);
                    return;
                }
                if (vencimiento && !uso.enPrimerPlano) return;
                if (r.motivoHorario(Calendar.getInstance()) != null || r.pendiente(this)
                        || (r.conUso() && r.motivoUso(uso.usado, uso.aperturas, true) != null)) {
                    interceptar(id);
                    return;
                }
                // Una revisión al llegar al límite. Sin sondeos de uso cada minuto.
                long demora = r.proximoInicio(Calendar.getInstance());
                if (r.minutos > 0) demora = Math.min(demora, r.minutos * 60000L - uso.usado);
                if (demora != Long.MAX_VALUE) programar(id, demora);
            });
        });
    }

    private void programar(String id, long demora) {
        pendiente = id;
        ui.postDelayed(revisar, Math.max(300, demora));
    }

    private void interceptar(String id) {
        try {
            startActivity(WhatsAppRegla.pantalla(this, id));
        } catch (ActivityNotFoundException | SecurityException e) {
            performGlobalAction(GLOBAL_ACTION_HOME);
        }
    }
}
