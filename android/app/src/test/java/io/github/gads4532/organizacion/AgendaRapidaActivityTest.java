package io.github.gads4532.organizacion;

import android.app.Application;
import android.app.KeyguardManager;
import android.content.Intent;
import android.os.Looper;
import android.view.View;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.ListView;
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
import org.robolectric.util.ReflectionHelpers;

import java.text.SimpleDateFormat;
import java.util.Calendar;
import java.util.Locale;

import static org.junit.Assert.*;
import static org.robolectric.Shadows.shadowOf;

@RunWith(RobolectricTestRunner.class)
@Config(sdk = {24,35}, qualifiers = "es-w360dp-h760dp-port-mdpi")
public class AgendaRapidaActivityTest {
    Application app;
    ActivityController<AgendaRapidaActivity> ctl;
    AgendaRapidaActivity pantalla;
    ListView lista;
    Button[] dias;

    private JSONObject fila(String titulo, String tipo, String hora, boolean hecha) throws Exception {
        return new JSONObject().put("titulo",titulo).put("tipo",tipo).put("hora",hora)
                .put("min",30).put("hecha",hecha);
    }

    @Before public void abrir() throws Exception {
        app = RuntimeEnvironment.getApplication();
        Calendar hoy = Calendar.getInstance();
        JSONArray datos = new JSONArray();
        for (int i=0; i<=6; i++) {
            String fecha = new SimpleDateFormat("yyyy-MM-dd",Locale.US).format(hoy.getTime());
            JSONArray filas = i == 0 ? new JSONArray()
                    .put(fila("Meditación","Hábito","08:00",true))
                    .put(fila("Revisar el proyecto","Trabajo","09:00",false))
                    .put(fila("Caminar por el parque","Hábito","16:00",false))
                    .put(fila("Lectura","Hábito","20:30",false))
                    .put(fila("Comprar fruta","Tarea","",false).put("grupo","tareas").put("elegida",true))
                    : new JSONArray().put(fila("Entrega " + i,"Estudio","12:00",false).put("grupo","estudio"))
                            .put(fila("Enviar carta " + i,"Otro","13:00",false).put("grupo","tareas"));
            datos.put(new JSONObject().put("fecha",fecha).put("filas",filas));
            hoy.add(Calendar.DAY_OF_MONTH,1);
        }
        assertTrue(AgendaTelefono.guardar(app, new JSONObject().put("v",1).put("panel",false)
                .put("dias",datos).toString()));
        ctl = Robolectric.buildActivity(AgendaRapidaActivity.class).setup();
        enlazar();
    }

    private void enlazar() {
        pantalla = ctl.get();
        lista = ReflectionHelpers.getField(pantalla,"lista");
        dias = ReflectionHelpers.getField(pantalla,"dias");
    }

    @After public void cerrar() {
        ctl.pause().stop().destroy();
        AgendaTelefono.guardar(app,"");
    }

    private String texto(View v) {
        if (v instanceof TextView) return ((TextView) v).getText().toString();
        StringBuilder s = new StringBuilder();
        if (v instanceof ViewGroup) {
            ViewGroup g = (ViewGroup)v;
            for (int i = 0; i < g.getChildCount(); i++) s.append(texto(g.getChildAt(i)));
        }
        return s.toString();
    }

    private String contenido() {
        StringBuilder s = new StringBuilder();
        for (int i = 0; i < lista.getCount(); i++) s.append(texto(lista.getAdapter().getView(i,null,lista)));
        return s.toString();
    }

    @Test public void diasFranjasHorasYCierreSinWebView() {
        assertTrue(dias[0].isSelected());
        String hoy = contenido();
        for (String esperado : new String[]{"Mañana","Tarde","Noche","Sin hora","Completadas",
                "9:00 AM","4:00 PM","8:30 PM","Comprar fruta"}) assertTrue(hoy, hoy.contains(esperado));
        assertFalse(hoy.contains("Meditación"));
        lista.performItemClick(null,lista.getCount()-1,0);
        assertTrue(contenido().contains("Meditación"));
        lista.performItemClick(null,0,0);
        assertFalse(contenido().contains("Revisar el proyecto"));
        assertEquals(7,dias.length);
        for (int i = 1; i < dias.length; i++) {
            dias[i].performClick();
            assertTrue(dias[i].isSelected());
            assertTrue(contenido().contains("Entrega " + i));
            assertTrue(contenido().contains("12:00 PM"));
            assertFalse(contenido().contains("Comprar fruta"));
        }
        assertNull(AgendaTelefono.dia(app,-1));
        assertNull(AgendaTelefono.dia(app,7));
        pantalla.onBackPressed();
        assertTrue(pantalla.isFinishing());
        assertNull(shadowOf(pantalla).getNextStartedActivity());
    }

    @Test public void soloEditarAbreLaAplicacionConLaFechaElegida() {
        dias[3].performClick();
        assertNull(shadowOf(pantalla).getNextStartedActivity());
        Button editar = ReflectionHelpers.getField(pantalla,"editar");
        editar.performClick();
        Intent acceso = shadowOf(pantalla).getNextStartedActivity();
        assertEquals(MainActivity.class.getName(),acceso.getComponent().getClassName());
        assertEquals(AgendaTelefono.ABRIR,acceso.getAction());
        assertEquals(3,acceso.getIntExtra("diaAgenda",-1));
        assertEquals(1,acceso.getExtras().size());
        assertTrue(pantalla.isFinishing());
    }

    @Test public void widgetFiltraTodaLaSemanaYVerTodoConservaLaFecha() {
        ctl.pause().stop().destroy();
        ctl = Robolectric.buildActivity(AgendaRapidaActivity.class,
                new Intent(app,AgendaRapidaActivity.class).putExtra("grupoWidget","tareas")).setup();
        enlazar();
        TextView titulo = ReflectionHelpers.getField(pantalla,"titulo");
        assertEquals("Tareas",texto(titulo));
        assertTrue(contenido().contains("Comprar fruta"));
        assertFalse(contenido().contains("Caminar"));
        for (int i = 1; i < dias.length; i++) {
            dias[i].performClick();
            assertTrue(contenido().contains("Enviar carta " + i));
            assertFalse(contenido().contains("Entrega"));
        }
        ctl.recreate();
        enlazar();
        assertTrue(dias[6].isSelected());
        assertTrue(contenido().contains("Enviar carta 6"));
        assertFalse(contenido().contains("Entrega"));
        Button verTodo = ReflectionHelpers.getField(pantalla,"verTodo");
        assertTrue(verTodo.isShown());
        verTodo.performClick();
        assertFalse(verTodo.isShown());
        assertTrue(dias[6].isSelected());
        assertTrue(contenido().contains("Entrega 6"));
        ctl.recreate();
        enlazar();
        assertTrue(contenido().contains("Entrega 6"));
        assertNull(shadowOf(pantalla).getNextStartedActivity());
    }

    @Test public void cadaAccesoReemplazaElFiltroInclusoSiAbreLaAgendaCompleta() {
        TextView titulo = ReflectionHelpers.getField(pantalla,"titulo");
        pantalla.onNewIntent(new Intent().putExtra("grupoWidget","elegidas"));
        assertEquals("Mi selección",texto(titulo));
        assertTrue(contenido().contains("Comprar fruta"));
        assertFalse(contenido().contains("Lectura"));
        pantalla.onNewIntent(new Intent().putExtra("grupoWidget","estudio"));
        assertTrue(contenido().contains("Sin actividades"));
        dias[1].performClick();
        assertTrue(contenido().contains("Entrega 1"));
        assertFalse(contenido().contains("Enviar carta"));
        for (String acceso : new String[]{null,"agenda","pausa","meditacion","desconocido"}) {
            pantalla.onNewIntent(new Intent().putExtra("grupoWidget","habitos"));
            assertEquals("Hábitos",texto(titulo));
            assertTrue(contenido().contains("Lectura"));
            assertFalse(contenido().contains("Comprar fruta"));
            dias[1].performClick();
            pantalla.onNewIntent(acceso == null ? new Intent() : new Intent().putExtra("grupoWidget",acceso));
            assertEquals("Agenda",texto(titulo));
            assertTrue(dias[0].isSelected());
            assertTrue(contenido().contains("Comprar fruta"));
        }
    }

    @Test public void suenoMuestraLaHoraDeAcostarseAunqueNoHayaActividades() {
        app.getSharedPreferences(AgendaTelefono.CANAL,Application.MODE_PRIVATE)
                .edit().putString("horaCama","22:25").apply();
        pantalla.onNewIntent(new Intent().putExtra("grupoWidget","sueno"));
        assertTrue(contenido().contains("Acostarse · 10:25 PM"));
        assertFalse(contenido().contains("Sin actividades"));
        assertFalse(contenido().contains("Comprar fruta"));
        pantalla.onNewIntent(new Intent().putExtra("grupoWidget","metas"));
        assertTrue(contenido().contains("Sin actividades"));
        assertFalse(contenido().contains("Acostarse"));
    }

    @Test public void alBloquearYSalirDeCuentaNoQuedanFilasExpuestas() {
        ctl.pause();
        shadowOf(app.getSystemService(KeyguardManager.class)).setKeyguardLocked(true);
        ctl.resume();
        assertFalse(lista.isShown());
        shadowOf(app.getSystemService(KeyguardManager.class)).setKeyguardLocked(false);
        pantalla.onWindowFocusChanged(true);
        assertTrue(lista.isShown());
        assertTrue(contenido().contains("Comprar fruta"));
        AgendaTelefono.guardar(app,"");
        shadowOf(Looper.getMainLooper()).idle();
        assertFalse(contenido().contains("Comprar fruta"));
        assertTrue(contenido().contains("actualizar"));
    }
}
