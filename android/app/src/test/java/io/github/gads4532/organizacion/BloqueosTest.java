package io.github.gads4532.organizacion;

import android.content.Context;
import android.content.Intent;
import android.os.Looper;
import android.os.SystemClock;
import android.view.accessibility.AccessibilityEvent;

import org.json.JSONArray;
import org.json.JSONObject;
import org.junit.After;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.Robolectric;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.annotation.Config;

import java.util.Calendar;
import java.util.concurrent.TimeUnit;
import static org.junit.Assert.*;
import static org.robolectric.Shadows.shadowOf;

@RunWith(RobolectricTestRunner.class)
@Config(sdk = {24,35})
public class BloqueosTest {
    private static final String APP = "com.ejemplo.musica";
    private final Context c = RuntimeEnvironment.getApplication();
    private final Bloqueos r = new Bloqueos(c,APP);

    @After public void cerrar() {
        AgendaTelefono.guardar(c,"");
    }

    private Calendar lunes(int hora, int minuto) {
        Calendar instante = Calendar.getInstance();
        instante.clear();
        instante.set(2026, Calendar.DECEMBER, 14, hora, minuto, 0);
        return instante;
    }

    @Test public void diasDeInicioConMedianocheYFinalExclusivo() {
        r.dias = 1;
        r.desde = 22*60+15;
        r.hasta = 7*60;
        assertFalse(r.enHorario(lunes(6,0)));
        assertFalse(r.enHorario(lunes(22,14)));
        assertEquals(60000L, r.proximoInicio(lunes(22,14)));
        assertEquals(7*86400000L, r.proximoInicio(lunes(22,15)));
        assertTrue(r.enHorario(lunes(22,15)));
        assertTrue(r.enHorario(lunes(24,0)));
        assertTrue(r.enHorario(lunes(30,59)));
        assertFalse(r.enHorario(lunes(31,0)));
        assertFalse(r.enHorario(lunes(46,15)));
        r.dias = 96;
        assertTrue(r.enHorario(lunes(6,0)));
        r.desde = 6*60;
        assertFalse(r.enHorario(lunes(6,0)));
        r.dias = 31;
        assertTrue(r.enHorario(lunes(6,0)));
        assertFalse(r.enHorario(lunes(7,0)));
        assertEquals("12:00 AM", Bloqueos.hora(0));
        assertEquals("12:30 PM", Bloqueos.hora(750));
        r.hasta = r.desde;
        assertThrows(IllegalArgumentException.class, () -> r.guardar(c));
    }

    @Test public void prioridadYLimites() {
        r.minutos = 1;
        r.aperturas = 2;
        r.guardar(c);
        assertNull(r.motivoUso(59999,2,true));
        assertNotNull(r.motivoUso(60000,1,true));
        assertNotNull(r.motivoUso(0,2,false));
        assertNotNull(r.motivoUso(0,3,true));
        assertNotNull(r.motivoUso(-1,-1,true));
        Bloqueos actual = new Bloqueos(c, APP);
        assertFalse(actual.reduce(r));
        actual.minutos = 10;
        assertTrue(actual.reduce(r));
        actual.siempre = true;
        actual.finPausa = System.currentTimeMillis() + 60000;
        assertEquals("Bloqueo total activo",actual.motivo(c,true));
        actual.siempre = false;
        assertTrue(actual.motivo(c,true).contains("Pausa temporal"));
        actual.minutos = actual.aperturas = 0;
        actual.guardar(c);
        assertTrue(Bloqueos.bloqueada(c,APP,false));
        // El reloj de Agenda usa la fecha civil. Avanzar el Looper solo altera elapsedRealtime.
        Calendar vencimiento = Calendar.getInstance();
        vencimiento.setTimeInMillis(actual.finPausa);
        assertNull(new Bloqueos(c,APP).motivoHorario(vencimiento));
        WhatsAppRegla.prefs(c,APP).edit().putLong("finPausa",System.currentTimeMillis() - 1).apply();
        assertFalse(Bloqueos.bloqueada(c,APP,false));
    }

    @Test public void cadaAplicacionConfirmaPorSeparadoYSalirRetiraTodo() throws Exception {
        WhatsAppRegla.activar(c,1);
        r.meta = 1;
        r.guardar(c);
        String hoy = WhatsAppRegla.estado(c).fecha;
        JSONObject fila = new JSONObject().put("titulo","Entrenar").put("tipo","Hábito")
                .put("hora","06:00").put("min",20).put("hecha",true);
        JSONObject dia = new JSONObject().put("fecha",hoy).put("filas",new JSONArray().put(fila));
        assertTrue(AgendaTelefono.guardar(c,new JSONObject().put("v",1).put("panel",false)
                .put("dias",new JSONArray().put(dia)).toString()));
        WhatsAppRegla.Estado segunda = WhatsAppRegla.estado(c, APP);
        long instante = SystemClock.elapsedRealtime();
        assertFalse(WhatsAppRegla.confirmar(c, segunda, instante));
        shadowOf(Looper.getMainLooper()).idleFor(30,TimeUnit.SECONDS);
        assertTrue(WhatsAppRegla.confirmar(c, segunda, instante));
        assertFalse(Bloqueos.bloqueada(c,APP,true));
        assertTrue(WhatsAppRegla.bloqueado(c));
        r.siempre = true;
        r.guardar(c);
        assertTrue(Bloqueos.bloqueada(c,APP,true));
        assertTrue(AgendaTelefono.guardar(c,""));
        assertTrue(Bloqueos.activas(c).isEmpty());
        assertFalse(WhatsAppRegla.confirmar(c,segunda,instante));
    }

    @Test public void soloInterrumpeLaElegidaYProtegeLosAjustes() {
        var control = Robolectric.buildService(WhatsAppServicio.class).create();
        try {
            WhatsAppServicio servicio = control.get();
            servicio.onServiceConnected();
            r.siempre = true;
            r.guardar(c);
            Bloqueos ajustes = new Bloqueos(c,"com.android.settings");
            ajustes.siempre = true;
            ajustes.guardar(c);
            AccessibilityEvent e = AccessibilityEvent.obtain(AccessibilityEvent.TYPE_WINDOW_STATE_CHANGED);
            for (String id : new String[]{WhatsAppRegla.PAQUETE,"com.android.settings",c.getPackageName()}) {
                e.setPackageName(id);
                servicio.onAccessibilityEvent(e);
            }
            assertNull(shadowOf(RuntimeEnvironment.getApplication()).getNextStartedActivity());
            e.setPackageName(APP);
            servicio.onAccessibilityEvent(e);
            Intent i = shadowOf(RuntimeEnvironment.getApplication()).getNextStartedActivity();
            assertEquals(APP,i.getStringExtra("paquete"));
            assertFalse(i.getBooleanExtra("configurar",false));
        } finally {
            control.destroy();
        }
    }
}
