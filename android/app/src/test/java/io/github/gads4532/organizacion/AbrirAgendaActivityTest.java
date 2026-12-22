package io.github.gads4532.organizacion;

import android.content.Intent;
import android.content.pm.PackageManager;
import android.net.Uri;
import android.webkit.WebView;

import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.Robolectric;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.annotation.Config;
import org.robolectric.util.ReflectionHelpers;

import static org.junit.Assert.*;
import static org.robolectric.Shadows.shadowOf;

@RunWith(RobolectricTestRunner.class)
@Config(sdk = {24, 35})
public class AbrirAgendaActivityTest {
    private static final String URL = "organizacionpersonal://agenda/telefono";

    private Intent abrir(String accion, String url) {
        Intent enlace = new Intent(accion, Uri.parse(url)).addCategory(Intent.CATEGORY_BROWSABLE)
                .putExtra(AvisoReceptor.EXTRA_ACC, "hecho");
        AbrirAgendaActivity entrada = Robolectric.buildActivity(AbrirAgendaActivity.class, enlace).create().get();
        assertTrue(entrada.isFinishing());
        return shadowOf(entrada).getNextStartedActivity();
    }

    @Test public void soloAdmiteElEnlaceExacto() {
        assertNull(abrir(Intent.ACTION_SEND, URL));
        assertNull(abrir(Intent.ACTION_VIEW, URL + "?actividad=1"));
        assertNull(abrir(Intent.ACTION_VIEW, URL + "#otra"));
        assertNull(abrir(Intent.ACTION_VIEW, "https://agenda/telefono"));
    }

    @Test public void abreElPanelAlArrancarYAlVolverSinRecargarLaPagina() {
        PackageManager pm = RuntimeEnvironment.getApplication().getPackageManager();
        Intent externo = new Intent(Intent.ACTION_VIEW, Uri.parse(URL)).addCategory(Intent.CATEGORY_BROWSABLE);
        assertEquals(AbrirAgendaActivity.class.getName(),
                pm.resolveActivity(externo, PackageManager.MATCH_DEFAULT_ONLY).activityInfo.name);
        Intent interno = abrir(Intent.ACTION_VIEW, URL);
        assertEquals(MainActivity.class.getName(), interno.getComponent().getClassName());
        assertNull(interno.getExtras());
        assertNull(interno.getData());
        assertNotEquals(0, interno.getFlags() & Intent.FLAG_ACTIVITY_SINGLE_TOP);
        MainActivity app = Robolectric.buildActivity(MainActivity.class, interno).create().get();
        WebView web = ReflectionHelpers.getField(app, "web");
        assertEquals(MainActivity.HOME, shadowOf(web).getLastLoadedUrl());
        shadowOf(web).getWebViewClient().onPageFinished(web, MainActivity.HOME);
        assertEquals("window.opAbrirAgendaTelefono?.()", shadowOf(web).getLastEvaluatedJavascript());
        app.onNewIntent(new Intent(AgendaTelefono.ABRIR));
        assertEquals("window.opAbrirAgendaHoy?.()", shadowOf(web).getLastEvaluatedJavascript());
        app.onNewIntent(interno);
        assertEquals("window.opAbrirAgendaTelefono?.()", shadowOf(web).getLastEvaluatedJavascript());
    }
}
