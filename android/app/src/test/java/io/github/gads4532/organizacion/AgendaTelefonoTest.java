package io.github.gads4532.organizacion;

import android.Manifest;
import android.app.Application;
import android.app.Notification;
import android.app.NotificationManager;
import android.appwidget.AppWidgetHostView;
import android.appwidget.AppWidgetManager;
import android.content.Intent;
import android.view.View;
import android.widget.RemoteViewsService;
import android.widget.TextView;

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
import org.robolectric.shadows.ShadowAppWidgetManager;
import org.robolectric.shadows.ShadowNotificationManager;

import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.Locale;
import java.util.TimeZone;

import static org.junit.Assert.*;
import static org.robolectric.Shadows.shadowOf;

@RunWith(RobolectricTestRunner.class)
@Config(sdk = {24, 34, 35})
public class AgendaTelefonoTest {
    private Application app;
    private ShadowNotificationManager avisos;
    private TimeZone zona;
    private String hoy;

    @Before public void preparar() {
        app = RuntimeEnvironment.getApplication();
        shadowOf(app).grantPermissions(Manifest.permission.POST_NOTIFICATIONS);
        avisos = shadowOf(app.getSystemService(NotificationManager.class));
        zona = TimeZone.getDefault();
        TimeZone.setDefault(TimeZone.getTimeZone("America/Caracas"));
        hoy = new SimpleDateFormat("yyyy-MM-dd", Locale.US).format(new Date());
    }

    @After public void salir() {
        AgendaTelefono.guardar(app, "");
        TimeZone.setDefault(zona);
    }

    private JSONObject fila(String titulo, String hora, boolean hecha) throws Exception {
        return new JSONObject().put("titulo", titulo).put("tipo", "Tarea").put("hora", hora)
                .put("min", 25).put("hecha", hecha);
    }

    private String agenda(boolean panel, int extras) throws Exception {
        JSONArray filas = new JSONArray()
                .put(fila("Resuelto", "07:00", true))
                .put(fila("Pendiente", "", false))
                .put(fila("Lectura", "19:30", false))
                .put(fila("Trabajo", "08:00", false));
        for (int i = 0; i < extras; i++) filas.put(fila("Extra " + i, "", false));
        JSONObject dia = new JSONObject().put("fecha", hoy).put("filas", filas);
        return new JSONObject().put("v", 1).put("panel", panel).put("dias", new JSONArray().put(dia)).toString();
    }

    @Test public void panelPrivadoYUnaSolaNotificacion() throws Exception {
        String plan = agenda(true, 0);
        assertTrue(AgendaTelefono.guardar(app, plan));
        assertTrue(AgendaTelefono.guardar(app, plan));
        assertFalse(AgendaTelefono.guardar(app, plan.replace("08:00", "25:00")));
        assertEquals(1, avisos.size());
        Notification aviso = avisos.getAllNotifications().get(0);
        assertEquals(Notification.VISIBILITY_PRIVATE, aviso.visibility);
        assertEquals("Agenda de hoy", aviso.publicVersion.extras.getString(Notification.EXTRA_TITLE));
        assertTrue(aviso.extras.getString(Notification.EXTRA_TEXT).contains("3 pendientes"));
        assertEquals(AgendaTelefono.ABRIR, shadowOf(aviso.contentIntent).getSavedIntent().getAction());
        assertTrue(AgendaTelefono.guardar(app, ""));
        new AgendaTelefono().onReceive(app, new Intent(Intent.ACTION_BOOT_COMPLETED));
        assertNull(AgendaTelefono.hoy(app));
        assertEquals(0, avisos.size());
    }

    @Test public void widgetSinNotificacionesYCierreDeSesion() throws Exception {
        ShadowAppWidgetManager widgets = shadowOf(AppWidgetManager.getInstance(app));
        int id = widgets.createWidget(AgendaWidget.class, R.layout.agenda_widget);
        assertTrue(AgendaTelefono.guardar(app, agenda(false, 0)));
        View vista = widgets.getViewFor(id);
        assertEquals("1/4", ((TextView) vista.findViewById(R.id.aw_progreso)).getText().toString());
        assertEquals(View.VISIBLE, vista.findViewById(R.id.aw_lista).getVisibility());
        assertEquals(0, avisos.size());
        assertTrue(AgendaTelefono.guardar(app, ""));
        assertEquals(View.GONE, widgets.getViewFor(id).findViewById(R.id.aw_lista).getVisibility());
    }

    @Test public void listaLargaConHorasSinHoraYCompletadas() throws Exception {
        assertTrue(AgendaTelefono.guardar(app, agenda(false, 500)));
        AgendaListaService servicio = Robolectric.buildService(AgendaListaService.class).create().get();
        RemoteViewsService.RemoteViewsFactory lista = servicio.onGetViewFactory(new Intent());
        lista.onCreate();
        assertEquals(504, lista.getCount());
        View v = lista.getViewAt(0).apply(app, new AppWidgetHostView(app));
        TextView detalle = v.findViewById(R.id.aw_detalle), grupo = v.findViewById(R.id.aw_grupo);
        assertTrue(detalle.getText().toString().contains("8:00 AM"));
        lista.getViewAt(1).reapply(app, v);
        assertTrue(detalle.getText().toString().contains("7:30 PM"));
        lista.getViewAt(2).reapply(app, v);
        assertEquals("Sin hora", grupo.getText().toString());
        lista.getViewAt(3).reapply(app, v);
        assertEquals(View.GONE, grupo.getVisibility());
        lista.getViewAt(503).reapply(app, v);
        assertEquals("Completadas", grupo.getText().toString());
        assertTrue(AgendaTelefono.guardar(app, ""));
        lista.onDataSetChanged();
        assertEquals(0, lista.getCount());
        lista.onDestroy();
    }
}
