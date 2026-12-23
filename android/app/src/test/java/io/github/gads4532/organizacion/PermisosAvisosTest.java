package io.github.gads4532.organizacion;

import android.Manifest;
import android.app.Activity;
import android.app.Application;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.provider.Settings;
import android.webkit.WebView;

import org.junit.After;
import org.junit.Before;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.Robolectric;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.android.controller.ActivityController;
import org.robolectric.annotation.Config;
import org.robolectric.util.ReflectionHelpers;

import static org.junit.Assert.*;
import static org.robolectric.Shadows.shadowOf;
import static org.robolectric.util.ReflectionHelpers.ClassParameter.from;

@RunWith(RobolectricTestRunner.class)
@Config(sdk = {33, 34, 35})
public class PermisosAvisosTest {
    private static final String POST = Manifest.permission.POST_NOTIFICATIONS;
    private Application app;
    private ActivityController<MainActivity> ctl;
    private MainActivity pantalla;
    private NotificationManager nm;
    private WebView web;
    private Object puente;

    @Before public void abrir() {
        app = RuntimeEnvironment.getApplication();
        nm = app.getSystemService(NotificationManager.class);
        shadowOf(app).grantPermissions(POST);
        ctl = Robolectric.buildActivity(MainActivity.class).setup();
        pantalla = ctl.get();
        web = ReflectionHelpers.getField(pantalla, "web");
        shadowOf(web).getWebViewClient().onPageFinished(web, MainActivity.HOME);
        puente = shadowOf(web).getJavascriptInterface("OrgAndroid");
    }

    @After public void cerrar() {
        ctl.pause().stop().destroy();
        AvisoReceptor.cancelar(app, "");
    }

    private void activar() {
        ReflectionHelpers.callInstanceMethod(puente, "activarAgenda", from(boolean.class, false));
    }

    private boolean consultar(String metodo) {
        return ReflectionHelpers.callInstanceMethod(puente, metodo);
    }

    private Intent comprobarDialogoUnico() {
        Intent peticion = shadowOf(pantalla).getNextStartedActivity();
        assertNotNull(peticion);
        assertEquals("android.content.pm.action.REQUEST_PERMISSIONS", peticion.getAction());
        assertNull(shadowOf(pantalla).getNextStartedActivity());
        return peticion;
    }

    @Test public void permisoEnElBotonSinDialogosAlSincronizarNiSolicitudesDobles() {
        shadowOf(app).denyPermissions(POST);
        ReflectionHelpers.callInstanceMethod(puente, "programarAviso",
                from(String.class, "agenda|personal-1"), from(double.class, System.currentTimeMillis() + 60_000d),
                from(String.class, "Aviso"), from(String.class, ""), from(boolean.class, true));
        assertNull(shadowOf(pantalla).getLastRequestedPermission());
        assertFalse(consultar("avisosPermitidos"));
        assertFalse(consultar("probarNotificacion"));
        activar();
        var peticion = shadowOf(pantalla).getLastRequestedPermission();
        assertArrayEquals(new String[]{POST}, peticion.requestedPermissions);
        assertEquals(MainActivity.REQ_AVISOS, peticion.requestCode);
        activar();
        assertSame(peticion, shadowOf(pantalla).getLastRequestedPermission());
        comprobarDialogoUnico();
        shadowOf(app).grantPermissions(POST);
        pantalla.onRequestPermissionsResult(peticion.requestCode, peticion.requestedPermissions,
                new int[]{PackageManager.PERMISSION_GRANTED});
        assertEquals("window.opActualizarAvisos?.()", shadowOf(web).getLastEvaluatedJavascript());
        assertTrue(consultar("avisosPermitidos"));
        activar();
        assertNull(shadowOf(pantalla).getNextStartedActivity());
        assertTrue(consultar("probarNotificacion"));
        assertEquals(AvisoReceptor.CANAL_AGENDA,
                shadowOf(nm).getNotification("agenda|prueba", AvisoReceptor.ID_AVISO).getChannelId());
    }

    @Test public void cancelarSePuedeReintentarYDenegarDefinitivamenteAbreAjustesUnaVez() {
        shadowOf(app).denyPermissions(POST);
        activar();
        var inicial = shadowOf(pantalla).getLastRequestedPermission();
        Intent dialogo = comprobarDialogoUnico();
        shadowOf(pantalla).receiveResult(dialogo, Activity.RESULT_CANCELED, null);
        activar();
        assertNotSame(inicial, shadowOf(pantalla).getLastRequestedPermission());
        comprobarDialogoUnico();
        pantalla.onRequestPermissionsResult(MainActivity.REQ_AVISOS, new String[]{POST},
                new int[]{PackageManager.PERMISSION_DENIED});
        assertNull(shadowOf(pantalla).getNextStartedActivity());
        activar();
        Intent ajustes = shadowOf(pantalla).getNextStartedActivity();
        assertEquals(Settings.ACTION_APP_NOTIFICATION_SETTINGS, ajustes.getAction());
        assertEquals(app.getPackageName(), ajustes.getStringExtra(Settings.EXTRA_APP_PACKAGE));
        ctl.pause().resume();
        assertFalse(consultar("avisosPermitidos"));
        assertNull(shadowOf(pantalla).getNextStartedActivity());
        assertEquals("window.opActualizarAvisos?.()", shadowOf(web).getLastEvaluatedJavascript());
    }

    @Test public void soloElBotonVuelveAPedirPermisoSiAndroidLoAdmite() {
        shadowOf(app).denyPermissions(POST);
        AvisoReceptor.prefs(app).edit().putBoolean("pidio_avisos", true).apply();
        shadowOf(app.getPackageManager()).setShouldShowRequestPermissionRationale(POST, true);
        ReflectionHelpers.callInstanceMethod(puente, "programarAviso",
                from(String.class, "temporizador"), from(double.class, System.currentTimeMillis() + 60_000d),
                from(String.class, "Fin"), from(String.class, ""), from(boolean.class, true));
        assertNull(shadowOf(pantalla).getLastRequestedPermission());
        activar();
        comprobarDialogoUnico();
    }

    @Test @Config(sdk = {26,35}) public void bloqueoGlobalYRegresoDesdeAjustes() {
        shadowOf(nm).setNotificationsEnabled(false);
        assertFalse(consultar("avisosPermitidos"));
        activar();
        assertEquals(Settings.ACTION_APP_NOTIFICATION_SETTINGS, shadowOf(pantalla).getNextStartedActivity().getAction());
        ctl.pause();
        shadowOf(nm).setNotificationsEnabled(true);
        ctl.resume();
        assertTrue(consultar("avisosPermitidos"));
        assertTrue(consultar("probarNotificacion"));
        assertNull(shadowOf(pantalla).getNextStartedActivity());
    }

    @Test @Config(sdk = {26,35}) public void unCanalBloqueadoConservaElBloqueoYAbreSuPropioAjuste() {
        nm.createNotificationChannel(new NotificationChannel(AvisoReceptor.CANAL_AGENDA, "Agenda",
                NotificationManager.IMPORTANCE_NONE));
        assertTrue(consultar("avisosPermitidos"));
        assertFalse(consultar("canalActividadPermitido"));
        activar();
        Intent ajuste = shadowOf(pantalla).getNextStartedActivity();
        assertEquals(Settings.ACTION_CHANNEL_NOTIFICATION_SETTINGS, ajuste.getAction());
        assertEquals(AvisoReceptor.CANAL_AGENDA, ajuste.getStringExtra(Settings.EXTRA_CHANNEL_ID));
        assertFalse(consultar("probarNotificacion"));
        assertEquals(0, shadowOf(nm).size());
    }

    @Test @Config(sdk = 35) public void ajustesPorCanalAntesDelPrimerAvisoYVersionDeLaAplicacion() throws Exception {
        assertEquals(app.getPackageManager().getPackageInfo(app.getPackageName(), 0).versionName,
                ReflectionHelpers.callInstanceMethod(puente, "versionInstalada"));
        String[] opciones = {"agenda", "resumen", "desconexion", "temporizador", "sueno"};
        String[] canales = {AvisoReceptor.CANAL_AGENDA, AgendaTelefono.CANAL,
                DesconexionReceptor.CANAL, AvisoReceptor.CANAL, AvisoReceptor.CANAL_SILENCIO};
        for (int i = 0; i < opciones.length; i++) {
            ReflectionHelpers.callInstanceMethod(puente, "ajustesNotificaciones", from(String.class, opciones[i]));
            Intent ajuste = shadowOf(pantalla).getNextStartedActivity();
            assertEquals(Settings.ACTION_CHANNEL_NOTIFICATION_SETTINGS, ajuste.getAction());
            assertEquals(canales[i], ajuste.getStringExtra(Settings.EXTRA_CHANNEL_ID));
            assertNotNull(nm.getNotificationChannel(canales[i]));
        }
        assertEquals(0, shadowOf(nm).size());
    }

    @Test @Config(sdk = 35) public void temporizadorBloqueadoNoSeDaPorEntregadoNiImpideElAvisoDeAgenda() {
        nm.createNotificationChannel(new NotificationChannel(AvisoReceptor.CANAL, "Temporizador",
                NotificationManager.IMPORTANCE_NONE));
        ctl.pause();
        long ahora = System.currentTimeMillis();
        assertFalse(AvisoReceptor.entregar(app, "temporizador", ahora, "Fin", "", true));
        assertFalse(AvisoReceptor.dado(app, "temporizador", ahora));
        ctl.resume();
        assertTrue(consultar("probarNotificacion"));
        assertEquals(1, shadowOf(nm).size());
    }
}
