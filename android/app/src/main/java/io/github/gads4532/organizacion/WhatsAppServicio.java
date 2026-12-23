package io.github.gads4532.organizacion;

import android.accessibilityservice.AccessibilityService;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.view.accessibility.AccessibilityEvent;

/** Android filtra por paquete y tipo de evento. Nunca se solicita el contenido de una ventana. */
public final class WhatsAppServicio extends AccessibilityService {
    private static volatile boolean conectado;

    static boolean conectado() { return conectado; }

    @Override protected void onServiceConnected() { conectado = true; }

    @Override public boolean onUnbind(Intent intent) {
        conectado = false;
        return super.onUnbind(intent);
    }

    @Override public void onDestroy() {
        conectado = false;
        super.onDestroy();
    }

    @Override public void onInterrupt() {}

    @Override public void onAccessibilityEvent(AccessibilityEvent evento) {
        if (evento == null || evento.getEventType() != AccessibilityEvent.TYPE_WINDOW_STATE_CHANGED
                || !WhatsAppRegla.PAQUETE.equals(evento.getPackageName() == null ? null : evento.getPackageName().toString())
                || !WhatsAppRegla.bloqueado(this)) return;
        try {
            startActivity(WhatsAppRegla.pantalla(this));
        } catch (ActivityNotFoundException | SecurityException e) {
            performGlobalAction(GLOBAL_ACTION_HOME);
        }
    }
}
