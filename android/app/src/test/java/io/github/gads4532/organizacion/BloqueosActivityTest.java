package io.github.gads4532.organizacion;

import android.app.AppOpsManager;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.content.pm.ActivityInfo;
import android.os.Looper;
import android.os.Process;
import android.provider.Settings;
import android.view.View;
import android.widget.Button;
import android.widget.EditText;
import android.widget.ListView;
import android.widget.TextView;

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
import org.robolectric.util.ReflectionHelpers;

import java.util.concurrent.ExecutorService;
import java.util.concurrent.TimeUnit;

import static org.junit.Assert.*;
import static org.robolectric.Shadows.shadowOf;

@RunWith(RobolectricTestRunner.class)
@Config(sdk = 35, qualifiers = "w360dp-h760dp-port-mdpi")
public class BloqueosActivityTest {
    private Context app;
    private ShadowPackageManager gestor;
    private ActivityController<BloqueosActivity> control;
    private BloqueosActivity pantalla;
    private ListView lista;
    private EditText buscar;

    private void instalar(String paquete, String nombre, String clase, boolean publica) {
        ComponentName componente = new ComponentName(paquete, paquete + "." + clase);
        ActivityInfo info = gestor.addActivityIfNotPresent(componente);
        info.enabled = info.applicationInfo.enabled = true;
        info.exported = publica;
        info.nonLocalizedLabel = nombre;
        gestor.addOrUpdateActivity(info);
        IntentFilter filtro = new IntentFilter(Intent.ACTION_MAIN);
        filtro.addCategory(Intent.CATEGORY_LAUNCHER);
        gestor.addIntentFilterForActivity(componente, filtro);
    }

    @Before public void preparar() {
        app = RuntimeEnvironment.getApplication();
        gestor = shadowOf(app.getPackageManager());
        instalar("test.musica", "Música", "Inicio", true);
        instalar("test.musica", "Música", "Inicio2", true);
        instalar("com.whatsapp", "WhatsApp", "Inicio", true);
        instalar("com.android.settings", "Ajustes", "Inicio", true);
        instalar("test.interna", "Privada", "Inicio", false);
    }

    private void mostrar() throws Exception {
        control = Robolectric.buildActivity(BloqueosActivity.class).setup();
        pantalla = control.get();
        lista = pantalla.findViewById(android.R.id.list);
        buscar = pantalla.findViewById(android.R.id.input);
        esperarCatalogo();
    }

    private void esperarCatalogo() throws Exception {
        ExecutorService lector = ReflectionHelpers.getField(pantalla, "lector");
        lector.submit(() -> {}).get(5, TimeUnit.SECONDS);
        shadowOf(Looper.getMainLooper()).idle();
    }

    @After public void cerrar() {
        if (control != null) control.pause().stop().destroy();
    }

    private View fila(int i) {
        return lista.getAdapter().getView(i, null, lista);
    }

    private String nombre(int i) {
        return ((TextView)fila(i).findViewById(android.R.id.text1)).getText().toString();
    }

    @Test @Config(sdk = {24,35})
    public void soloLanzablesSinDuplicarYBuscaSinAcentos() throws Exception {
        mostrar();
        assertEquals(2, lista.getCount());
        assertEquals("Música", nombre(0));
        assertEquals("WhatsApp", nombre(1));
        buscar.setText(" MUSICA ");
        assertEquals(1, lista.getCount());
        lista.performItemClick(fila(0), 0, 0);
        Intent intent = shadowOf(pantalla).getNextStartedActivity();
        assertEquals(new ComponentName(app, WhatsAppPausaActivity.class), intent.getComponent());
        assertEquals("test.musica", intent.getStringExtra("paquete"));
        assertTrue(intent.getBooleanExtra("configurar", false));
        assertNull(shadowOf(pantalla).getNextStartedActivity());
        assertTrue(PausaConfig.seleccion(app).isEmpty());
        buscar.setText("Privada");
        assertEquals(0, lista.getCount());
        assertTrue(pantalla.findViewById(android.R.id.empty).isShown());
        buscar.setText("Ajustes");
        assertEquals(0, lista.getCount());
    }

    @Test public void conServicioActivoPideAccesoDeUsoSoloParaLimitesQueLoNecesitan() throws Exception {
        shadowOf(app.getSystemService(AppOpsManager.class)).setMode(AppOpsManager.OPSTR_GET_USAGE_STATS,
                Process.myUid(), app.getPackageName(), AppOpsManager.MODE_IGNORED);
        Bloqueos limites = new Bloqueos(app, "test.musica");
        limites.minutos = 20;
        limites.guardar(app);
        var servicio = Robolectric.buildService(WhatsAppServicio.class).create();
        try {
            servicio.get().onServiceConnected();
            mostrar();
            Button aviso = ReflectionHelpers.getField(pantalla, "permiso");
            assertTrue(aviso.isShown());
            aviso.performClick();
            assertEquals(Settings.ACTION_USAGE_ACCESS_SETTINGS, shadowOf(pantalla).getNextStartedActivity().getAction());
            control.pause();
            limites.minutos = 0;
            limites.siempre = true;
            limites.guardar(app);
            control.resume();
            esperarCatalogo();
            assertFalse(aviso.isShown());
        } finally {
            servicio.destroy();
        }
    }

    @Test public void actualizaAlVolverYOfreceAccesibilidadCuandoHayReglas() throws Exception {
        mostrar();
        Button aviso = ReflectionHelpers.getField(pantalla, "permiso");
        assertFalse(aviso.isShown());
        control.pause();
        WhatsAppRegla.activar(app, 2);
        control.resume();
        esperarCatalogo();
        assertEquals("WhatsApp", nombre(0));
        View activa = fila(0);
        TextView resumen = activa.findViewById(android.R.id.text2);
        assertEquals("Agenda · 2 actividades", resumen.getText().toString());
        assertEquals(View.VISIBLE, resumen.getVisibility());
        View reutilizada = lista.getAdapter().getView(1, activa, lista);
        assertEquals(View.GONE, reutilizada.findViewById(android.R.id.text2).getVisibility());
        assertTrue(aviso.isShown());
        aviso.performClick();
        assertEquals(Settings.ACTION_ACCESSIBILITY_SETTINGS, shadowOf(pantalla).getNextStartedActivity().getAction());
        buscar.setText("what");
        control.pause();
        WhatsAppRegla.desactivar(app);
        control.resume();
        esperarCatalogo();
        assertFalse(aviso.isShown());
        assertEquals("what", buscar.getText().toString());
        assertEquals(1, lista.getCount());
        assertEquals(View.GONE, fila(0).findViewById(android.R.id.text2).getVisibility());
    }
}
