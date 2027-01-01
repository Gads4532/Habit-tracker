package io.github.gads4532.organizacion;

import android.app.Application;
import android.appwidget.AppWidgetManager;
import android.content.ComponentName;
import android.content.Intent;
import android.content.pm.ActivityInfo;
import android.content.pm.ApplicationInfo;
import android.content.pm.ResolveInfo;
import android.content.pm.ShortcutInfo;
import android.content.pm.ShortcutManager;
import android.os.Build;

import org.json.JSONObject;
import org.junit.Before;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.Robolectric;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.annotation.Config;

import java.util.Collections;

import static org.junit.Assert.*;
import static org.robolectric.Shadows.shadowOf;

@RunWith(RobolectricTestRunner.class)
@Config(sdk = {24, 35})
public class InicioTelefonoTest {
    private static final String MINIMALIST = "com.qqlabs.minimalistlauncher";
    private Application app;
    private AppWidgetManager widgets;

    @Before public void preparar() {
        app = RuntimeEnvironment.getApplication();
        widgets = AppWidgetManager.getInstance(app);
    }

    @SuppressWarnings("deprecation")
    private void inicio(String paquete) {
        Intent home = new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_HOME);
        ResolveInfo r = new ResolveInfo();
        r.isDefault = true;
        ActivityInfo info = new ActivityInfo();
        info.name = paquete + ".Inicio";
        info.packageName = paquete;
        info.applicationInfo = new ApplicationInfo();
        info.applicationInfo.packageName = paquete;
        info.enabled = info.applicationInfo.enabled = true;
        info.exported = true;
        r.activityInfo = info;
        shadowOf(app.getPackageManager()).setResolveInfosForIntent(home, Collections.singletonList(r));
    }

    @Test public void identificaSoloElInicioPredeterminadoYSinRevelarElPaquete() throws Exception {
        inicio(MINIMALIST);
        JSONObject estado = new JSONObject(InicioTelefono.estado(app));
        assertTrue(estado.getBoolean("minimalist"));
        assertEquals(0, estado.getJSONArray("fijados").length());
        assertFalse(estado.toString().contains(MINIMALIST));
        inicio(MINIMALIST + ".otro");
        assertFalse(InicioTelefono.minimalist(app));
        assertNull(shadowOf(app).getNextStartedActivity());
    }

    @Test public void elEstadoDelWidgetEsIndependienteDelSoporteDeFijacion() throws Exception {
        assertFalse(InicioTelefono.widgetActivo(app, "agenda"));
        shadowOf(widgets).createWidget(AgendaWidget.class, R.layout.agenda_widget);
        assertTrue(InicioTelefono.widgetActivo(app, "agenda"));
        assertFalse(InicioTelefono.widgetActivo(app, "meditacion"));
        assertFalse(InicioTelefono.widgetActivo(app, null));
        JSONObject estado = new JSONObject(InicioTelefono.estado(app));
        assertTrue(estado.getBoolean("widgetAgenda"));
        assertFalse(estado.getBoolean("widgetPausa"));
        shadowOf(widgets).createWidget(PausaWidget.class, R.layout.pausa_widget_lista);
        assertTrue(new JSONObject(InicioTelefono.estado(app)).getBoolean("widgetPausa"));
    }

    @Test public void admiteFijarAccesosSinWidgetsYTambienAlReves() throws Exception {
        inicio(MINIMALIST);
        if (Build.VERSION.SDK_INT < 26) {
            assertFalse(InicioTelefono.admiteWidgets(app));
            assertFalse(InicioTelefono.admiteAccesos(app));
            assertFalse(InicioTelefono.fijar(app, "agenda"));
            return;
        }
        ShortcutManager m = app.getSystemService(ShortcutManager.class);
        shadowOf(m).setIsRequestPinShortcutSupported(false);
        shadowOf(widgets).setRequestPinAppWidgetSupported(true);
        assertTrue(InicioTelefono.admiteWidgets(app));
        assertFalse(InicioTelefono.fijar(app, "agenda"));
        shadowOf(m).setIsRequestPinShortcutSupported(true);
        shadowOf(widgets).setRequestPinAppWidgetSupported(false);
        JSONObject estado = new JSONObject(InicioTelefono.estado(app));
        assertFalse(estado.getBoolean("widgets"));
        assertTrue(estado.getBoolean("accesos"));
        assertTrue(InicioTelefono.fijar(app, "agenda"));
        assertEquals(Collections.singleton("agenda"), InicioTelefono.fijados(app));
        assertNull(shadowOf(app).getNextStartedActivity());
    }

    @Config(sdk = 35)
    @Test public void conservaAccesosOriginalesSinContenidoPrivadoNiDuplicados() {
        inicio(MINIMALIST);
        ShortcutManager m = app.getSystemService(ShortcutManager.class);
        shadowOf(m).setIsRequestPinShortcutSupported(true);
        for (String id : new String[]{null, "", "https://example.com", "pausa.otra", "com.otra"}) {
            assertFalse(InicioTelefono.fijar(app, id));
        }
        assertTrue(m.getPinnedShortcuts().isEmpty());
        String[] opciones = {"agenda", "meditacion", "pausa", "widgets"};
        String[] nombres = {"Agenda de hoy", "Meditación", "Pausa", "Mis widgets"};
        Class<?>[] destinos = {AgendaRapidaActivity.class, MainActivity.class, PausaActivity.class, PanelWidgetsActivity.class};
        for (int i = 0; i < opciones.length; i++) {
            String opcion = opciones[i];
            assertTrue(InicioTelefono.fijar(app, opcion));
            assertTrue(InicioTelefono.fijar(app, opcion));
            assertEquals(i + 1, m.getPinnedShortcuts().size());
            ShortcutInfo info = m.getPinnedShortcuts().stream().filter(a -> a.getId().endsWith("." + opcion))
                    .findFirst().get();
            assertEquals(nombres[i], info.getShortLabel());
            assertEquals(1, info.getIntents().length);
            Intent abrir = info.getIntent();
            assertEquals(new ComponentName(app,destinos[i]), abrir.getComponent());
            assertEquals(i == 1 ? PausaActivity.MEDITAR : Intent.ACTION_MAIN, abrir.getAction());
            assertNull(abrir.getData());
            assertTrue(abrir.getExtras() == null || abrir.getExtras().isEmpty());
        }
        assertEquals(4, InicioTelefono.fijados(app).size());
        assertNull(shadowOf(app).getNextStartedActivity());
    }

    @Config(sdk = 35)
    @Test public void minimalistAdmiteUnAccesoSinDatosPersonalesPorCadaTarjeta() {
        inicio(MINIMALIST);
        ShortcutManager m = app.getSystemService(ShortcutManager.class);
        shadowOf(m).setIsRequestPinShortcutSupported(true);
        for (String tipo : WidgetsAgenda.TIPOS) {
            assertTrue(tipo, InicioTelefono.fijar(app, tipo));
            assertTrue(tipo, InicioTelefono.fijar(app, tipo));
        }
        assertEquals(WidgetsAgenda.TIPOS.length, InicioTelefono.fijados(app).size());
        for (ShortcutInfo info : m.getPinnedShortcuts()) {
            assertTrue(info.getId().startsWith("inicio.mp."));
            String tipo = info.getId().substring("inicio.mp.".length());
            Intent esperado = WidgetsAgenda.destino(app, tipo), real = info.getIntent();
            assertEquals(esperado.getComponent(),real.getComponent());
            assertEquals(esperado.getAction(),real.getAction());
            assertNull(real.getData());
            if (real.getExtras() != null && !real.getExtras().isEmpty()) {
                assertEquals(1, real.getExtras().size());
                assertEquals(tipo, real.getStringExtra("grupoWidget"));
            } else assertTrue("agenda".equals(tipo) || "meditacion".equals(tipo) || "pausa".equals(tipo));
        }
    }

    @Config(sdk = 35)
    @Test public void elAccesoDeHoyAbreLaVistaNativaSinIniciarLaAplicacionPrincipal() {
        inicio(MINIMALIST);
        ShortcutManager m = app.getSystemService(ShortcutManager.class);
        shadowOf(m).setIsRequestPinShortcutSupported(true);
        assertTrue(InicioTelefono.fijar(app, "agenda"));
        Intent abrir = m.getPinnedShortcuts().get(0).getIntent();
        assertNotNull(abrir.resolveActivityInfo(app.getPackageManager(), 0));
        assertTrue(abrir.resolveActivityInfo(app.getPackageManager(), 0).exported);
        var actividad = Robolectric.buildActivity(AgendaRapidaActivity.class, abrir).setup();
        assertFalse(actividad.get().isFinishing());
        assertNull(shadowOf(actividad.get()).getNextStartedActivity());
        actividad.pause().stop().destroy();
    }

    @Config(sdk = 35)
    @Test public void alCambiarAMinimalistElAccesoAnteriorNoImpideCrearUnoNuevo() {
        inicio("test.launcher");
        ShortcutManager m = app.getSystemService(ShortcutManager.class);
        shadowOf(m).setIsRequestPinShortcutSupported(true);
        assertTrue(InicioTelefono.fijar(app, "agenda"));
        inicio(MINIMALIST);
        assertTrue(InicioTelefono.fijados(app).isEmpty());
        assertTrue(InicioTelefono.fijar(app, "agenda"));
        assertEquals(2, m.getPinnedShortcuts().size());
        assertEquals(Collections.singleton("agenda"), InicioTelefono.fijados(app));
    }
}
