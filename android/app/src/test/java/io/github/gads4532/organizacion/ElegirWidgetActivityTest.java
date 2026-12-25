package io.github.gads4532.organizacion;

import android.app.Activity;
import android.appwidget.AppWidgetHost;
import android.appwidget.AppWidgetManager;
import android.appwidget.AppWidgetProviderInfo;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.pm.ActivityInfo;
import android.content.pm.ApplicationInfo;
import android.os.Build;
import android.os.Bundle;
import android.widget.EditText;

import org.junit.Before;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.Robolectric;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.android.controller.ActivityController;
import org.robolectric.annotation.Config;
import org.robolectric.annotation.Implementation;
import org.robolectric.annotation.Implements;
import org.robolectric.shadows.ShadowAppWidgetHost;
import org.robolectric.shadows.ShadowAppWidgetManager;
import org.robolectric.util.ReflectionHelpers;

import java.util.Collections;
import java.util.List;

import static org.junit.Assert.*;
import static org.robolectric.Shadows.shadowOf;

@RunWith(RobolectricTestRunner.class)
@Config(sdk={24,35},shadows={ElegirWidgetActivityTest.Host.class})
public class ElegirWidgetActivityTest {
    @Implements(AppWidgetHost.class)
    public static class Host extends ShadowAppWidgetHost {
        static int eliminado, configurar;
        @Implementation protected int allocateAppWidgetId() { return 73; }
        @Implementation protected void deleteAppWidgetId(int id) { eliminado = id; }
        @Implementation protected void startAppWidgetConfigureActivityForResult(Activity a,int id,int flags,int request,Bundle options) {
            assertEquals(73,id);
            configurar = request;
        }
    }

    private Context app;
    private AppWidgetProviderInfo clima;
    private ShadowAppWidgetManager administrador;
    private ActivityController<ElegirWidgetActivity> ctl;

    @Before public void preparar() {
        Host.eliminado = Host.configurar = 0;
        app = RuntimeEnvironment.getApplication();
        app.getSharedPreferences(AgendaTelefono.CANAL,Context.MODE_PRIVATE).edit().putBoolean("panel",false).apply();
        administrador = shadowOf(AppWidgetManager.getInstance(app));
        administrador.setValidWidgetProviderComponentName(true);
        administrador.setAllowedToBindAppWidgets(false);
        clima = proveedor("org.clima","Previsión");
        proveedor(app.getPackageName(),"Agenda");
        proveedor("org.cerrado","Privado").widgetCategory = AppWidgetProviderInfo.WIDGET_CATEGORY_KEYGUARD;
        if (Build.VERSION.SDK_INT >= 28) proveedor("org.oculto","Oculto").widgetFeatures = AppWidgetProviderInfo.WIDGET_FEATURE_HIDE_FROM_PICKER;
        ctl = Robolectric.buildActivity(ElegirWidgetActivity.class);
    }

    private AppWidgetProviderInfo proveedor(String paquete,String etiqueta) {
        AppWidgetProviderInfo p = new AppWidgetProviderInfo();
        p.provider = new ComponentName(paquete,paquete + ".Widget");
        p.widgetCategory = AppWidgetProviderInfo.WIDGET_CATEGORY_HOME_SCREEN;
        ActivityInfo info = new ActivityInfo();
        info.name = p.provider.getClassName();
        info.packageName = paquete;
        info.applicationInfo = new ApplicationInfo();
        info.nonLocalizedLabel = etiqueta;
        ReflectionHelpers.setField(p,"providerInfo",info);
        administrador.addInstalledProvider(p);
        return p;
    }

    private ElegirWidgetActivity elegir() {
        ElegirWidgetActivity a = ctl.setup().get();
        ReflectionHelpers.callInstanceMethod(a,"elegir",ReflectionHelpers.ClassParameter.from(ComponentName.class,clima.provider));
        return a;
    }

    @Test public void buscarSinAcentosExcluyePropiosYPrivados() {
        proveedor("org.reloj","Reloj");
        ElegirWidgetActivity a = ctl.setup().get();
        EditText buscar = ReflectionHelpers.getField(a,"buscar");
        List<?> resultados = ReflectionHelpers.getField(a,"visibles");
        assertEquals(2,resultados.size());
        buscar.setText("prevision");
        assertEquals(1,resultados.size());
        buscar.setText("Privado");
        assertTrue(resultados.isEmpty());
        assertNull(shadowOf(a).getNextStartedActivity());
        assertTrue(WidgetsExternos.ids(app).isEmpty());
    }

    @Test public void solicitaPermisoYLoRecuperaAlRotar() {
        ElegirWidgetActivity a = elegir();
        var pedido = shadowOf(a).getNextStartedActivityForResult();
        assertEquals(AppWidgetManager.ACTION_APPWIDGET_BIND,pedido.intent.getAction());
        assertEquals(73,pedido.intent.getIntExtra(AppWidgetManager.EXTRA_APPWIDGET_ID,0));
        assertEquals(clima.provider,pedido.intent.getParcelableExtra(AppWidgetManager.EXTRA_APPWIDGET_PROVIDER));
        assertTrue(WidgetsExternos.ids(app).isEmpty());
        a = ctl.recreate().get();
        assertNull(shadowOf(a).getNextStartedActivityForResult());
        a.onActivityResult(pedido.requestCode,Activity.RESULT_OK,null);
        assertEquals(Collections.singletonList(73),WidgetsExternos.ids(app));
        assertEquals(Activity.RESULT_OK,shadowOf(a).getResultCode());
        assertEquals(0,Host.eliminado);
    }

    @Test public void vinculaYConfiguraAntesDeGuardar() {
        administrador.setAllowedToBindAppWidgets(true);
        clima.configure = new ComponentName("org.clima","org.clima.Ciudad");
        ElegirWidgetActivity a = elegir();
        assertTrue(WidgetsExternos.ids(app).isEmpty());
        assertNotEquals(0,Host.configurar);
        a.onActivityResult(Host.configurar,Activity.RESULT_OK,null);
        assertEquals(Collections.singletonList(73),WidgetsExternos.ids(app));
        assertTrue(a.isFinishing());
    }

    @Test public void cancelarLaConfiguracionLiberaElId() {
        administrador.setAllowedToBindAppWidgets(true);
        clima.configure = new ComponentName("org.clima","org.clima.Ciudad");
        ElegirWidgetActivity a = elegir();
        a.onActivityResult(Host.configurar,Activity.RESULT_CANCELED,null);
        assertTrue(WidgetsExternos.ids(app).isEmpty());
        assertEquals(73,Host.eliminado);
    }

    @Test public void cancelarPermisoNoAnadeElWidget() {
        ElegirWidgetActivity a = elegir();
        int permiso = shadowOf(a).getNextStartedActivityForResult().requestCode;
        a.onActivityResult(permiso,Activity.RESULT_CANCELED,null);
        assertEquals(73,Host.eliminado);
        assertEquals(Activity.RESULT_CANCELED,shadowOf(a).getResultCode());
        assertTrue(WidgetsExternos.ids(app).isEmpty());
    }

    @Test public void rechazaIdSustituido() {
        ElegirWidgetActivity a = elegir();
        int permiso = shadowOf(a).getNextStartedActivityForResult().requestCode;
        a.onActivityResult(permiso,Activity.RESULT_OK,new Intent().putExtra(AppWidgetManager.EXTRA_APPWIDGET_ID,74));
        assertEquals(73,Host.eliminado);
        assertTrue(WidgetsExternos.ids(app).isEmpty());
    }

    @Test public void evitaGuardarTrasCambiarDeCuenta() {
        ElegirWidgetActivity a = elegir();
        int permiso = shadowOf(a).getNextStartedActivityForResult().requestCode;
        WidgetsExternos.limpiar(app);
        a.onActivityResult(permiso,Activity.RESULT_OK,null);
        assertTrue(a.isFinishing());
        assertTrue(WidgetsExternos.ids(app).isEmpty());
        assertEquals(Activity.RESULT_CANCELED,shadowOf(a).getResultCode());
    }
}
