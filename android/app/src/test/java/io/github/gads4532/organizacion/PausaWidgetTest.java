package io.github.gads4532.organizacion;

import android.app.Application;
import android.app.PendingIntent;
import android.appwidget.AppWidgetManager;
import android.content.ComponentName;
import android.content.Intent;
import android.content.IntentFilter;
import android.content.pm.ActivityInfo;
import android.net.Uri;
import android.view.View;
import android.widget.RemoteViewsService;
import android.widget.TextView;

import org.junit.Before;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.Robolectric;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.annotation.Config;
import org.robolectric.shadows.ShadowAppWidgetManager;
import org.robolectric.shadows.ShadowPackageManager;

import static org.junit.Assert.*;
import static org.robolectric.Shadows.shadowOf;

@RunWith(RobolectricTestRunner.class)
@Config(sdk = {24, 35})
public class PausaWidgetTest {
    private static final String APP = "prueba.pausa.lectura";
    private Application contexto;
    private ShadowPackageManager pm;

    @Before public void preparar() {
        contexto = RuntimeEnvironment.getApplication();
        pm = shadowOf(contexto.getPackageManager());
        instalar(APP, "Lectura", "Portada");
    }

    private void instalar(String paquete, String nombre, String actividad) {
        ComponentName componente = new ComponentName(paquete, paquete + "." + actividad);
        ActivityInfo app = pm.addActivityIfNotPresent(componente);
        app.exported = app.enabled = app.applicationInfo.enabled = true;
        app.nonLocalizedLabel = nombre;
        pm.addOrUpdateActivity(app);
        IntentFilter filtro = new IntentFilter(Intent.ACTION_MAIN);
        filtro.addCategory(Intent.CATEGORY_LAUNCHER);
        pm.addIntentFilterForActivity(componente, filtro);
    }

    @Test public void laCabeceraAbreElSelectorYLaListaReflejaLosCambios() {
        ShadowAppWidgetManager gestor = shadowOf(AppWidgetManager.getInstance(contexto));
        int id = gestor.createWidget(PausaWidget.class, R.layout.pausa_widget_lista);
        assertEquals(View.VISIBLE, gestor.getViewFor(id).findViewById(R.id.pausa_widget_vacio).getVisibility());
        PausaConfig.elegir(contexto, APP, true);
        View vista = gestor.getViewFor(id);
        assertEquals(View.VISIBLE, vista.findViewById(R.id.pausa_widget_apps).getVisibility());
        vista.findViewById(R.id.pausa_widget_cabecera).performClick();
        assertEquals(new ComponentName(contexto, PausaActivity.class),
                shadowOf(contexto).getNextStartedActivity().getComponent());
        PausaConfig.elegir(contexto, APP, false);
        assertEquals(View.GONE, gestor.getViewFor(id).findViewById(R.id.pausa_widget_apps).getVisibility());
    }

    @Test public void alDesinstalarLaUltimaAppElWidgetVuelveAMostrarElSelector() {
        PausaConfig.elegir(contexto, APP, true);
        ShadowAppWidgetManager gestor = shadowOf(AppWidgetManager.getInstance(contexto));
        int id = gestor.createWidget(PausaWidget.class, R.layout.pausa_widget_lista);
        assertEquals(View.VISIBLE, gestor.getViewFor(id).findViewById(R.id.pausa_widget_apps).getVisibility());
        pm.removeActivity(new ComponentName(APP, APP + ".Portada"));
        pm.removePackage(APP);
        new PausaWidget().onReceive(contexto, new Intent(Intent.ACTION_PACKAGE_FULLY_REMOVED,
                Uri.fromParts("package", APP, null)));
        assertEquals(View.VISIBLE, gestor.getViewFor(id).findViewById(R.id.pausa_widget_vacio).getVisibility());
    }

    @Test public void soloAplicacionesElegidasVigentesSinDuplicados() {
        instalar(APP, "Lectura", "OtraPortada");
        instalar("prueba.audio", "Audio", "Inicio");
        instalar("prueba.videos", "Vídeos", "Inicio");
        PausaConfig.elegir(contexto, APP, true);
        PausaConfig.elegir(contexto, "prueba.audio", true);
        PausaListaService servicio = Robolectric.buildService(PausaListaService.class).create().get();
        RemoteViewsService.RemoteViewsFactory lista = servicio.onGetViewFactory(new Intent());
        lista.onCreate();
        assertEquals(2, lista.getCount());
        View fila = lista.getViewAt(0).apply(contexto, null);
        assertEquals("Audio", ((TextView) fila.findViewById(R.id.pausa_widget_app)).getText().toString());
        pm.removeActivity(new ComponentName("prueba.audio", "prueba.audio.Inicio"));
        pm.removePackage("prueba.audio");
        lista.onDataSetChanged();
        assertEquals(1, lista.getCount());
        assertNull(lista.getViewAt(1));
        lista.onDestroy();
        assertEquals(0, lista.getCount());
    }

    @Test public void plantillaAbreSoloLaPausaYVuelveAValidarLaSeleccion() throws Exception {
        PausaConfig.elegir(contexto, APP, true);
        PendingIntent plantilla = PausaWidget.plantilla(contexto);
        assertNull(shadowOf(plantilla).getSavedIntent().getData());
        plantilla.send(contexto, 0, new Intent().setData(Uri.fromParts("package", APP, null)));
        Intent entrada = shadowOf(contexto).getNextStartedActivity();
        assertEquals(new ComponentName(contexto, PausaPreviaActivity.class), entrada.getComponent());
        assertEquals(APP, PausaAccesos.paquete(entrada));
        PausaConfig.elegir(contexto, APP, false);
        PausaPreviaActivity pausa = Robolectric.buildActivity(PausaPreviaActivity.class, entrada).create().get();
        assertTrue(pausa.isFinishing());
        assertNull(shadowOf(contexto).getNextStartedActivity());
    }
}
