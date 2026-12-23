package io.github.gads4532.organizacion;

import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.os.Build;
import android.os.Bundle;
import android.os.SystemClock;
import android.widget.Toast;

/** Se abre antes que la app elegida. Agotar la cuenta atrás solo habilita el botón. */
public final class PausaPreviaActivity extends Activity {
    private int turno;
    private boolean visible;
    private long fin;

    @Override protected void onCreate(Bundle estado) {
        super.onCreate(estado);
        if (Build.VERSION.SDK_INT >= 33) setRecentsScreenshotEnabled(false);
        iniciar(getIntent(), estado == null ? 0 : estado.getLong("finPausa"));
    }

    @Override protected void onSaveInstanceState(Bundle estado) {
        super.onSaveInstanceState(estado);
        estado.putLong("finPausa", fin);
    }

    @Override protected void onNewIntent(Intent acceso) {
        super.onNewIntent(acceso);
        setIntent(acceso);
        iniciar(acceso, 0);
    }

    @Override protected void onResume() {
        super.onResume();
        visible = true;
    }

    @Override protected void onPause() {
        visible = false;
        super.onPause();
    }

    private void iniciar(Intent acceso, long finAnterior) {
        int actual = ++turno;
        String paquete = PausaAccesos.paquete(acceso);
        if (PausaAccesos.destino(this, paquete) == null) {
            cancelar(paquete);
            return;
        }
        if (interceptar(paquete)) return;
        // Al rotar se conserva el plazo. Solo un toque nuevo en el icono vuelve a empezar.
        long ahora = SystemClock.elapsedRealtime();
        fin = finAnterior == 0 ? ahora + PausaConfig.segundos(this) * 1000L : finAnterior;
        int segundos = (int) ((Math.max(0, fin - ahora) + 999) / 1000);
        setContentView(PausaVista.crear(this, "¿Quieres entrar?", "Tómate un momento para decidir.", segundos,
                this::volver, () -> {
                    if (actual != turno || !visible || isFinishing() || isDestroyed()
                            || SystemClock.elapsedRealtime() < fin) return;
                    turno++;
                    abrir(paquete);
                }));
    }

    private boolean interceptar(String paquete) {
        if (!WhatsAppRegla.PAQUETE.equals(paquete) || !WhatsAppRegla.bloqueado(this)) return false;
        startActivity(WhatsAppRegla.pantalla(this));
        finish();
        return true;
    }

    private void abrir(String paquete) {
        if (interceptar(paquete)) return;
        // La selección o la aplicación instalada pueden haber cambiado durante la pausa.
        Intent destino = PausaAccesos.destino(this, paquete);
        if (destino == null) {
            cancelar(paquete);
            return;
        }
        try {
            startActivity(destino);
            finish();
        } catch (ActivityNotFoundException | SecurityException e) {
            cancelar(paquete);
        }
    }

    private void cancelar(String paquete) {
        if (paquete != null) Toast.makeText(this, "Revisa este acceso en Pausa.", Toast.LENGTH_SHORT).show();
        finish();
    }

    private void volver() {
        if (isFinishing() || isDestroyed()) return;
        turno++;
        Intent inicio = new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_HOME)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
        try { startActivity(inicio); } catch (ActivityNotFoundException | SecurityException ignored) { }
        finish();
    }

    @SuppressWarnings("deprecation")
    @Override public void onBackPressed() { volver(); }
}
