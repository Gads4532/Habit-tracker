package io.github.gads4532.organizacion;

import android.app.Activity;
import android.content.Context;
import android.content.res.Configuration;
import android.os.Looper;
import android.view.View;
import android.widget.Button;

import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.Robolectric;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.annotation.Config;

import java.util.concurrent.TimeUnit;

import static org.junit.Assert.*;
import static org.robolectric.Shadows.shadowOf;

@RunWith(RobolectricTestRunner.class)
@Config(sdk = {24,35}, qualifiers = "mdpi")
public class PausaVistaTest {
    @Test public void salidaInmediataYContinuarSoloTrasLaEspera() {
        Activity a = Robolectric.buildActivity(Activity.class).setup().get();
        int[] acciones = {0,0};
        View vista = PausaVista.crear(a, "¿Quieres entrar?", "Tómate un momento para decidir.", 3,
                () -> acciones[0]++, () -> acciones[1]++);
        a.setContentView(vista);
        Button inicio = vista.findViewWithTag("pausa_inicio");
        Button seguir = vista.findViewWithTag("pausa_continuar");
        assertTrue(inicio.isEnabled());
        assertFalse(seguir.isEnabled());
        inicio.performClick();
        seguir.performClick();
        assertArrayEquals(new int[]{1,0}, acciones);
        shadowOf(Looper.getMainLooper()).idleFor(2, TimeUnit.SECONDS);
        assertFalse(seguir.isEnabled());
        shadowOf(Looper.getMainLooper()).idleFor(1, TimeUnit.SECONDS);
        assertTrue(seguir.isEnabled());
        assertEquals("Continuar", seguir.getText().toString());
        seguir.performClick();
        assertArrayEquals(new int[]{1,1}, acciones);
    }

    @Test public void cabeEnPantallaEstrechaYApaisadaConTextoGrande() {
        Context app = RuntimeEnvironment.getApplication();
        Configuration cfg = new Configuration(app.getResources().getConfiguration());
        cfg.fontScale = 1.8f;
        for (int[] tam : new int[][]{{320, 480}, {560, 300}, {810, 960}}) {
            cfg.screenWidthDp = tam[0];
            cfg.screenHeightDp = tam[1];
            Context c = app.createConfigurationContext(cfg);
            View v = PausaVista.crear(c, "¿Quieres entrar?", "Tómate un momento para decidir.", 0,
                    () -> {}, () -> {});
            v.measure(View.MeasureSpec.makeMeasureSpec(tam[0], View.MeasureSpec.EXACTLY),
                    View.MeasureSpec.makeMeasureSpec(tam[1], View.MeasureSpec.EXACTLY));
            v.layout(0, 0, tam[0], tam[1]);
            for (String nombre : new String[]{"pausa_inicio", "pausa_continuar"}) {
                Button b = v.findViewWithTag(nombre);
                int[] posicion = new int[2];
                b.getLocationInWindow(posicion);
                assertTrue(b.isEnabled());
                assertTrue(b.getHeight() >= 48);
                assertTrue(posicion[0] >= 0 && posicion[0] + b.getWidth() <= tam[0]);
                assertTrue(posicion[1] >= 0 && posicion[1] + b.getHeight() <= tam[1]);
            }
        }
    }
}
