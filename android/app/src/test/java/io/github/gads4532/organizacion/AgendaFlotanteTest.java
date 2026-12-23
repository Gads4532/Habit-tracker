package io.github.gads4532.organizacion;

import android.app.KeyguardManager;
import android.app.Service;
import android.app.Notification;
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
        assertEquals(Service.START_NOT_STICKY, servicio.onStartCommand(new Intent(servicio,AgendaFlotante.class),0,1));
        shadowOf(Looper.getMainLooper()).idle();
    }

    @After public void terminar() {
        ctl.destroy();
        AvisoReceptor.appVisible = false;
        ShadowSettings.setCanDrawOverlays(false);
        assertFalse(AgendaFlotante.activo());
    }

    private void continua() {
        AgendaFlotante.iniciar(servicio,true);
        Intent inicio = shadowOf(servicio).getNextStartedService();
        assertNotNull(inicio);
        assertEquals(Service.START_STICKY,servicio.onStartCommand(inicio,0,1));
        assertTrue(AgendaFlotante.continua(servicio));
    }

    @Test public void continuaDentroYFueraSinTaparPermisosYConApagadoDirecto() {
        AvisoReceptor.appVisible = true;
        continua();
        assertNotNull(contenido());
        AgendaFlotante.durantePermiso(true);
        assertNull(contenido());
        AgendaFlotante.durantePermiso(false);
        assertNotNull(contenido());
        AvisoReceptor.appVisible = false;
        AgendaFlotante.visibilidadApp();
        ViewGroup fila = (ViewGroup) contenido().getChildAt(0);
        assertTrue(((TextView)fila.getChildAt(0)).getText().toString().contains("Leer el capítulo"));
        assertEquals("Apagar barra flotante",fila.getChildAt(1).getContentDescription());
        fila.getChildAt(1).performClick();
        assertNull(contenido());
        assertFalse(AgendaFlotante.continua(servicio));
        assertTrue(WidgetsInicio.visibles(servicio));
        assertEquals(Service.START_NOT_STICKY,servicio.onStartCommand(null,0,2));
    }

    @Config(sdk=35)
    @Test public void elAvisoSePublicaAlConcederPermisoSinNecesitarCambiosEnLaAgenda() {
        var gestor = servicio.getSystemService(android.app.NotificationManager.class);
        shadowOf(servicio.getApplication()).denyPermissions(android.Manifest.permission.POST_NOTIFICATIONS);
        continua();
        gestor.cancelAll();
        assertNotNull(contenido());
        AgendaFlotante.visibilidadApp();
        assertEquals(0,shadowOf(gestor).size());
        shadowOf(servicio.getApplication()).grantPermissions(android.Manifest.permission.POST_NOTIFICATIONS);
        AgendaFlotante.visibilidadApp();
        assertEquals(1,shadowOf(gestor).size());
    }

    @Test public void notificacionContinuaConResumenPrivadoYAccionDeApagado() {
        continua();
        Notification n = shadowOf(servicio).getLastForegroundNotification();
        assertNotEquals(0,n.flags & Notification.FLAG_ONGOING_EVENT);
        assertEquals(Notification.VISIBILITY_PRIVATE,n.visibility);
        assertTrue(n.extras.getString(Notification.EXTRA_TEXT).contains("1 pendiente"));
        assertFalse(n.extras.getString(Notification.EXTRA_TEXT).contains("Leer el capítulo"));
        assertEquals("Apagar barra",n.actions[0].title);
        Intent apagar = shadowOf(n.actions[0].actionIntent).getSavedIntent();
        assertEquals(Service.START_NOT_STICKY,servicio.onStartCommand(apagar,0,2));
        assertFalse(AgendaFlotante.continua(servicio));
        assertFalse(AgendaFlotante.activo());
        assertNull(contenido());
    }

    @Test public void laRecuperacionEsExclusivaDelModoContinuoYNoSobreviveAlCierreDeSesion() {
        AgendaFlotante.restaurar(servicio);
        assertNull(shadowOf(servicio).getNextStartedService());
        continua();
        ctl.destroy();
        ctl = Robolectric.buildService(AgendaFlotante.class).create();
        servicio = ctl.get();
        assertEquals(Service.START_STICKY,servicio.onStartCommand(null,0,1));
        assertTrue(AgendaFlotante.activo());
        ctl.destroy();
        ctl = Robolectric.buildService(AgendaFlotante.class).create();
        servicio = ctl.get();
        new AgendaTelefono().onReceive(servicio,new Intent(Intent.ACTION_TIME_CHANGED));
        assertNull(shadowOf(servicio).getNextStartedService());
        new AgendaTelefono().onReceive(servicio,new Intent(Intent.ACTION_BOOT_COMPLETED));
        Intent arranque = shadowOf(servicio).getNextStartedService();
        assertNotNull(arranque);
        assertTrue(AgendaTelefono.guardar(servicio,""));
        assertFalse(AgendaFlotante.continua(servicio));
        assertEquals(Service.START_NOT_STICKY,servicio.onStartCommand(arranque,0,2));
        assertFalse(AgendaFlotante.activo());
    }

    @Test public void noReapareceAlRevocarPermisoNiAlVolverAConcederlo() {
        continua();
        ShadowSettings.setCanDrawOverlays(false);
        AgendaFlotante.visibilidadApp();
        assertFalse(AgendaFlotante.activo());
        assertFalse(AgendaFlotante.continua(servicio));
        assertNull(contenido());
        ShadowSettings.setCanDrawOverlays(true);
        AgendaFlotante.restaurar(servicio);
        assertNull(shadowOf(servicio).getNextStartedService());
    }

    @Test public void pausarConservaSeleccionYRecordarModoNoReiniciaLaBarraPorSiSolo() {
        servicio.getSharedPreferences(AgendaTelefono.CANAL,Context.MODE_PRIVATE)
                .edit().putString("widgets","[\"habitos\"]").apply();
        continua();
        ViewGroup fila = (ViewGroup) contenido().getChildAt(0);
        assertEquals("Apagar barra flotante",fila.getChildAt(2).getContentDescription());
        WidgetsInicio.desactivar(servicio);
        assertFalse(WidgetsInicio.visibles(servicio));
        assertFalse(AgendaFlotante.continua(servicio));
        assertTrue(WidgetsElegidos.leer(servicio).contains("habitos"));
        assertEquals(WidgetsInicio.CONTINUA,WidgetsInicio.reactivar(servicio));
        assertTrue(WidgetsInicio.visibles(servicio));
        assertFalse(AgendaFlotante.continua(servicio));
        assertNull(shadowOf(servicio).getNextStartedService());
    }

    @Config(sdk=24)
    @Test public void android7ConservaInicioSinIntentarCrearUnaBarraIncompatible() {
        assertFalse(AgendaFlotante.disponible());
        AgendaFlotante.iniciar(servicio,true);
        assertFalse(AgendaFlotante.continua(servicio));
        assertNull(shadowOf(servicio).getNextStartedService());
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
        iniciar();
        assertFalse(AgendaFlotante.activo());
        assertNull(contenido());
        assertTrue(shadowOf(servicio).isStoppedBySelf());
    }

    @Test public void laDesconexionSeVeAntesQueElAvisoDeDormir() {
        var proxima = java.util.Calendar.getInstance();
        proxima.add(java.util.Calendar.MINUTE,25);
        String hora = new SimpleDateFormat("HH:mm",Locale.US).format(proxima.getTime());
        servicio.getSharedPreferences(AgendaTelefono.CANAL,Context.MODE_PRIVATE).edit()
            .putString("acostarse",hora).putInt("anticipo",30)
            .putString("horaCama",hora).putBoolean("avisoDesconexion",true).apply();
        continua();
        ViewGroup fila = (ViewGroup) contenido().getChildAt(0);
        String texto = ((TextView)fila.getChildAt(0)).getText().toString();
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
