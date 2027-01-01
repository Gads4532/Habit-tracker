package io.github.gads4532.organizacion;

import android.app.Activity;
import android.app.PendingIntent;
import android.app.StatusBarManager;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.graphics.drawable.Icon;
import android.os.Build;
import android.service.quicksettings.Tile;
import android.service.quicksettings.TileService;
import android.widget.Toast;

import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.Locale;

/** Acceso del sistema que no depende del lanzador ni del permiso de notificaciones. */
public final class AgendaTileService extends TileService {
    @Override public void onStartListening() {
        super.onStartListening();
        Tile t = getQsTile();
        if (t == null) return;
        // La cortina puede mostrarse con el teléfono bloqueado. Solo fecha y etiqueta.
        t.setLabel(getString(R.string.agenda_rapida_tile));
        t.setContentDescription(getString(R.string.agenda_widget_abrir));
        t.setState(Tile.STATE_INACTIVE); // Acceso directo, sin interruptor.
        if (Build.VERSION.SDK_INT >= 29) t.setSubtitle(fecha());
        t.updateTile();
    }

    static String fecha() {
        return new SimpleDateFormat("EEEE d MMM", new Locale("es")).format(new Date());
    }

    @Override public void onClick() {
        super.onClick();
        if (isLocked()) unlockAndRun(this::abrir);
        else abrir();
    }

    private static Intent destino(Context c) {
        return new Intent(c, AgendaRapidaActivity.class)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP
                        | Intent.FLAG_ACTIVITY_SINGLE_TOP | Intent.FLAG_ACTIVITY_EXCLUDE_FROM_RECENTS);
    }

    static PendingIntent acceso(Context c) {
        return PendingIntent.getActivity(c, 2454, destino(c), PendingIntent.FLAG_IMMUTABLE);
    }

    @SuppressWarnings("deprecation")  // Android 7–13 solo admite Intent.
    private void abrir() {
        if (Build.VERSION.SDK_INT >= 34) startActivityAndCollapse(acceso(this));
        else startActivityAndCollapse(destino(this));
    }

    /** Android decide si muestra la confirmación. En versiones anteriores se añade desde Editar. */
    static boolean solicitar(Activity a) {
        if (Build.VERSION.SDK_INT < 33 || a.isFinishing() || a.isDestroyed()) return false;
        a.runOnUiThread(() -> {
            if (a.isFinishing() || a.isDestroyed()) return;
            StatusBarManager barra = a.getSystemService(StatusBarManager.class);
            if (barra != null) {
                try {
                    barra.requestAddTileService(new ComponentName(a, AgendaTileService.class),
                            a.getString(R.string.agenda_rapida_tile),
                            Icon.createWithResource(a, R.drawable.ic_agenda_rapida),
                            a.getMainExecutor(), resultado -> {
                                if (resultado == StatusBarManager.TILE_ADD_REQUEST_RESULT_TILE_NOT_ADDED) return;
                                boolean activo = resultado == StatusBarManager.TILE_ADD_REQUEST_RESULT_TILE_ADDED
                                        || resultado == StatusBarManager.TILE_ADD_REQUEST_RESULT_TILE_ALREADY_ADDED;
                                Toast.makeText(a.getApplicationContext(), activo ? R.string.agenda_tile_anadido
                                        : R.string.agenda_tile_manual, Toast.LENGTH_LONG).show();
                            });
                    return;
                } catch (IllegalStateException | SecurityException ignored) { }
            }
            Toast.makeText(a, R.string.agenda_tile_manual, Toast.LENGTH_LONG).show();
        });
        return true;
    }
}
