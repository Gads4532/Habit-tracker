package io.github.gads4532.organizacion;

import android.app.Application;
import android.appwidget.AppWidgetManager;
import android.content.pm.ShortcutManager;
import android.widget.TextView;

import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.Robolectric;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.annotation.Config;
import org.robolectric.shadows.ShadowToast;
import org.robolectric.util.ReflectionHelpers;

import java.util.Collections;

import static org.junit.Assert.*;
import static org.robolectric.Shadows.shadowOf;

@RunWith(RobolectricTestRunner.class)
@Config(sdk = 35, qualifiers = "w360dp-h760dp-port-mdpi")
public class PausaInicioTest {
    @Test public void sinWidgetsSeOfrecePausaUnaVezYSeRevisaAlVolver() {
        Application app = RuntimeEnvironment.getApplication();
        AppWidgetManager w = AppWidgetManager.getInstance(app);
        shadowOf(w).setRequestPinAppWidgetSupported(false);
        ShortcutManager m = app.getSystemService(ShortcutManager.class);
        shadowOf(m).setIsRequestPinShortcutSupported(true);
        var ctl = Robolectric.buildActivity(PausaActivity.class).setup();
        TextView boton = ReflectionHelpers.getField(ctl.get(),"widget");
        assertTrue(boton.isShown());
        assertEquals("Añadir Pausa al inicio", boton.getText());
        assertTrue(m.getPinnedShortcuts().isEmpty());
        boton.performClick();
        ctl.pause().resume();
        assertFalse(boton.isEnabled());
        assertEquals("Pausa ya está en el inicio", boton.getText());
        assertEquals(1, m.getPinnedShortcuts().size());
        assertEquals(PausaActivity.class.getName(), m.getPinnedShortcuts().get(0)
                .getIntent().getComponent().getClassName());
        assertNull(shadowOf(ctl.get()).getNextStartedActivity());
        PausaConfig.guardar(app, Collections.singleton("test.lectura"));
        shadowOf(w).setRequestPinAppWidgetSupported(true);
        ctl.pause().resume();
        assertTrue(boton.isEnabled());
        assertEquals("Añadir widget de Pausa", boton.getText());
        ctl.pause().stop().destroy();
    }

    @Test @Config(sdk = 24)
    public void sinFijacionDirectaSeOfreceAgendaEnAjustesRapidos() {
        var ctl = Robolectric.buildActivity(PausaActivity.class).setup();
        TextView boton = ReflectionHelpers.getField(ctl.get(),"widget");
        assertTrue(boton.isShown());
        assertEquals("Añadir Agenda a Ajustes rápidos", boton.getText());
        boton.performClick();
        assertEquals(ctl.get().getString(R.string.agenda_tile_manual), ShadowToast.getTextOfLatestToast());
        assertNull(shadowOf(ctl.get()).getNextStartedActivity());
        ctl.pause().stop().destroy();
    }
}
