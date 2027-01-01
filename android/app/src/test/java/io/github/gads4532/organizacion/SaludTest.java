package io.github.gads4532.organizacion;

import android.content.ComponentName;
import android.content.Context;
import android.content.pm.ActivityInfo;
import android.content.pm.PackageInfo;
import android.content.pm.PackageManager;
import android.webkit.JavascriptInterface;

import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.Robolectric;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.annotation.Config;

import java.time.LocalDate;
import java.util.Arrays;
import java.util.HashSet;
import java.util.Set;

import static org.junit.Assert.*;

@RunWith(RobolectricTestRunner.class)
@Config(sdk=35)
public class SaludTest {
    private static final String ID="39157183-7064-4343-9424-9670eb9c4a44";
    private static final String DIA="2026-03-11";

    @Test @Config(sdk=24) public void telefonoAnteriorNoPrecisaClasesDeSalud() throws Exception {
        assertFalse(Salud.disponible(RuntimeEnvironment.getApplication()));
        Class<?> puente=Class.forName(MainActivity.class.getName()+"$Puente");
        assertNotNull(puente.getDeclaredMethod("saludDisponible").getAnnotation(JavascriptInterface.class));
        assertNotNull(puente.getDeclaredMethod("leerSalud",String.class,String.class,String.class)
                .getAnnotation(JavascriptInterface.class));
    }

    @Test public void limiteDeTreintaDiasLocalesYFechasReales() {
        LocalDate hoy=LocalDate.parse(DIA);
        assertTrue(SaludAndroid.fechaValida(DIA,hoy));
        assertTrue(SaludAndroid.fechaValida("2026-02-10",hoy));
        assertFalse(SaludAndroid.fechaValida("2026-02-09",hoy));
        assertFalse(SaludAndroid.fechaValida("2026-02-29",hoy));
        assertFalse(SaludAndroid.fechaValida("2026-03-12",hoy));
    }

    @Test public void soloSeAceptaElPermisoSolicitado() {
        for (Salud.Medida m : Salud.Medida.values()) {
            assertTrue(Salud.formato(ID,m.clave,DIA));
            assertTrue(Salud.autorizado(m,new String[]{m.permiso},new int[]{PackageManager.PERMISSION_GRANTED}));
            assertFalse(Salud.autorizado(m,new String[]{m.permiso},new int[]{PackageManager.PERMISSION_DENIED}));
            assertFalse(Salud.autorizado(m,new String[]{"otro"},new int[]{PackageManager.PERMISSION_GRANTED}));
            assertFalse(Salud.autorizado(m,new String[]{},new int[]{}));
        }
        assertFalse(Salud.formato("", "pasos",DIA));
        assertFalse(Salud.formato(ID, "desconocido",DIA));
        assertFalse(Salud.formato(ID, "peso","11/03/2026"));
    }

    @Test public void laLecturaQuedaLigadaAlDocumentoYPerfilQueLaPidieron() {
        Salud.Consulta c=new Salud.Consulta(7,ID,Salud.Medida.PESO,DIA);
        assertEquals(7,c.pagina);
        for(String esperado:new String[]{"window===window.top","location.origin","location.pathname",
                "window.opSalud.id===","window.opSalud.metrica===","window.opSalud.fecha===",
                "window.opSalud.vigente()===true",ID,"peso",DIA}) assertTrue(c.condicion.contains(esperado));
    }

    @SuppressWarnings("deprecation")
    @Test public void sinEscrituraNiAccesoEnSegundoPlano() throws Exception {
        Context c=RuntimeEnvironment.getApplication();
        PackageInfo info=c.getPackageManager().getPackageInfo(c.getPackageName(),PackageManager.GET_PERMISSIONS);
        Set<String> salud=new HashSet<>();
        for(String p:info.requestedPermissions) if(p.startsWith("android.permission.health.")) salud.add(p);
        assertEquals(new HashSet<>(Arrays.asList("android.permission.health.READ_DISTANCE",
                "android.permission.health.READ_STEPS","android.permission.health.READ_WEIGHT",
                "android.permission.health.READ_EXERCISE")),salud);
        ActivityInfo alias=c.getPackageManager().getActivityInfo(
                new ComponentName(c,c.getPackageName()+".SaludPermisos"),0);
        assertEquals("android.permission.START_VIEW_PERMISSION_USAGE",alias.permission);
        assertEquals(SaludPermisosActivity.class.getName(),alias.targetActivity);
        assertTrue(alias.exported);
        SaludPermisosActivity actividad=Robolectric.buildActivity(SaludPermisosActivity.class).setup().get();
        assertNotNull(actividad.findViewById(android.R.id.content));
    }
}
