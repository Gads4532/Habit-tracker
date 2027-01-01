package io.github.gads4532.organizacion;

import android.Manifest;
import android.app.AlarmManager;
import android.app.Application;
import android.app.NotificationManager;
import android.content.Intent;

import org.junit.After;
import org.junit.Before;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.annotation.Config;
import org.robolectric.shadows.ShadowAlarmManager;
import org.robolectric.shadows.ShadowNotificationManager;

import java.util.Calendar;

import static org.junit.Assert.*;
import static org.robolectric.Shadows.shadowOf;

@RunWith(RobolectricTestRunner.class)
@Config(sdk = {24, 35})
public class AvisoSuenoTest {
    private static final String BAJAR = "su|bajar", PREVIO = "su|previo", CAMA = "su|cama";
    private Application app;
    private ShadowAlarmManager alarmas;
    private ShadowNotificationManager avisos;
    private long ahora;

    @Before public void iniciar() {
        app = RuntimeEnvironment.getApplication();
        shadowOf(app).grantPermissions(Manifest.permission.POST_NOTIFICATIONS);
        alarmas = shadowOf(app.getSystemService(AlarmManager.class));
        avisos = shadowOf(app.getSystemService(NotificationManager.class));
        ahora = System.currentTimeMillis();
        AvisoReceptor.appVisible = true;
    }

    @After public void cerrar() {
        AvisoReceptor.appVisible = false;
        AvisoReceptor.cancelar(app, "");
    }

    private long manana(long ms) {
        Calendar c = Calendar.getInstance();
        c.setTimeInMillis(ms);
        c.add(Calendar.DAY_OF_MONTH, 1);
        return c.getTimeInMillis();
    }

    private Intent pendiente(String id) {
        for (ShadowAlarmManager.ScheduledAlarm alarma : alarmas.getScheduledAlarms()) {
            Intent i = shadowOf(alarma.operation).getSavedIntent();
            if (id.equals(i.getStringExtra(AvisoReceptor.EXTRA_ID))) return new Intent(i);
        }
        throw new AssertionError("Falta la alarma de " + id);
    }

    private Intent programar(String id, long cuando) {
        AvisoReceptor.programar(app, id, cuando, "Sueño", "Hora de dormir", false);
        return pendiente(id);
    }

    private void recibir(Intent i) {
        new AvisoReceptor().onReceive(app, i);
    }

    @Test public void actualizaUnAvisoVisibleYRepiteLasTresEtapas() {
        long cuando = ahora + 60_000L;
        for (String id : new String[]{BAJAR, PREVIO, CAMA}) {
            Intent intento = programar(id, cuando);
            recibir(intento);
            assertTrue(AvisoReceptor.dado(app, id, cuando));
            assertEquals(1, avisos.size());
            assertNotNull(avisos.getNotification(id, AvisoReceptor.ID_AVISO));
            assertEquals(manana(cuando), pendiente(id).getLongExtra(AvisoReceptor.EXTRA_CUANDO, 0));
            cuando += 600_000L;
        }
        assertEquals(3, alarmas.getScheduledAlarms().size());
        AvisoReceptor.cancelar(app, PREVIO);
        assertEquals(2, alarmas.getScheduledAlarms().size());
        assertEquals(1, avisos.size());
    }

    @Test public void respetaAlarmasInexactasPorEtapaYOmiteLasSuperadasEnAmbosOrdenes() {
        long inicio = ahora - 600_000L, faltaPoco = ahora - 300_000L, cama = ahora - 1_000L;
        Intent a = programar(BAJAR, inicio);
        Intent b = programar(PREVIO, faltaPoco);
        Intent c = programar(CAMA, cama);
        assertEquals(inicio, programar(BAJAR, manana(inicio)).getLongExtra(AvisoReceptor.EXTRA_CUANDO, 0));
        assertEquals(faltaPoco, programar(PREVIO, manana(faltaPoco)).getLongExtra(AvisoReceptor.EXTRA_CUANDO, 0));
        assertEquals(cama, programar(CAMA, manana(cama)).getLongExtra(AvisoReceptor.EXTRA_CUANDO, 0));
        recibir(a);
        assertEquals(0, avisos.size());
        recibir(c);
        recibir(b);
        assertEquals(1, avisos.size());
        assertFalse(AvisoReceptor.dado(app, BAJAR, inicio));
        assertFalse(AvisoReceptor.dado(app, PREVIO, faltaPoco));
        assertTrue(AvisoReceptor.dado(app, CAMA, cama));
        assertEquals(manana(inicio), pendiente(BAJAR).getLongExtra(AvisoReceptor.EXTRA_CUANDO, 0));
        assertEquals(manana(faltaPoco), pendiente(PREVIO).getLongExtra(AvisoReceptor.EXTRA_CUANDO, 0));
    }

    @Test public void reiniciarRecuperaFuturasYRearmaLasVencidasInclusoDentroDelMargen() {
        long pasada = ahora - 30_000L;
        programar(BAJAR, pasada);
        programar(PREVIO, ahora + 600_000L);
        programar(CAMA, ahora + 900_000L);
        programar("su|desp", pasada);
        for (ShadowAlarmManager.ScheduledAlarm a : alarmas.getScheduledAlarms())
            app.getSystemService(AlarmManager.class).cancel(a.operation);
        assertEquals(0, alarmas.getScheduledAlarms().size());
        AvisoReceptor.restaurar(app, true);
        assertEquals(3, alarmas.getScheduledAlarms().size());
        assertEquals(manana(pasada), pendiente(BAJAR).getLongExtra(AvisoReceptor.EXTRA_CUANDO, 0));
        assertEquals(ahora + 600_000L, pendiente(PREVIO).getLongExtra(AvisoReceptor.EXTRA_CUANDO, 0));
        assertEquals(ahora + 900_000L, pendiente(CAMA).getLongExtra(AvisoReceptor.EXTRA_CUANDO, 0));
    }

    @Test public void cambiarLaHoraODesactivarNoPermiteQueSeRearmeLaAnterior() {
        Intent anterior = programar(PREVIO, ahora + 60_000L);
        Intent actual = programar(PREVIO, ahora + 120_000L);
        recibir(anterior);
        assertEquals(0, avisos.size());
        AvisoReceptor.cancelar(app, PREVIO);
        recibir(actual);
        assertEquals(0, avisos.size());
        assertEquals(0, alarmas.getScheduledAlarms().size());
    }

    @Test @Config(sdk = 35) public void sinPermisosNoSeMarcaEntregado() {
        shadowOf(app).denyPermissions(Manifest.permission.POST_NOTIFICATIONS);
        recibir(programar(CAMA, ahora));
        assertFalse(AvisoReceptor.dado(app, CAMA, ahora));
        assertEquals(0, avisos.size());
        Intent siguiente = pendiente(CAMA);
        assertEquals(manana(ahora), siguiente.getLongExtra(AvisoReceptor.EXTRA_CUANDO, 0));
        shadowOf(app).grantPermissions(Manifest.permission.POST_NOTIFICATIONS);
        recibir(siguiente);
        assertTrue(AvisoReceptor.dado(app, CAMA, manana(ahora)));
        assertEquals(1, avisos.size());
    }
}
