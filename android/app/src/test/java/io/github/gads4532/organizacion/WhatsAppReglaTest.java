package io.github.gads4532.organizacion;

import android.app.Application;
import android.content.ComponentName;
import android.content.Intent;
import android.content.IntentFilter;
import android.content.pm.ActivityInfo;
import android.os.Looper;
import android.os.SystemClock;
import android.view.View;
import android.view.accessibility.AccessibilityEvent;

import org.json.JSONArray;
import org.json.JSONObject;
import org.junit.After;
import org.junit.Before;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.Robolectric;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.annotation.Config;
import org.robolectric.shadows.ShadowPackageManager;

import java.util.ArrayList;
import java.util.TimeZone;
import java.util.concurrent.TimeUnit;

import static android.view.accessibility.AccessibilityEvent.TYPE_WINDOW_STATE_CHANGED;
import static org.junit.Assert.*;
import static org.robolectric.Shadows.shadowOf;

@RunWith(RobolectricTestRunner.class)
@Config(sdk = {24, 35})
public class WhatsAppReglaTest {
    private static final String WA = "com.whatsapp";
    private Application app;
    private TimeZone zona;

    @Before public void preparar() {
        app = RuntimeEnvironment.getApplication();
        zona = TimeZone.getDefault();
        AgendaTelefono.guardar(app, "");
    }

    @After public void limpiar() {
        TimeZone.setDefault(zona);
        AgendaTelefono.guardar(app, "");
    }

    private void agenda(boolean... hechas) throws Exception {
        JSONArray filas = new JSONArray();
        for (int i = 0; i < hechas.length; i++) {
            filas.put(new JSONObject().put("titulo", "Actividad " + i).put("tipo", "Tarea")
                    .put("hora", "").put("min", 10).put("hecha", hechas[i]));
        }
        JSONObject dia = new JSONObject().put("fecha", WhatsAppRegla.estado(app).fecha).put("filas", filas);
        assertTrue(AgendaTelefono.guardar(app, new JSONObject().put("v", 1).put("panel", false)
                .put("dias", new JSONArray().put(dia)).toString()));
    }

    private void avanzar(long ms) {
        shadowOf(Looper.getMainLooper()).idleFor(ms, TimeUnit.MILLISECONDS);
    }

    private void confirmar() {
        WhatsAppRegla.Estado inicio = WhatsAppRegla.estado(app);
        long t = SystemClock.elapsedRealtime();
        avanzar(30_000);
        assertTrue(WhatsAppRegla.confirmar(app, inicio, t));
        assertFalse(WhatsAppRegla.bloqueado(app));
    }

    @Test public void soloCuentanLasHechasYLaEsperaEmpiezaAlCumplir() throws Exception {
        WhatsAppRegla.activar(app, 2);
        agenda(true, false, false);
        WhatsAppRegla.Estado pendiente = WhatsAppRegla.estado(app);
        assertEquals(1, pendiente.hechas);
        assertEquals(3, pendiente.total);
        long antes = SystemClock.elapsedRealtime();
        avanzar(30_000);
        agenda(true, true, false);
        assertFalse(WhatsAppRegla.confirmar(app, pendiente, antes));
        WhatsAppRegla.Estado lista = WhatsAppRegla.estado(app);
        long t = SystemClock.elapsedRealtime();
        avanzar(29_999);
        assertFalse(WhatsAppRegla.confirmar(app, lista, t));
        avanzar(1);
        assertTrue(WhatsAppRegla.bloqueado(app));
        assertTrue(WhatsAppRegla.confirmar(app, lista, t));
        assertFalse(WhatsAppRegla.bloqueado(app));
    }

    @Test public void laConfirmacionSobreviveALosCambiosDelDiaPeroNoAPasarDeFecha() throws Exception {
        // El mismo instante corresponde a dos días locales distintos en estas zonas.
        TimeZone.setDefault(TimeZone.getTimeZone("GMT-12:00"));
        WhatsAppRegla.activar(app, 1);
        agenda(true);
        WhatsAppRegla.Estado ayer = WhatsAppRegla.estado(app);
        long t = SystemClock.elapsedRealtime();
        confirmar();
        agenda(true, false);
        assertTrue(WhatsAppRegla.estado(app).confirmada);
        TimeZone.setDefault(TimeZone.getTimeZone("GMT+12:00"));
        assertNotEquals(ayer.fecha, WhatsAppRegla.estado(app).fecha);
        assertTrue(WhatsAppRegla.bloqueado(app));
        agenda(true);
        assertTrue(WhatsAppRegla.estado(app).cumplida);
        assertFalse(WhatsAppRegla.confirmar(app, ayer, t));
        assertTrue(WhatsAppRegla.bloqueado(app));
    }

    @Test public void deshacerReconfigurarYSalirInvalidanLaConfirmacionYElPlazoAnterior() throws Exception {
        WhatsAppRegla.activar(app, 1);
        agenda(true, true);
        WhatsAppRegla.Estado anterior = WhatsAppRegla.estado(app);
        long t = SystemClock.elapsedRealtime();
        confirmar();
        agenda(false, false);
        agenda(true, true);
        assertTrue(WhatsAppRegla.bloqueado(app));
        assertFalse(WhatsAppRegla.confirmar(app, anterior, t));

        anterior = WhatsAppRegla.estado(app);
        confirmar();
        WhatsAppRegla.activar(app, 2);
        assertTrue(WhatsAppRegla.bloqueado(app));
        assertFalse(WhatsAppRegla.confirmar(app, anterior, t));

        anterior = WhatsAppRegla.estado(app);
        confirmar();
        assertTrue(AgendaTelefono.guardar(app, ""));
        assertFalse(WhatsAppRegla.estado(app).activa);
        assertFalse(WhatsAppRegla.bloqueado(app));
        assertEquals(0, WhatsAppRegla.estado(app).hechas);
        agenda(true, true);
        WhatsAppRegla.activar(app, 2);
        assertFalse(WhatsAppRegla.confirmar(app, anterior, t));
        assertTrue(WhatsAppRegla.bloqueado(app));
    }

    @SuppressWarnings("deprecation")
    private AccessibilityEvent evento(int tipo, String paquete) {
        AccessibilityEvent e = AccessibilityEvent.obtain(tipo);
        e.setPackageName(paquete);
        return e;
    }

    @Test public void elServicioSoloIntervieneAlAbrirWhatsAppConLaReglaBloqueada() throws Exception {
        var control = Robolectric.buildService(WhatsAppServicio.class).create();
        WhatsAppServicio servicio = control.get();
        try {
            servicio.onServiceConnected();
            assertTrue(WhatsAppRegla.estado(app).permiso);
            servicio.onAccessibilityEvent(evento(TYPE_WINDOW_STATE_CHANGED, WA));
            assertNull(shadowOf(app).getNextStartedActivity());
            WhatsAppRegla.activar(app, 1);
            servicio.onAccessibilityEvent(null);
            servicio.onAccessibilityEvent(evento(TYPE_WINDOW_STATE_CHANGED, null));
            servicio.onAccessibilityEvent(evento(TYPE_WINDOW_STATE_CHANGED, "com.whatsapp.w4b"));
            servicio.onAccessibilityEvent(evento(TYPE_WINDOW_STATE_CHANGED, "com.android.settings"));
            servicio.onAccessibilityEvent(evento(AccessibilityEvent.TYPE_VIEW_CLICKED, WA));
            assertNull(shadowOf(app).getNextStartedActivity());
            servicio.onAccessibilityEvent(evento(TYPE_WINDOW_STATE_CHANGED, WA));
            comprobarIntercepcion();
            agenda(true);
            confirmar();
            servicio.onAccessibilityEvent(evento(TYPE_WINDOW_STATE_CHANGED, WA));
            assertNull(shadowOf(app).getNextStartedActivity());
        } finally {
            control.destroy();
        }
        assertFalse(WhatsAppRegla.estado(app).permiso);
    }

    private void comprobarIntercepcion() {
        Intent siguiente = shadowOf(app).getNextStartedActivity();
        assertNotNull(siguiente);
        assertEquals(new ComponentName(app, WhatsAppPausaActivity.class), siguiente.getComponent());
        assertTrue((siguiente.getFlags() & Intent.FLAG_ACTIVITY_NEW_TASK) != 0);
        assertNull(shadowOf(app).getNextStartedActivity());
    }

    @Test public void elAccesoDePausaRevisaLaReglaAlAbrirYTambienAlContinuar() {
        ShadowPackageManager pm = shadowOf(app.getPackageManager());
        ComponentName nombre = new ComponentName(WA, WA + ".Inicio");
        ActivityInfo info = pm.addActivityIfNotPresent(nombre);
        info.enabled = info.exported = info.applicationInfo.enabled = true;
        pm.addOrUpdateActivity(info);
        IntentFilter filtro = new IntentFilter(Intent.ACTION_MAIN);
        filtro.addCategory(Intent.CATEGORY_LAUNCHER);
        pm.addIntentFilterForActivity(nombre, filtro);
        PausaConfig.elegir(app, WA, true);
        PausaConfig.segundos(app, 3);
        Intent acceso = PausaAccesos.pausa(app, WA);
        var control = Robolectric.buildActivity(PausaPreviaActivity.class, acceso).setup();
        try {
            avanzar(4_000);
            WhatsAppRegla.activar(app, 1);
            ArrayList<View> botones = new ArrayList<>();
            control.get().getWindow().getDecorView().findViewsWithText(botones,
                    app.getString(R.string.pausa_continuar), View.FIND_VIEWS_WITH_TEXT);
            assertEquals(1, botones.size());
            assertTrue(botones.get(0).performClick());
            comprobarIntercepcion();
        } finally {
            control.pause().stop().destroy();
        }
        var siguiente = Robolectric.buildActivity(PausaPreviaActivity.class, acceso).create();
        assertTrue(siguiente.get().isFinishing());
        comprobarIntercepcion();
        siguiente.destroy();
    }
}
