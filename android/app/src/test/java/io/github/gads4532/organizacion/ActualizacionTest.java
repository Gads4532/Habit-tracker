package io.github.gads4532.organizacion;

import android.content.Context;
import android.content.pm.PackageInfo;
import android.content.pm.Signature;
import android.os.Build;

import androidx.core.content.FileProvider;

import java.io.File;
import java.net.URL;

import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.Robolectric;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.annotation.Config;

import static org.junit.Assert.*;
import static org.robolectric.Shadows.shadowOf;

@RunWith(RobolectricTestRunner.class)
@Config(sdk = {24,35})
public class ActualizacionTest {
    @Test public void soloLaPublicacionOficialYSusDescargasHttps() throws Exception {
        assertTrue(Actualizacion.origenValido(new URL(Actualizacion.APK)));
        assertTrue(Actualizacion.origenValido(new URL("https://release-assets.githubusercontent.com/archivo")));
        for (String origen : new String[]{"http://github.com/x", "https://github.com.otro.test/x",
                "https://github.com:3030/x", "https://cuenta@github.com/x", "file:///x"})
            assertFalse(Actualizacion.origenValido(new URL(origen)));
    }

    @SuppressWarnings("deprecation")
    private PackageInfo app(int n) {
        PackageInfo info = new PackageInfo();
        info.packageName = "prueba";
        info.versionCode = n;
        info.signatures = new Signature[]{new Signature("abcd")};
        return info;
    }

    @Test @Config(sdk = 24)
    public void soloAceptaUnaVersionSuperiorDeLaMismaAppYFirma() {
        PackageInfo anterior = app(5), siguiente = app(6);
        assertTrue(Actualizacion.comprobar(anterior, siguiente));
        assertFalse(Actualizacion.comprobar(anterior, app(5)));
        assertFalse(Actualizacion.comprobar(siguiente, anterior));
        assertThrows(SecurityException.class, () -> Actualizacion.comprobar(anterior, null));
        siguiente.packageName = "otra";
        assertThrows(SecurityException.class, () -> Actualizacion.comprobar(anterior, siguiente));
        siguiente.packageName = anterior.packageName;
        siguiente.signatures[0] = new Signature("cadb");
        assertThrows(SecurityException.class, () -> Actualizacion.comprobar(anterior, siguiente));
        siguiente.signatures = null;
        assertThrows(SecurityException.class, () -> Actualizacion.comprobar(anterior, siguiente));
    }

    @Test public void elProveedorSoloComparteLaCarpetaDeActualizaciones() {
        Context c = RuntimeEnvironment.getApplication();
        String id = c.getPackageName() + ".actualizaciones";
        assertEquals("content", FileProvider.getUriForFile(c,id,new File(c.getCacheDir(),"actualizaciones/nueva.apk")).getScheme());
        assertThrows(IllegalArgumentException.class, () -> FileProvider.getUriForFile(c,id,new File(c.getCacheDir(),"otro")));
        assertThrows(IllegalArgumentException.class, () -> FileProvider.getUriForFile(c,id,new File(c.getFilesDir(),"app")));
    }

    @Test public void abrirLaPantallaNoPidePermisosNiInstala() {
        var control = Robolectric.buildActivity(ActualizarActivity.class).setup();
        assertNull(shadowOf(control.get()).getNextStartedActivity());
        if (Build.VERSION.SDK_INT >= 28) {
            assertThrows(SecurityException.class, () -> Actualizacion.comprobar(app(2), app(3)));
        }
        control.pause().stop().destroy();
    }
}
