package io.github.gads4532.organizacion;

import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.content.pm.ActivityInfo;
import android.os.Looper;
import android.provider.Settings;
import android.view.View;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.EditText;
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
import org.robolectric.android.controller.ActivityController;
import org.robolectric.annotation.Config;
import org.robolectric.shadows.ShadowPackageManager;

import java.util.concurrent.TimeUnit;

import static org.junit.Assert.*;
import static org.robolectric.Shadows.shadowOf;

@RunWith(RobolectricTestRunner.class)
@Config(sdk = 35, qualifiers = "w360dp-h760dp-port-mdpi")
public class WhatsAppPausaActivityTest {
    private Context app;
    private ActivityController<WhatsAppPausaActivity> control;
    private WhatsAppPausaActivity pantalla;

    @Before public void preparar() {
        app = RuntimeEnvironment.getApplication();
        ShadowPackageManager pm = shadowOf(app.getPackageManager());
        ComponentName nombre = new ComponentName("com.whatsapp","com.whatsapp.Inicio");
        ActivityInfo info = pm.addActivityIfNotPresent(nombre);
        info.enabled = info.exported = info.applicationInfo.enabled = true;
        pm.addOrUpdateActivity(info);
        IntentFilter filtro = new IntentFilter(Intent.ACTION_MAIN);
        filtro.addCategory(Intent.CATEGORY_LAUNCHER);
        pm.addIntentFilterForActivity(nombre,filtro);
        assertTrue(WhatsAppRegla.estado(app).instalada);
    }

    @After public void cerrar() {
        if (control != null) control.pause().stop().destroy();
        AgendaTelefono.guardar(app,"");
    }

    private void mostrar(boolean ajustes) {
        control = Robolectric.buildActivity(WhatsAppPausaActivity.class,
                new Intent(app,WhatsAppPausaActivity.class).putExtra("configurar",ajustes)).setup();
        pantalla = control.get();
        pantalla.onWindowFocusChanged(true);
    }

    private void agenda(boolean hecha) throws Exception {
        String fecha = WhatsAppRegla.estado(app).fecha;
        JSONObject fila = new JSONObject().put("titulo","Preparar informe").put("tipo","Tarea")
                .put("hora","09:00").put("min",20).put("hecha",hecha);
        JSONObject hoy = new JSONObject().put("fecha",fecha).put("filas",new JSONArray().put(fila));
        assertTrue(AgendaTelefono.guardar(app,new JSONObject().put("v",1).put("panel",false)
                .put("dias",new JSONArray().put(hoy)).toString()));
    }

    private void pasar(int segundos) {
        shadowOf(Looper.getMainLooper()).idleFor(segundos,TimeUnit.SECONDS);
    }

    private TextView buscar(View v, String valor) {
        if (v instanceof TextView && ((TextView)v).getText().toString().startsWith(valor)) return (TextView)v;
        if (v instanceof ViewGroup) {
            ViewGroup g = (ViewGroup)v;
            for (int i = 0; i < g.getChildCount(); i++) {
                TextView t = buscar(g.getChildAt(i),valor);
                if (t != null) return t;
            }
        }
        return null;
    }

    private TextView ver(String texto) { return buscar(pantalla.getWindow().getDecorView(),texto); }

    private Button boton(String texto) {
        Button b = (Button)ver(texto);
        assertNotNull(texto,b);
        return b;
    }

    @Test public void pendienteNoTieneAtajosNiAccesoAAjustes() throws Exception {
        agenda(false);
        WhatsAppRegla.activar(app,1);
        mostrar(false);
        pasar(31);
        assertNotNull(ver("·  Preparar informe"));
        assertNull(ver("Confirmar"));
        assertNull(ver("Desactivar"));
        assertNull(ver("Abrir WhatsApp"));
        assertNull(shadowOf(pantalla).getNextStartedActivity());
        boton("Ir a la agenda de hoy").performClick();
        Intent abrir = shadowOf(pantalla).getNextStartedActivity();
        assertEquals(MainActivity.class.getName(), abrir.getComponent().getClassName());
        assertEquals(AgendaTelefono.ABRIR, abrir.getAction());
    }

    @Test @Config(sdk = {24,35})
    public void soloConfirmaTrasTreintaSegundosSeguidosAlFrente() throws Exception {
        agenda(true);
        WhatsAppRegla.activar(app,1);
        mostrar(false);
        pasar(29);
        Button confirmar = boton("Espera");
        assertFalse(confirmar.isEnabled());
        pantalla.onWindowFocusChanged(false);
        pasar(15);
        pantalla.onWindowFocusChanged(true);
        pasar(29);
        confirmar.performClick();
        assertNull(shadowOf(pantalla).getNextStartedActivity());
        assertFalse(WhatsAppRegla.estado(app).confirmada);
        pasar(1);
        assertTrue(confirmar.isEnabled());
        assertNull(shadowOf(pantalla).getNextStartedActivity());
        boton("Confirmar y abrir").performClick();
        assertTrue(WhatsAppRegla.estado(app).confirmada);
        Intent destino = shadowOf(pantalla).getNextStartedActivity();
        assertEquals("com.whatsapp",destino.getComponent().getPackageName());
        assertTrue(pantalla.isFinishing());
    }

    @Test public void deshacerAntesDeConfirmarVuelveABloquear() throws Exception {
        agenda(true);
        WhatsAppRegla.activar(app,1);
        mostrar(false);
        pasar(30);
        Button anterior = boton("Confirmar y abrir");
        agenda(false);
        anterior.performClick();
        assertNull(shadowOf(pantalla).getNextStartedActivity());
        assertFalse(WhatsAppRegla.estado(app).confirmada);
        assertNull(ver("Confirmar"));
        pantalla.onBackPressed();
        assertTrue(shadowOf(pantalla).getNextStartedActivity().hasCategory(Intent.CATEGORY_HOME));
    }

    @Test public void soloAbreAccesibilidadPorAccionExplicitaYCantidadValida() {
        mostrar(true);
        assertNull(shadowOf(pantalla).getNextStartedActivity());
        assertFalse(WhatsAppRegla.estado(app).activa);
        EditText n = (EditText)ver("3");
        n.setText("0");
        boton("Guardar").performClick();
        assertFalse(WhatsAppRegla.estado(app).activa);
        assertNull(shadowOf(pantalla).getNextStartedActivity());
        n.setText("5");
        boton("Guardar").performClick();
        assertEquals(5,WhatsAppRegla.estado(app).cantidad);
        assertEquals(Settings.ACTION_ACCESSIBILITY_SETTINGS,shadowOf(pantalla).getNextStartedActivity().getAction());
    }

    @Test public void puedeElegirUnAccesoProtegidoSinPermisoDeAccesibilidad() {
        WhatsAppRegla.activar(app, 3);
        mostrar(true);
        assertFalse(PausaConfig.elegida(app,"com.whatsapp"));
        boton("Añadir WhatsApp").performClick();
        assertTrue(PausaConfig.elegida(app,"com.whatsapp"));
        assertNull(shadowOf(pantalla).getNextStartedActivity());
        assertTrue(WhatsAppRegla.bloqueado(app));
    }

    @Test public void desdeElSelectorSeCombinanLasReglasSoloParaLaAppElegida() {
        String paquete = "test.musica";
        ShadowPackageManager pm = shadowOf(app.getPackageManager());
        ComponentName componente = new ComponentName(paquete,paquete + ".Inicio");
        ActivityInfo info = pm.addActivityIfNotPresent(componente);
        info.enabled = info.exported = info.applicationInfo.enabled = true;
        pm.addOrUpdateActivity(info);
        IntentFilter filtro = new IntentFilter(Intent.ACTION_MAIN);
        filtro.addCategory(Intent.CATEGORY_LAUNCHER);
        pm.addIntentFilterForActivity(componente,filtro);
        control = Robolectric.buildActivity(WhatsAppPausaActivity.class,
                new Intent(app,WhatsAppPausaActivity.class).putExtra("configurar",true)
                        .putExtra("paquete",paquete)).setup();
        pantalla = control.get();
        pantalla.onWindowFocusChanged(true);
        ver("Completar actividades").performClick();
        ver("Horario semanal").performClick();
        ver("Bloquear durante").performClick();
        ver("Bloqueo total").performClick();
        boton("Guardar").performClick();
        Bloqueos regla = new Bloqueos(app, paquete);
        assertEquals(3,regla.meta);
        assertEquals(127,regla.dias);
        assertTrue(regla.finPausa > System.currentTimeMillis());
        assertTrue(regla.siempre);
        assertFalse(WhatsAppRegla.estado(app).activa);
        assertEquals(Settings.ACTION_ACCESSIBILITY_SETTINGS,shadowOf(pantalla).getNextStartedActivity().getAction());
        ver("Bloqueo total").performClick();
        boton("Guardar").performClick();
        pasar(29);
        boton("Espera").performClick();
        assertTrue(new Bloqueos(app, paquete).siempre);
        pasar(1);
        boton("Sí, cambiar").performClick();
        assertFalse(new Bloqueos(app, paquete).siempre);
        assertTrue(Bloqueos.bloqueada(app, paquete, false));
    }

    @Test public void bajarLaMetaYDesactivarExigenEsperaYConfirmacionPropias() {
        WhatsAppRegla.activar(app,3);
        mostrar(true);
        boton("−").performClick();
        boton("Guardar").performClick();
        pasar(29);
        boton("Espera").performClick();
        assertEquals(3,WhatsAppRegla.estado(app).cantidad);
        pasar(1);
        boton("Sí, bajar").performClick();
        assertEquals(2,WhatsAppRegla.estado(app).cantidad);
        boton("Desactivar bloqueo").performClick();
        pasar(3);
        boton("Espera").performClick();
        assertTrue(WhatsAppRegla.estado(app).activa);
        pasar(27);
        boton("Sí, desactivar").performClick();
        assertFalse(WhatsAppRegla.estado(app).activa);
    }
}
