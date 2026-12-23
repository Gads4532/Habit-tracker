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

    @Test public void copiaDeDosSemanasCompatibleConLaAgendaDeSieteDias() throws Exception {
        JSONObject plan = new JSONObject(agenda(false,0));
        JSONArray semana = plan.getJSONArray("dias"), reserva = new JSONArray();
        java.util.Calendar fecha = java.util.Calendar.getInstance();
        SimpleDateFormat fmt = new SimpleDateFormat("yyyy-MM-dd", Locale.US);
        for (int n = 1; n < 14; n++) {
            fecha.add(java.util.Calendar.DATE, 1);
            (n < 7 ? semana : reserva).put(new JSONObject().put("fecha", fmt.format(fecha.getTime()))
                    .put("filas", new JSONArray().put(fila("Sesión " + n, "12:30",false))));
        }
        plan.put("reserva", reserva);
        assertTrue(AgendaTelefono.guardar(app, plan.toString()));
        var copia = app.getSharedPreferences(AgendaTelefono.CANAL, android.content.Context.MODE_PRIVATE);
        String ultimo = fmt.format(fecha.getTime());
        assertTrue(copia.getString(ultimo, "").contains("Sesión 13"));
        assertNull(AgendaTelefono.dia(app, 7));
        reserva.put(semana.getJSONObject(0));
        assertFalse(AgendaTelefono.guardar(app, plan.toString()));
        assertTrue(copia.contains(ultimo));
        assertTrue(AgendaTelefono.guardar(app, agenda(false,0)));
        assertFalse(copia.contains(ultimo));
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

    @Test public void avisoVisualConservaPendientesYSeRetiraAlCambiarDePerfil() throws Exception {
        String cama = new SimpleDateFormat("HH:mm", Locale.US)
                .format(new Date(System.currentTimeMillis() + 30 * 60000L));
        JSONObject datos = new JSONObject(agenda(true, 0)).put("horaCama", cama).put("avisoDesconexion", true);
        assertTrue(AgendaTelefono.guardar(app, datos.toString()));
        assertEquals(1, avisos.size());
        String detalle = avisos.getAllNotifications().get(0).extras.getString(Notification.EXTRA_TEXT);
        assertTrue(detalle.contains("Desconexión"));
        assertTrue(detalle.contains("3 pendientes"));
        assertFalse(AvisoReceptor.prefs(app).contains("desconexion_plan"));
        assertTrue(AgendaTelefono.guardar(app, agenda(true, 0)));
        assertEquals("", AgendaTelefono.textoDesconexion(app, System.currentTimeMillis()));
        assertFalse(avisos.getAllNotifications().get(0).extras.getString(Notification.EXTRA_TEXT).contains("Desconexión"));
        assertTrue(AgendaTelefono.guardar(app, datos.toString()));
        assertTrue(AgendaTelefono.guardar(app, ""));
        assertEquals("", AgendaTelefono.textoDesconexion(app, System.currentTimeMillis()));
    }

    @Test public void unaHoraAntesCruzaMedianocheYRespetaElHorarioReal() throws Exception {
        SimpleDateFormat fmt = new SimpleDateFormat("yyyy-MM-dd HH:mm", Locale.US);
        long cama = fmt.parse("2026-09-08 00:25").getTime();
        JSONObject datos = new JSONObject(agenda(false, 0)).put("horaCama", "00:25").put("avisoDesconexion", true);
        assertTrue(AgendaTelefono.guardar(app, datos.toString()));
        assertEquals("", AgendaTelefono.textoDesconexion(app, cama - 3600001L));
        assertEquals("Desconexión en 60 min", AgendaTelefono.textoDesconexion(app, cama - 3600000L));
        assertEquals("Desconexión en 1 min", AgendaTelefono.textoDesconexion(app, cama - 1));
        assertEquals("Deja el teléfono", AgendaTelefono.textoDesconexion(app, cama));
        assertEquals("", AgendaTelefono.textoDesconexion(app, cama + 60000L));

        JSONArray dias = new JSONArray().put(new JSONObject().put("inicio", "21:00").put("fin", "06:00"));
        for (int i = 1; i < 7; i++) dias.put(JSONObject.NULL);
        String plan = new JSONObject().put("antes", 15).put("dias", dias).toString();
        assertTrue(DesconexionReceptor.configurar(app, plan));
        long lunes = fmt.parse("2026-09-07 21:00").getTime();
        assertEquals("Desconexión en 60 min", AgendaTelefono.textoDesconexion(app, lunes - 3600000L));
        assertEquals("Deja el teléfono", AgendaTelefono.textoDesconexion(app, cama - 60000L));
        assertEquals("", AgendaTelefono.textoDesconexion(app, cama + 86400000L - 60000L));
        assertEquals(plan, AvisoReceptor.prefs(app).getString("desconexion_plan", ""));
        AvisoReceptor.prefs(app).edit().putLong("vac_desde", lunes).putLong("vac_fin", lunes + 60000L).apply();
        assertEquals("", AgendaTelefono.textoDesconexion(app, lunes));
        assertTrue(DesconexionReceptor.configurar(app, ""));
    }

    @Test public void widgetSinNotificacionesYCierreDeSesion() throws Exception {
        ShadowAppWidgetManager widgets = shadowOf(AppWidgetManager.getInstance(app));
        int id = widgets.createWidget(AgendaWidget.class, R.layout.agenda_widget);
        assertTrue(AgendaTelefono.guardar(app, agenda(false, 0)));
        View vista = widgets.getViewFor(id);
        assertEquals(new SimpleDateFormat("EEE d MMM", new Locale("es")).format(new Date()),
                ((TextView) vista.findViewById(R.id.aw_fecha)).getText().toString());
        assertEquals("1/4", ((TextView) vista.findViewById(R.id.aw_progreso)).getText().toString());
        assertEquals(View.VISIBLE, vista.findViewById(R.id.aw_lista).getVisibility());
        assertEquals(0, avisos.size());
        assertTrue(AgendaTelefono.guardar(app, ""));
        assertEquals(View.GONE, widgets.getViewFor(id).findViewById(R.id.aw_lista).getVisibility());
    }

    @Test public void widgetYPanelCambianDeDiaSinAbrirLaApp() throws Exception {
        ShadowAppWidgetManager widgets = shadowOf(AppWidgetManager.getInstance(app));
        int id = widgets.createWidget(AgendaWidget.class, R.layout.agenda_widget);
        TimeZone.setDefault(TimeZone.getTimeZone("GMT-12:00"));
        hoy = new SimpleDateFormat("yyyy-MM-dd", Locale.US).format(new Date());
        String otra = new SimpleDateFormat("yyyy-MM-dd", Locale.US)
                .format(new Date(System.currentTimeMillis() + 86_400_000L));
        JSONObject datos = new JSONObject(agenda(true, 0));
        datos.getJSONArray("dias").put(new JSONObject().put("fecha", otra)
                .put("filas", new JSONArray().put(fila("Meditar", "08:00", false))));
        assertTrue(AgendaTelefono.guardar(app, datos.toString()));
        TimeZone.setDefault(TimeZone.getTimeZone("GMT+12:00"));
        new AgendaTelefono().onReceive(app, new Intent(Intent.ACTION_TIMEZONE_CHANGED));
        assertEquals(otra, AgendaTelefono.hoy(app).fecha);
        assertEquals("0/1", ((TextView) widgets.getViewFor(id).findViewById(R.id.aw_progreso)).getText().toString());
        assertTrue(avisos.getAllNotifications().get(0).extras.getString(Notification.EXTRA_TITLE).contains("Meditar"));
    }

    @Test public void tramosDelWidgetRespetanLaAgenda() throws Exception {
        JSONArray datos = new JSONArray();
        for (String hora : new String[]{"11:59","12:00","18:59","19:00"})
            datos.put(fila("Meditación", hora, false));
        AgendaTelefono.Dia dia = new AgendaTelefono.Dia(hoy, datos, java.util.Calendar.getInstance());
        String[] tramos = {"Mañana", "Tarde", "", "Noche"};
        for (int i = 0; i < tramos.length; i++) {
            View v = AgendaWidget.fila(app, dia.filas, i).apply(app, new AppWidgetHostView(app));
            TextView tramo = v.findViewById(R.id.aw_grupo);
            if (tramos[i].isEmpty()) assertEquals(View.GONE, tramo.getVisibility());
            else assertEquals(tramos[i], tramo.getText().toString());
        }
    }

    @Test public void listaLargaConHorasSinHoraYCompletadas() throws Exception {
        assertTrue(AgendaTelefono.guardar(app, agenda(false, 500)));
        AgendaListaService servicio = Robolectric.buildService(AgendaListaService.class).create().get();
        RemoteViewsService.RemoteViewsFactory lista = servicio.onGetViewFactory(new Intent());
        lista.onCreate();
        assertEquals(504, lista.getCount());
        View v = lista.getViewAt(0).apply(app, new AppWidgetHostView(app));
        TextView detalle = v.findViewById(R.id.aw_detalle), grupo = v.findViewById(R.id.aw_grupo);
        assertEquals("Mañana", grupo.getText().toString());
        assertTrue(detalle.getText().toString().contains("8:00 AM"));
        lista.getViewAt(1).reapply(app, v);
        assertEquals("Noche", grupo.getText().toString());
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
