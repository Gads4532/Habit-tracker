package io.github.gads4532.organizacion;

import android.app.KeyguardManager;
import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.os.Looper;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowManager;
import android.widget.LinearLayout;
import android.widget.TextView;

import org.junit.After;
import org.junit.Before;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.Robolectric;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.android.controller.ServiceController;
import org.robolectric.annotation.Config;
import org.robolectric.shadows.ShadowSettings;
import org.robolectric.util.ReflectionHelpers;

import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.Locale;
import java.util.concurrent.TimeUnit;

import static org.junit.Assert.*;
import static org.robolectric.Shadows.shadowOf;

@RunWith(RobolectricTestRunner.class)
@Config(sdk={26,35}, qualifiers="es-w360dp-h760dp-port-mdpi")
public class AgendaFlotanteTest {
    private ServiceController<AgendaFlotante> ctl;
    private AgendaFlotante servicio;
    private KeyguardManager bloqueo;

    @Before public void preparar() {
        ctl = Robolectric.buildService(AgendaFlotante.class).create();
        servicio = ctl.get();
        bloqueo = servicio.getSystemService(KeyguardManager.class);
        shadowOf(bloqueo).setKeyguardLocked(false);
        ShadowSettings.setCanDrawOverlays(true);
        String dia = new SimpleDateFormat("yyyy-MM-dd",Locale.US).format(new Date());
        String json = "{\"v\":1,\"panel\":false,\"dias\":[{\"fecha\":\"" + dia
                + "\",\"filas\":[{\"titulo\":\"Leer el capítulo\",\"tipo\":\"Hábito\",\"hora\":\"23:45\",\"min\":10,\"hecha\":false}]}]}";
        servicio.getSharedPreferences(AgendaTelefono.CANAL,Context.MODE_PRIVATE).edit().clear().apply();
        assertTrue(AgendaTelefono.guardar(servicio,""));
        assertTrue(AgendaTelefono.guardar(servicio,json));
    }

    private LinearLayout contenido() { return ReflectionHelpers.getField(servicio,"contenido"); }
    private void iniciar() {
        assertEquals(Service.START_STICKY, servicio.onStartCommand(new Intent(servicio,AgendaFlotante.class),0,1));
        shadowOf(Looper.getMainLooper()).idle();
    }

    @After public void terminar() {
        ctl.destroy();
        ShadowSettings.setCanDrawOverlays(false);
        assertFalse(AgendaFlotante.activo());
    }

    @Test public void cuentaParaAcostarseCruzaMedianoche() {
        var p = servicio.getSharedPreferences(AgendaTelefono.CANAL,Context.MODE_PRIVATE);
        var ahora = java.util.Calendar.getInstance();
        ahora.set(2026,11,30,23,39);
        p.edit().putString("acostarse","00:10").putInt("anticipo",30).apply();
        assertEquals("",AgendaFlotante.cuentaSueno(p,ahora));
        ahora.add(java.util.Calendar.MINUTE,1);
        assertEquals("Dormir en 30 min",AgendaFlotante.cuentaSueno(p,ahora));
        ahora.add(java.util.Calendar.MINUTE,30);
        assertEquals("Hora de acostarte",AgendaFlotante.cuentaSueno(p,ahora));
        ahora.add(java.util.Calendar.MINUTE,1);
        assertEquals("",AgendaFlotante.cuentaSueno(p,ahora));
    }

    @Test public void puedeOcultarLosTitulos() {
        iniciar();
        contenido().getChildAt(0).performClick();
        contenido().getChildAt(contenido().getChildCount()-1).performClick();
        assertFalse(((TextView)contenido().getChildAt(0)).getText().toString().contains("Leer el capítulo"));
        contenido().getChildAt(0).performClick();
        contenido().getChildAt(contenido().getChildCount()-1).performClick();
        assertTrue(((TextView)contenido().getChildAt(0)).getText().toString().contains("Leer el capítulo"));
    }

    @Test public void seMuestranLosApartadosElegidosYSePuedenPlegar() {
        var p = servicio.getSharedPreferences(AgendaTelefono.CANAL,Context.MODE_PRIVATE);
        p.edit().putString("widgets","[\"habitos\",\"meditacion\"]").apply();
        iniciar();
        assertTrue(AgendaFlotante.activo());
        assertTrue(contenido().getChildAt(1) instanceof TarjetasWidgets);
        TarjetasWidgets lista = (TarjetasWidgets) contenido().getChildAt(1);
        LinearLayout filas = (LinearLayout) lista.getChildAt(0);
        assertEquals(2,filas.getChildCount());
        LinearLayout habitos = (LinearLayout) filas.getChildAt(0);
        assertEquals("Hábitos",((TextView)habitos.getChildAt(0)).getText());
        assertTrue(((TextView)habitos.getChildAt(1)).getText().toString().contains("Leer el capítulo"));
        habitos.performClick();
        assertEquals("habitos", shadowOf(servicio).getNextStartedActivity().getStringExtra("grupoWidget"));
        ((LinearLayout)contenido().getChildAt(0)).getChildAt(1).performClick();
        assertEquals(1,contenido().getChildCount());
        ((LinearLayout)contenido().getChildAt(0)).getChildAt(1).performClick();
        assertTrue(contenido().getChildAt(1) instanceof TarjetasWidgets);
        p.edit().putString("widgets","[\"meditacion\"]").apply();
        shadowOf(Looper.getMainLooper()).idle();
        lista = (TarjetasWidgets) contenido().getChildAt(1);
        assertEquals(1,((LinearLayout)lista.getChildAt(0)).getChildCount());
        var ctlPanel = Robolectric.buildActivity(PanelWidgetsActivity.class).setup();
        assertNull(contenido());
        ctlPanel.pause().stop().destroy();
        assertNotNull(contenido());
        servicio.sendBroadcast(new Intent(Intent.ACTION_SCREEN_OFF));
        shadowOf(Looper.getMainLooper()).idle();
        assertNull(contenido());
    }

    @Test public void sinPermisoNoHayVentana() {
        ShadowSettings.setCanDrawOverlays(false);
        assertEquals(Service.START_NOT_STICKY, servicio.onStartCommand(new Intent(servicio,AgendaFlotante.class),0,1));
        assertFalse(AgendaFlotante.activo());
        assertNull(contenido());
        assertTrue(shadowOf(servicio).isStoppedBySelf());
    }

    @Test public void reinicioSoloConActivacionPreviaYHastaQuitar() {
        AgendaFlotante.restaurar(servicio);
        assertNull(shadowOf(servicio).getNextStartedService());
        iniciar();
        ctl.destroy();
        ctl = Robolectric.buildService(AgendaFlotante.class).create();
        servicio = ctl.get();
        AgendaFlotante.restaurar(servicio);
        Intent restaurar = shadowOf(servicio).getNextStartedService();
        assertNotNull(restaurar);
        assertEquals(AgendaFlotante.class.getName(),restaurar.getComponent().getClassName());
        assertEquals(Service.START_STICKY,servicio.onStartCommand(restaurar,0,2));
        assertTrue(AgendaFlotante.activo());
        assertEquals(Service.START_STICKY,servicio.onStartCommand(null,0,3));
        AgendaFlotante.apagar(servicio);
        assertEquals(Service.START_NOT_STICKY,servicio.onStartCommand(restaurar,0,4));
        assertFalse(AgendaFlotante.activo());
        assertNull(contenido());
        AgendaFlotante.restaurar(servicio);
        assertNull(shadowOf(servicio).getNextStartedService());
    }

    @Test public void laDesconexionSeVeAntesQueElAvisoDeDormir() {
        var proxima = java.util.Calendar.getInstance();
        proxima.add(java.util.Calendar.MINUTE,25);
        String hora = new SimpleDateFormat("HH:mm",Locale.US).format(proxima.getTime());
        servicio.getSharedPreferences(AgendaTelefono.CANAL,Context.MODE_PRIVATE).edit()
            .putString("acostarse",hora).putInt("anticipo",30)
            .putString("horaCama",hora).putBoolean("avisoDesconexion",true).apply();
        iniciar();
        String texto = ((TextView)contenido().getChildAt(0)).getText().toString();
        assertTrue(texto, texto.contains("Desconexión"));
        assertTrue(texto, texto.contains("Leer el capítulo"));
    }

    @Test public void panelConsultableSinAbrirLaWebYCierreManual() {
        iniciar();
        assertTrue(AgendaFlotante.activo());
        assertNotNull(shadowOf(servicio).getLastForegroundNotification());
        WindowManager.LayoutParams p = ReflectionHelpers.getField(servicio,"posicion");
        assertEquals(WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY,p.type);
        assertNotEquals(0,p.flags & WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE);
        assertNotEquals(0,p.flags & WindowManager.LayoutParams.FLAG_SECURE);
        assertEquals(1,contenido().getChildCount());
        assertTrue(p.y < 10);
        assertTrue(((TextView)contenido().getChildAt(0)).getText().toString().contains("Leer el capítulo"));
        contenido().getChildAt(0).performClick();
        assertEquals("Leer el capítulo",((TextView)contenido().getChildAt(1)).getText());
        assertNull(shadowOf(servicio).getNextStartedActivity());
        shadowOf(Looper.getMainLooper()).idleFor(21,TimeUnit.SECONDS);
        assertEquals(1,contenido().getChildCount());
        contenido().getChildAt(0).performClick();
        ViewGroup acciones = (ViewGroup) contenido().getChildAt(contenido().getChildCount()-2);
        acciones.getChildAt(0).performClick();
        assertEquals(AgendaRapidaActivity.class.getName(),shadowOf(servicio).getNextStartedActivity().getComponent().getClassName());
        var semana = Robolectric.buildActivity(AgendaRapidaActivity.class).setup();
        assertNull(contenido());
        semana.pause().stop().destroy();
        assertNotNull(contenido());
        contenido().getChildAt(0).performClick();
        acciones = (ViewGroup) contenido().getChildAt(contenido().getChildCount()-2);
        acciones.getChildAt(1).performClick();
        assertFalse(AgendaFlotante.activo());
        assertNull(contenido());
        assertEquals(Service.START_NOT_STICKY,servicio.onStartCommand(null,0,2));
    }

    @Test public void noMuestraDatosBloqueadoYSeQuitaAlSalir() {
        shadowOf(bloqueo).setKeyguardLocked(true);
        iniciar();
        assertNull(contenido());
        shadowOf(bloqueo).setKeyguardLocked(false);
        servicio.sendBroadcast(new Intent(Intent.ACTION_USER_PRESENT));
        shadowOf(Looper.getMainLooper()).idle();
        assertNotNull(contenido());
        servicio.sendBroadcast(new Intent(Intent.ACTION_SCREEN_OFF));
        shadowOf(Looper.getMainLooper()).idle();
        assertNull(contenido());
        assertTrue(AgendaTelefono.guardar(servicio,""));
        shadowOf(Looper.getMainLooper()).idle();
        assertFalse(AgendaFlotante.activo());
    }
}
