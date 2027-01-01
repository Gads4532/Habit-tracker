package io.github.gads4532.organizacion;

import android.Manifest;
import android.app.AlarmManager;
import android.app.Application;
import android.app.NotificationManager;
import android.content.Intent;

import org.json.JSONArray;
import org.json.JSONObject;
import org.junit.Before;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.annotation.Config;
import org.robolectric.shadows.ShadowAlarmManager;
import org.robolectric.shadows.ShadowNotificationManager;

import static org.junit.Assert.*;
import static org.robolectric.Shadows.shadowOf;

@RunWith(RobolectricTestRunner.class)
@Config(sdk = {24, 35})
public class AvisosAgendaTest {
    private Application app;
    private ShadowAlarmManager alarmas;
    private ShadowNotificationManager avisos;
    private long primera;
    private static final String A = "agenda|2026-12-24|a", B = "agenda|2026-12-25|b";
    private static final String PERSONAL = "agenda|personal-texto|123";

    @Before public void iniciar() {
        app = RuntimeEnvironment.getApplication();
        shadowOf(app).grantPermissions(Manifest.permission.POST_NOTIFICATIONS);
        avisos = shadowOf(app.getSystemService(NotificationManager.class));
        alarmas = shadowOf(app.getSystemService(AlarmManager.class));
        primera = System.currentTimeMillis() + 60_000;
    }

    private JSONObject cita(String id, long cuando) throws Exception {
        return new JSONObject().put("id", id).put("cuando", cuando)
                .put("titulo", "Agenda").put("texto", "Meditar");
    }

    @Test public void unaAlarmaParaTodaLaSemanaYUnaNotificacionPorCita() throws Exception {
        JSONArray lista = new JSONArray().put(cita(A, primera)).put(cita(B, primera));
        for (int i = 1; i <= 138; i++) lista.put(cita(A + i, primera + i * 60_000L));
        assertTrue(AvisosAgenda.guardar(app, lista.toString()));
        assertEquals(140, AvisosAgenda.pendientes(app));
        assertEquals(1, alarmas.getScheduledAlarms().size());
        assertEquals(AlarmManager.RTC_WAKEUP, alarmas.peekNextScheduledAlarm().getType());
        assertEquals(primera, alarmas.peekNextScheduledAlarm().getTriggerAtMs());
        AvisosAgenda.actualizar(app, primera);
        assertEquals(2, avisos.size());
        assertTrue(AvisoReceptor.dado(app, A, primera));
        assertTrue(AvisoReceptor.dado(app, B, primera));
        assertEquals(primera + 60_000L, alarmas.peekNextScheduledAlarm().getTriggerAtMs());
        // Un refresco de la misma agenda no debe repetir los avisos ya enviados.
        assertTrue(AvisosAgenda.guardar(app, lista.toString()));
        assertEquals(138, AvisosAgenda.pendientes(app));
        assertEquals(1, alarmas.getScheduledAlarms().size());
    }

    @Test public void reinicioYActualizacionRecuperanPendientesSinDuplicar() throws Exception {
        assertTrue(AvisosAgenda.guardar(app, new JSONArray().put(cita(B, primera)).toString()));
        AvisoReceptor.programar(app, PERSONAL, primera + 10_000, "Personal", "Recordatorio", true);
        assertEquals(1, AvisoReceptor.personalesPendientes(app));
        AlarmManager gestor = app.getSystemService(AlarmManager.class);
        for (ShadowAlarmManager.ScheduledAlarm alarma : alarmas.getScheduledAlarms()) gestor.cancel(alarma.operation);
        assertEquals(0, alarmas.getScheduledAlarms().size());
        new AgendaTelefono().onReceive(app, new Intent(Intent.ACTION_BOOT_COMPLETED));
        assertEquals(2, alarmas.getScheduledAlarms().size());
        new AgendaTelefono().onReceive(app, new Intent(Intent.ACTION_MY_PACKAGE_REPLACED));
        assertEquals(2, alarmas.getScheduledAlarms().size());
        assertTrue(AvisosAgenda.guardar(app, "[]"));
        assertEquals(1, alarmas.getScheduledAlarms().size());
        assertEquals(primera + 10_000, alarmas.peekNextScheduledAlarm().getTriggerAtMs());
    }

    @Test public void migrarEditarYSalirSinAvisosDeLaCuentaAnterior() throws Exception {
        AvisoReceptor.programar(app, A, primera, "Anterior", "", true);
        Intent anterior = new Intent(shadowOf(alarmas.peekNextScheduledAlarm().operation).getSavedIntent());
        AvisoReceptor.programar(app, "agenda|prueba", primera + 120_000L, "Prueba", "", true);
        assertTrue(AvisosAgenda.guardar(app, new JSONArray().put(cita(A, primera + 60_000L)).toString()));
        assertFalse(AvisosAgenda.guardar(app, new JSONArray().put(cita(PERSONAL, primera)).toString()));
        assertEquals(2, alarmas.getScheduledAlarms().size());
        assertEquals(primera + 60_000L, alarmas.peekNextScheduledAlarm().getTriggerAtMs());
        new AvisoReceptor().onReceive(app, anterior);
        assertEquals(0, avisos.size());
        AvisoReceptor.cancelar(app, "");
        assertEquals(0, alarmas.getScheduledAlarms().size());
        assertEquals(0, AvisosAgenda.pendientes(app));
        AvisosAgenda.actualizar(app, primera + 60_000L);
        assertEquals(0, avisos.size());
    }

    @Test public void refrescarNoBorraLaAlarmaInexactaNiInventaCitasPasadas() throws Exception {
        JSONArray antes = new JSONArray().put(cita(A, primera)).put(cita(B, primera));
        assertTrue(AvisosAgenda.guardar(app, antes.toString()));
        JSONArray despues = new JSONArray().put(cita(A, primera)).put(cita(B, primera - 30_000L)).put(cita(A + "nueva", primera));
        assertTrue(AvisosAgenda.guardar(app, despues.toString(), primera + 60_000L));
        assertEquals(1, AvisosAgenda.pendientes(app));
        AvisosAgenda.actualizar(app, primera + 60_000L);
        assertEquals(1, avisos.size());
        assertTrue(AvisoReceptor.dado(app, A, primera));
        assertTrue(AvisosAgenda.guardar(app, despues.toString(), primera + 90_000L));
        assertEquals(0, AvisosAgenda.pendientes(app));
    }

    @Test @Config(sdk = 35) public void concederPermisoRecuperaLaAlarmaExacta() throws Exception {
        ShadowAlarmManager.setCanScheduleExactAlarms(false);
        assertTrue(AvisosAgenda.guardar(app, new JSONArray().put(cita(A, primera)).toString()));
        assertNotEquals(ShadowAlarmManager.WINDOW_EXACT, alarmas.peekNextScheduledAlarm().getWindowLengthMs());
        ShadowAlarmManager.setCanScheduleExactAlarms(true);
        new AgendaTelefono().onReceive(app, new Intent(AlarmManager.ACTION_SCHEDULE_EXACT_ALARM_PERMISSION_STATE_CHANGED));
        assertEquals(1, alarmas.getScheduledAlarms().size());
        assertEquals(ShadowAlarmManager.WINDOW_EXACT, alarmas.peekNextScheduledAlarm().getWindowLengthMs());
        assertEquals(primera, alarmas.peekNextScheduledAlarm().getTriggerAtMs());
    }

    @Test @Config(sdk = 35) public void noMarcaEntregadoSiAndroidDeniegaNotificaciones() throws Exception {
        shadowOf(app).denyPermissions(Manifest.permission.POST_NOTIFICATIONS);
        assertTrue(AvisosAgenda.guardar(app, new JSONArray().put(cita(A, primera)).put(cita(B, primera + 60_000L)).toString()));
        AvisosAgenda.actualizar(app, primera);
        assertEquals(0, avisos.size());
        assertFalse(AvisoReceptor.dado(app, A, primera));
        shadowOf(app).grantPermissions(Manifest.permission.POST_NOTIFICATIONS);
        AvisosAgenda.actualizar(app, primera + 60_000L);
        assertEquals(1, avisos.size());
        assertTrue(AvisoReceptor.dado(app, B, primera + 60_000L));
    }

    @Test public void vacacionesYAvisosVencidosNoSeRecuperan() throws Exception {
        assertTrue(AvisosAgenda.guardar(app, new JSONArray().put(cita(A, primera)).put(cita(B, primera + 1_800_000L)).toString()));
        AvisosAgenda.actualizar(app, primera + 1_200_000L);
        assertEquals(0, avisos.size());
        assertEquals(1, AvisosAgenda.pendientes(app));
        AvisoReceptor.silencioVacaciones(app, primera, primera + 2_000_000L, 0);
        AvisosAgenda.actualizar(app, primera + 1_800_000L);
        assertEquals(0, avisos.size());
        assertEquals(0, AvisosAgenda.pendientes(app));
    }
}
