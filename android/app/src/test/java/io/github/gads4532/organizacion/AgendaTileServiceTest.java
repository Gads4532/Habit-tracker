package io.github.gads4532.organizacion;

import android.Manifest;
import android.app.Activity;
import android.app.Application;
import android.app.Notification;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.StatusBarManager;
import android.content.ComponentName;
import android.content.Intent;
import android.content.pm.ServiceInfo;
import android.graphics.drawable.Icon;
import android.os.Build;
import android.os.Looper;
import android.service.quicksettings.Tile;
import android.service.quicksettings.TileService;

import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.Robolectric;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.annotation.Config;
import org.robolectric.annotation.Implementation;
import org.robolectric.annotation.Implements;
import org.robolectric.shadows.ShadowStatusBarManager;
import org.robolectric.shadows.ShadowTileService;
import org.robolectric.shadows.ShadowToast;

import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.Locale;
import java.util.concurrent.Executor;
import java.util.function.Consumer;

import static org.junit.Assert.*;
import static org.robolectric.Shadows.shadowOf;

@RunWith(RobolectricTestRunner.class)
@Config(sdk = {24, 34, 35})
public class AgendaTileServiceTest {
    // Robolectric solo simula la variante con Intent. Android 14 exige PendingIntent.
    @Implements(TileService.class)
    public static class Panel extends ShadowTileService {
        @Implementation(minSdk = 34)
        protected void startActivityAndCollapse(PendingIntent pi) throws PendingIntent.CanceledException {
            assertTrue(shadowOf(pi).isImmutable());
            pi.send();
        }
    }

    @Test @Config(shadows = Panel.class)
    public void enAjustesRapidosSoloApareceFechaYSeDesbloqueaAntesDeAbrir() throws Exception {
        AgendaTileService servicio = Robolectric.buildService(AgendaTileService.class).create().get();
        ComponentName nombre = new ComponentName(servicio, AgendaTileService.class);
        ServiceInfo info = servicio.getPackageManager().getServiceInfo(nombre, 0);
        assertTrue(info.exported);
        assertEquals(Manifest.permission.BIND_QUICK_SETTINGS_TILE, info.permission);
        assertEquals(AgendaTileService.class.getName(), servicio.getPackageManager()
                .resolveService(new Intent(TileService.ACTION_QS_TILE).setPackage(servicio.getPackageName()), 0)
                .serviceInfo.name);
        shadowOf(servicio).setLocked(true);
        servicio.onStartListening();
        Tile t = servicio.getQsTile();
        assertEquals("Agenda", t.getLabel());
        assertEquals(Tile.STATE_INACTIVE, t.getState());
        if (Build.VERSION.SDK_INT >= 29) assertEquals(AgendaTileService.fecha(), t.getSubtitle());
        assertNull(shadowOf(RuntimeEnvironment.getApplication()).getNextStartedActivity());
        assertTrue(servicio.isLocked());
        servicio.onClick();
        assertFalse(servicio.isLocked());
        Intent destino = shadowOf(RuntimeEnvironment.getApplication()).getNextStartedActivity();
        assertNotNull(destino);
        assertEquals(AgendaRapidaActivity.class.getName(), destino.getComponent().getClassName());
        assertNull(destino.getData());
        assertNull(destino.getExtras());
        assertTrue((destino.getFlags() & Intent.FLAG_ACTIVITY_EXCLUDE_FROM_RECENTS) != 0);
        assertNull(shadowOf(RuntimeEnvironment.getApplication()).getNextStartedActivity());
    }

    @Implements(value = StatusBarManager.class, minSdk = 33)
    public static class Barra extends ShadowStatusBarManager {
        @Implementation(minSdk = 33)
        protected void requestAddTileService(ComponentName componente, CharSequence texto, Icon icono,
                                          Executor executor, Consumer<Integer> confirmacion) {
            assertEquals(AgendaTileService.class.getName(), componente.getClassName());
            assertEquals("Agenda", texto);
            assertNotNull(icono);
            executor.execute(() -> confirmacion.accept(StatusBarManager.TILE_ADD_REQUEST_RESULT_TILE_ADDED));
        }
    }

    @Test @Config(shadows = Barra.class)
    public void ofreceConfirmacionDelSistemaSiLaVersionLoPermite() {
        Activity a = Robolectric.buildActivity(Activity.class).setup().get();
        boolean admite = Build.VERSION.SDK_INT >= 33;
        assertEquals(admite, AgendaTileService.solicitar(a));
        shadowOf(Looper.getMainLooper()).idle();
        if (admite) assertEquals(a.getString(R.string.agenda_tile_anadido), ShadowToast.getTextOfLatestToast());
        assertNull(shadowOf(a).getNextStartedActivity());
    }

    @Test public void notificacionPrivadaAbreLaAgendaRapidaOLaMeditacion() {
        Application c = RuntimeEnvironment.getApplication();
        shadowOf(c).grantPermissions(Manifest.permission.POST_NOTIFICATIONS);
        String hoy = new SimpleDateFormat("yyyy-MM-dd", Locale.US).format(new Date());
        String plan = "{'v':1,'panel':true,'dias':[{'fecha':'" + hoy + "','filas':[" +
                "{'titulo':'Lectura','tipo':'Hábito','hora':'11:30','min':20,'hecha':false}]}]}";
        try {
            assertTrue(AgendaTelefono.guardar(c, plan));
            Notification n = shadowOf(c.getSystemService(NotificationManager.class)).getAllNotifications().get(0);
            assertEquals(Notification.VISIBILITY_PRIVATE, n.visibility);
            assertTrue(n.publicVersion.actions == null || n.publicVersion.actions.length == 0);
            assertFalse(n.publicVersion.extras.getString(Notification.EXTRA_TITLE).contains("Lectura"));
            assertTrue(n.extras.getString(Notification.EXTRA_TEXT).contains("11:30 AM"));
            assertEquals(AgendaTelefono.ABRIR, shadowOf(n.contentIntent).getSavedIntent().getAction());
            assertEquals(2, n.actions.length);
            assertEquals("Ver agenda", n.actions[0].title.toString());
            assertEquals("Meditación", n.actions[1].title.toString());
            for (Notification.Action accion : n.actions) {
                assertTrue(shadowOf(accion.actionIntent).isImmutable());
                assertTrue(shadowOf(accion.actionIntent).isActivity());
            }
            Intent agenda = shadowOf(n.actions[0].actionIntent).getSavedIntent();
            assertEquals(AgendaRapidaActivity.class.getName(), agenda.getComponent().getClassName());
            Intent meditar = shadowOf(n.actions[1].actionIntent).getSavedIntent();
            assertEquals(MainActivity.class.getName(), meditar.getComponent().getClassName());
            assertEquals(PausaActivity.MEDITAR, meditar.getAction());
        } finally {
            AgendaTelefono.guardar(c, "");
        }
    }
}
