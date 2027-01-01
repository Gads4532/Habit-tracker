package io.github.gads4532.organizacion;

import android.app.AppOpsManager;
import android.app.Application;
import android.app.usage.UsageEvents;
import android.app.usage.UsageStatsManager;
import android.os.Process;
import android.os.UserManager;

import org.junit.After;
import org.junit.Before;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.annotation.Config;
import org.robolectric.shadows.ShadowUsageStatsManager;

import java.util.Calendar;
import java.util.TimeZone;

import static android.app.usage.UsageEvents.Event.ACTIVITY_PAUSED;
import static android.app.usage.UsageEvents.Event.ACTIVITY_RESUMED;
import static org.junit.Assert.*;
import static org.robolectric.Shadows.shadowOf;

@RunWith(RobolectricTestRunner.class)
@Config(sdk = {24, 35})
public class UsoDiarioTest {
    private static final String APP = "ejemplo.uso";
    private Application app;
    private TimeZone zona;
    private long ahora, inicio;

    @Before public void preparar() {
        app = RuntimeEnvironment.getApplication();
        zona = TimeZone.getDefault();
        TimeZone.setDefault(TimeZone.getTimeZone("America/Caracas"));
        Calendar dia = Calendar.getInstance();
        dia.clear();
        dia.set(2035, Calendar.MARCH, 3, 0, 0);
        inicio = dia.getTimeInMillis();
        dia.add(Calendar.HOUR_OF_DAY, 10);
        ahora = dia.getTimeInMillis();
        permiso(AppOpsManager.MODE_ALLOWED);
    }

    @After public void restaurar() { TimeZone.setDefault(zona); }

    private void permiso(int modo) {
        shadowOf(app.getSystemService(AppOpsManager.class)).setMode(
                AppOpsManager.OPSTR_GET_USAGE_STATS, Process.myUid(), app.getPackageName(), modo);
    }

    private void evento(String paquete, String pantalla, long fecha, int tipo) {
        shadowOf(app.getSystemService(UsageStatsManager.class)).addEvent(
                ShadowUsageStatsManager.EventBuilder.buildEvent().setEventType(tipo)
                        .setPackage(paquete).setClass(pantalla).setTimeStamp(fecha).build());
    }

    @Test public void sinAccesoNoConfundirConUsoCero() {
        assertTrue(UsoDiario.permitido(app));
        assertEquals(0, UsoDiario.usado(app, APP));
        assertEquals(0, UsoDiario.aperturas(app, APP));
        evento(APP, "Inicio", System.currentTimeMillis() - 100, ACTIVITY_RESUMED);
        assertTrue(UsoDiario.enPrimerPlano(app, APP));
        permiso(AppOpsManager.MODE_IGNORED);
        assertFalse(UsoDiario.permitido(app));
        assertEquals(-1, UsoDiario.usado(app, APP));
        assertEquals(-1, UsoDiario.aperturas(app, APP));
        assertFalse(UsoDiario.enPrimerPlano(app, APP));
        permiso(AppOpsManager.MODE_ALLOWED);
        shadowOf(app.getSystemService(UserManager.class)).setUserUnlocked(false);
        assertEquals(-1, UsoDiario.usado(app, APP));
    }

    @Test public void cuentaSoloDesdeLaMedianocheLocal() {
        evento(APP, "Inicio", inicio - 60000, ACTIVITY_RESUMED);
        evento(APP, "Inicio", inicio - 50000, ACTIVITY_PAUSED);
        evento(APP, "Inicio", inicio - 5000, ACTIVITY_RESUMED);
        evento(APP, "Inicio", inicio + 7500, ACTIVITY_PAUSED);
        evento(APP, "Inicio", ahora - 2500, ACTIVITY_RESUMED);
        evento(APP, "Inicio", ahora + 100, ACTIVITY_PAUSED);
        UsoDiario.Lectura hoy = UsoDiario.consultar(app, APP, ahora);
        assertEquals(10000, hoy.usado);
        assertEquals(1, hoy.aperturas);
        assertTrue(hoy.enPrimerPlano);
    }

    @Test public void cambioDePantallaInternoYReanudacionesNoDuplicanLaEntrada() {
        evento(APP, "Inicio", ahora - 20000, ACTIVITY_RESUMED);
        evento(APP, "Inicio", ahora - 19000, ACTIVITY_RESUMED);
        evento(APP, "Inicio", ahora - 12000, ACTIVITY_PAUSED);
        evento(APP, "Ajustes", ahora - 11900, ACTIVITY_RESUMED);
        evento(APP, "Inicio", ahora - 11800, UsageEvents.Event.ACTIVITY_STOPPED);
        evento("otra.app", "Servicio", ahora - 10000, UsageEvents.Event.FOREGROUND_SERVICE_START);
        UsoDiario.Lectura hoy = UsoDiario.consultar(app, APP, ahora);
        assertEquals(19900, hoy.usado);
        assertEquals(1, hoy.aperturas);
        assertTrue(hoy.enPrimerPlano);
        evento(APP, "Ajustes", ahora - 500, ACTIVITY_PAUSED);
        hoy = UsoDiario.consultar(app, APP, ahora);
        assertEquals(19400, hoy.usado);
        assertFalse(hoy.enPrimerPlano);
    }

    @Test public void otraAppOLaPantallaApagadaInterrumpenElUso() {
        evento(APP, "Inicio", ahora - 30000, ACTIVITY_RESUMED);
        evento("otra.app", "Inicio", ahora - 20000, ACTIVITY_RESUMED);
        evento(APP, "Inicio", ahora - 19900, ACTIVITY_RESUMED);
        evento("android", "Android", ahora - 5000, UsageEvents.Event.SCREEN_NON_INTERACTIVE);
        UsoDiario.Lectura hoy = UsoDiario.consultar(app, APP, ahora);
        assertEquals(24900, hoy.usado);
        assertEquals(2, hoy.aperturas);
        assertFalse(hoy.enPrimerPlano);
        assertFalse(UsoDiario.consultar(app, "otra.app", ahora).enPrimerPlano);
    }
}
