package io.github.gads4532.organizacion;

import android.app.Activity;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.content.pm.ActivityInfo;
import android.content.pm.ShortcutInfo;
import android.content.pm.ShortcutManager;
import android.net.Uri;
import android.os.Build;
import android.os.Looper;
import android.view.View;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ListView;
import android.widget.TextView;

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
@Config(sdk = {24, 35})
public class PausaAccesosTest {
    private static final String PAQUETE = "test.pausa.lectura";
    private static final ComponentName APP = new ComponentName(PAQUETE, PAQUETE + ".Inicio");
    private Context contexto;

    @Before public void instalar() {
        contexto = RuntimeEnvironment.getApplication();
        ShadowPackageManager pm = shadowOf(contexto.getPackageManager());
        ActivityInfo app = pm.addActivityIfNotPresent(APP);
        app.enabled = true;
        app.exported = true;
        app.applicationInfo.enabled = true;
        app.nonLocalizedLabel = "Lectura privada";
        pm.addOrUpdateActivity(app);
        IntentFilter filtro = new IntentFilter(Intent.ACTION_MAIN);
        filtro.addCategory(Intent.CATEGORY_LAUNCHER);
        pm.addIntentFilterForActivity(APP, filtro);
        PausaConfig.elegir(contexto, PAQUETE, true);
        PausaConfig.segundos(contexto, 3);
        assertNotNull(PausaAccesos.destino(contexto, PAQUETE));
    }

    @Test public void elegirGuardarYEntrarPasaPrimeroPorLaPausa() throws Exception {
        PausaConfig.elegir(contexto, PAQUETE, false);
        ActivityController<PausaActivity> controlador = Robolectric.buildActivity(PausaActivity.class).setup();
        PausaActivity selector = controlador.get();
        try {
            ExecutorService lector = ReflectionHelpers.getField(selector, "lector");
            lector.submit(() -> {}).get(5, TimeUnit.SECONDS);
            shadowOf(Looper.getMainLooper()).idle();
            TextView accion = ReflectionHelpers.getField(selector, "accion");
            EditText buscar = ReflectionHelpers.getField(selector, "buscar");
            ListView lista = ReflectionHelpers.getField(selector, "lista");
            assertEquals("Elegir aplicaciones", accion.getText().toString());
            assertTrue(accion.performClick());
            buscar.setText("lectura");
            assertEquals(1, lista.getAdapter().getCount());
            assertTrue(lista.getAdapter().getView(0, null, lista).performClick());
            assertFalse(PausaConfig.elegida(selector, PAQUETE));
            assertTrue(accion.performClick());
            assertTrue(PausaConfig.elegida(selector, PAQUETE));
            assertNull(shadowOf(selector).getNextStartedActivity());
            LinearLayout fila = (LinearLayout) lista.getAdapter().getView(0, null, lista);
            assertTrue(fila.getChildAt(0).performClick());
            Intent siguiente = shadowOf(selector).getNextStartedActivity();
            assertNotNull(siguiente);
            assertEquals(new ComponentName(selector, PausaPreviaActivity.class), siguiente.getComponent());
            assertEquals(PAQUETE, PausaAccesos.paquete(siguiente));
            assertNull(shadowOf(selector).getNextStartedActivity());
        } finally {
            controlador.pause().stop().destroy();
        }
    }

    private ActivityController<PausaPreviaActivity> pausa() {
        return Robolectric.buildActivity(PausaPreviaActivity.class,
                PausaAccesos.pausa(contexto, PAQUETE)).setup();
    }

    private Button buscar(View vista, String rotulo) {
        if (vista instanceof TextView) {
            String texto = ((TextView) vista).getText().toString();
            assertFalse(texto.contains("Lectura privada") || texto.contains(PAQUETE));
            if (vista instanceof Button && texto.startsWith(rotulo)) return (Button) vista;
        }
        if (vista instanceof ViewGroup) {
            ViewGroup grupo = (ViewGroup) vista;
            for (int i = 0; i < grupo.getChildCount(); ++i) {
                Button b = buscar(grupo.getChildAt(i), rotulo);
                if (b != null) return b;
            }
        }
        return null;
    }

    private Button continuar(Activity a) {
        Button b = buscar(a.getWindow().getDecorView(), "Continuar");
        assertNotNull(b);
        return b;
    }

    private void esperar() {
        shadowOf(Looper.getMainLooper()).idleFor(4, TimeUnit.SECONDS);
    }

    @Test public void elAccesoFijadoSoloAbreLaPausa() {
        Activity a = Robolectric.buildActivity(Activity.class).setup().get();
        if (Build.VERSION.SDK_INT < 26) {
            assertFalse(PausaAccesos.admite(a));
            assertFalse(PausaAccesos.fijar(a, PAQUETE));
            return;
        }
        ShortcutManager gestor = a.getSystemService(ShortcutManager.class);
        shadowOf(gestor).setIsRequestPinShortcutSupported(false);
        assertFalse(PausaAccesos.fijar(a, PAQUETE));
        shadowOf(gestor).setIsRequestPinShortcutSupported(true);
        assertTrue(PausaAccesos.fijar(a, PAQUETE));
        assertEquals(1, gestor.getPinnedShortcuts().size());
        assertTrue(PausaAccesos.fijados(a).contains(PAQUETE));
        ShortcutInfo acceso = gestor.getPinnedShortcuts().get(0);
        assertEquals("Lectura privada", acceso.getShortLabel());
        assertEquals(1, acceso.getIntents().length);
        Intent i = acceso.getIntent();
        assertEquals(PausaPreviaActivity.class.getName(), i.getComponent().getClassName());
        assertEquals(PAQUETE, PausaAccesos.paquete(i));
        assertTrue(i.getExtras() == null || i.getExtras().isEmpty());
        assertTrue((i.getFlags() & Intent.FLAG_ACTIVITY_EXCLUDE_FROM_RECENTS) != 0);
        assertNull(shadowOf(a).getNextStartedActivity());
    }

    @Test public void unaAppYaAbiertaNoVuelveAlFrenteHastaElToque() {
        contexto.startActivity(PausaConfig.destino(contexto, PAQUETE));
        assertEquals(APP, shadowOf(RuntimeEnvironment.getApplication()).getNextStartedActivity().getComponent());
        Intent acceso = PausaAccesos.pausa(contexto, PAQUETE)
                .putExtra(Intent.EXTRA_INTENT, new Intent(Intent.ACTION_VIEW, Uri.parse("https://example.com")));
        PausaPreviaActivity a = Robolectric.buildActivity(PausaPreviaActivity.class, acceso).setup().get();
        Button seguir = continuar(a);
        assertFalse(seguir.isEnabled());
        seguir.performClick();
        assertNull(shadowOf(a).getNextStartedActivity());
        esperar();
        assertTrue(seguir.isEnabled());
        assertNull(shadowOf(a).getNextStartedActivity());
        seguir.performClick();
        seguir.performClick();
        Intent destino = shadowOf(a).getNextStartedActivity();
        assertEquals(APP, destino.getComponent());
        assertEquals(Intent.ACTION_MAIN, destino.getAction());
        assertTrue(destino.hasCategory(Intent.CATEGORY_LAUNCHER));
        assertNull(destino.getData());
        assertNull(destino.getExtras());
        assertNull(shadowOf(a).getNextStartedActivity());
        assertTrue(a.isFinishing());
    }

    @Test public void alGirarOReabrirNoSePuedeReutilizarLaPausaAnterior() {
        ActivityController<PausaPreviaActivity> ctl = pausa();
        Button anterior = continuar(ctl.get());
        esperar();
        ctl.recreate();
        PausaPreviaActivity a = ctl.get();
        anterior.performClick();
        assertNull(shadowOf(a).getNextStartedActivity());
        Button nueva = continuar(a);
        assertTrue(nueva.isEnabled());
        a.onNewIntent(PausaAccesos.pausa(contexto, PAQUETE));
        nueva.performClick();
        assertFalse(continuar(a).isEnabled());
        assertNull(shadowOf(a).getNextStartedActivity());
        esperar();
        continuar(a).performClick();
        assertEquals(APP, shadowOf(a).getNextStartedActivity().getComponent());
    }

    @Test public void volverYAtrasSoloLlevanAlInicio() {
        for (boolean atras : new boolean[]{false, true}) {
            PausaPreviaActivity a = pausa().get();
            Button seguir = continuar(a);
            if (atras) a.onBackPressed();
            else buscar(a.getWindow().getDecorView(), "Volver al inicio").performClick();
            esperar();
            seguir.performClick();
            Intent i = shadowOf(a).getNextStartedActivity();
            assertTrue(i.hasCategory(Intent.CATEGORY_HOME));
            assertNull(shadowOf(a).getNextStartedActivity());
            assertTrue(a.isFinishing());
        }
    }

    @Test public void laBajaSeCompruebaTambienAlContinuar() {
        PausaPreviaActivity a = pausa().get();
        PausaConfig.elegir(contexto, PAQUETE, false);
        esperar();
        continuar(a).performClick();
        assertTrue(a.isFinishing());
        assertNull(shadowOf(a).getNextStartedActivity());
        assertNull(PausaAccesos.destino(contexto, PAQUETE));
    }

    @Test public void noReenviaEnlacesNiDestinosAjenos() {
        for (Intent i : new Intent[]{
                PausaAccesos.pausa(contexto, PAQUETE).setAction(Intent.ACTION_VIEW),
                PausaAccesos.pausa(contexto, null).setData(Uri.parse("https://example.com")),
                PausaAccesos.pausa(contexto, null),
                PausaAccesos.pausa(contexto, contexto.getPackageName()),
                PausaAccesos.pausa(contexto, "test.otra")}) {
            PausaPreviaActivity a = Robolectric.buildActivity(PausaPreviaActivity.class, i).create().get();
            assertTrue(a.isFinishing());
            assertNull(shadowOf(a).getNextStartedActivity());
        }
    }
}
