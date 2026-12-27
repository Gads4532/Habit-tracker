package io.github.gads4532.organizacion;

import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;

import org.json.JSONArray;
import org.json.JSONObject;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.annotation.Config;

import java.text.SimpleDateFormat;
import java.util.Arrays;
import java.util.Calendar;
import java.util.Locale;

import static org.junit.Assert.*;

@RunWith(RobolectricTestRunner.class)
@Config(sdk = {24,35})
public class WidgetsAgendaTest {
    private final Context c = RuntimeEnvironment.getApplication();

    private JSONObject fila(String titulo, String tipo, String grupo, String hora, boolean hecha) throws Exception {
        JSONObject fila = new JSONObject().put("titulo", titulo).put("tipo", tipo)
                .put("hora", hora).put("min", 5).put("hecha", hecha);
        if (grupo != null) fila.put("grupo", grupo);
        return fila;
    }

    private AgendaTelefono.Dia dia(JSONObject... filas) throws Exception {
        Calendar hoy = Calendar.getInstance();
        String fecha = new SimpleDateFormat("yyyy-MM-dd", Locale.US).format(hoy.getTime());
        return new AgendaTelefono.Dia(fecha, new JSONArray(Arrays.asList(filas)), hoy);
    }

    @Test public void conservaHorarioSinHoraHechasYGruposPersonalizados() throws Exception {
        var dia = dia(fila("Leer", "Hábito · Lectura", "habitos", "", false),
                fila("Clase", "Actividad", "estudio", "10:00", false),
                fila("Meditar", "Hábito · Mañana", "meditacion", "09:00", true),
                fila("Rutina", "Hábito", "habitos", "08:00", false),
                fila("Trabajar", "Estudio", "tareas", "10:00", true));
        assertEquals(dia.filas, WidgetsAgenda.filas(dia,"agenda"));
        var habitos = WidgetsAgenda.filas(dia,"habitos");
        assertEquals(3, habitos.size());
        assertEquals("Rutina", habitos.get(0).titulo);
        assertTrue(habitos.get(1).hecha);
        assertEquals("", habitos.get(2).hora);
        assertEquals("Meditar", WidgetsAgenda.filas(dia,"meditacion").get(0).titulo);
        assertEquals(1, WidgetsAgenda.filas(dia,"estudio").size());
        assertEquals("Trabajar", WidgetsAgenda.filas(dia,"tareas").get(0).titulo);
        assertTrue(WidgetsAgenda.filas(dia,"pausa").isEmpty());
        assertTrue(WidgetsAgenda.filas(dia,"privado").isEmpty());
        assertTrue(WidgetsAgenda.filas(null,"agenda").isEmpty());
    }

    @Test public void laSeleccionMezclaGruposSinQuitarlosDeSusListas() throws Exception {
        var dia = dia(fila("Repasar", "Estudio", "estudio", "", false).put("elegida", true),
                fila("Terminar", "Tarea", "tareas", "08:00", true).put("elegida", true),
                fila("Sin marcar", "Estudio", "estudio", "09:00", false));
        var lista = WidgetsAgenda.filas(dia, "elegidas");
        assertEquals(2, lista.size());
        assertTrue(lista.get(0).hecha);
        assertEquals("Sin hora · Repasar", WidgetsAgenda.resumen(c,dia,"elegidas"));
        assertEquals(2, WidgetsAgenda.filas(dia,"estudio").size());
        assertEquals("Mi selección", WidgetsAgenda.nombre("elegidas"));
    }

    @Test public void reconoceLasEtiquetasGuardadasAntesDeActualizar() throws Exception {
        var dia = dia(fila("Rutina de meditación", "Hábito · Rutina · Salud", null, "06:00", false),
                fila("Organizar", "Tarea recurrente · Trabajo", null, "", false),
                fila("Repaso", "Actividad · Estudio", null, "", false),
                fila("Meta", "Meta de consistencia", null, "21:00", false),
                fila("Relajación", "Sueño", null, "22:30", false));
        for (String id : new String[]{"meditacion","habitos","tareas","estudio","metas","sueno"})
            assertEquals(id, 1, WidgetsAgenda.filas(dia,id).size());
        assertEquals("Sin hora · Organizar", WidgetsAgenda.resumen(c,dia,"tareas"));
        assertEquals("Iniciar meditación", WidgetsAgenda.resumen(c,null,"meditacion"));
        assertEquals("Elegir aplicaciones", WidgetsAgenda.resumen(c,null,"pausa"));
    }

    @Test public void laHoraDeAcostarseNoDependeDeLosAvisos() {
        SharedPreferences p = c.getSharedPreferences(AgendaTelefono.CANAL,Context.MODE_PRIVATE);
        p.edit().putString("acostarse","22:25").apply();
        assertEquals("Acostarse · 10:25 PM", WidgetsAgenda.resumen(c,null,"sueno"));
        p.edit().putString("horaCama","00:05").apply();
        assertEquals("12:05 AM", WidgetsAgenda.horaCama(c));
        p.edit().putString("horaCama","12:00").apply();
        assertEquals("12:00 PM", WidgetsAgenda.horaCama(c));
        p.edit().clear().apply();
        assertEquals("", WidgetsAgenda.horaCama(c));
    }

    @Test public void seleccionaLaActividadActualOElProgreso() throws Exception {
        var dia = dia(fila("Trabajo", "Tarea", "tareas", "00:00", false).put("min", 1440),
                fila("Repaso", "Estudio", "estudio", "", true),
                fila("Lectura", "Estudio", "estudio", "13:25", true));
        assertEquals("Ahora · Trabajo", WidgetsAgenda.resumen(c,dia,"agenda"));
        assertEquals("2/2 completadas", WidgetsAgenda.resumen(c,dia,"estudio"));
        assertEquals("Sin actividades hoy", WidgetsAgenda.resumen(c,dia,"metas"));
        assertEquals("Abre Agenda para actualizar", WidgetsAgenda.resumen(c,null,"agenda"));
    }

    @Test public void soloConservaResumenesElegidosDeHoyHastaQueSeCierraLaSesion() throws Exception {
        String hoy = dia().fecha;
        JSONObject resumen = new JSONObject().put("fecha",hoy).put("areas","2 áreas activas")
                .put("medibles","3 de 5").put("evitar","Hoy\nregistrado").put("diario","No seleccionado")
                .put("reto",new JSONObject().put("nota","Privado")).put("otro","Privado");
        JSONObject datos = new JSONObject().put("v",1).put("panel",false)
                .put("dias",new JSONArray().put(new JSONObject().put("fecha",hoy).put("filas",new JSONArray())))
                .put("widgets",new JSONArray(Arrays.asList("areas","reto","medibles","evitar")))
                .put("patrones",resumen);
        assertTrue(AgendaTelefono.guardar(c,datos.toString()));
        assertEquals("2 áreas activas", WidgetsAgenda.resumen(c,dia(),"areas"));
        assertEquals("3 de 5", WidgetsAgenda.resumen(c,dia(),"medibles"));
        assertEquals("Hoy registrado", WidgetsAgenda.resumen(c,dia(),"evitar"));
        assertEquals("Abre Patrones para actualizar", WidgetsAgenda.resumen(c,dia(),"reto"));
        assertEquals("Abre Patrones para actualizar", WidgetsAgenda.resumen(c,dia(),"diario"));
        SharedPreferences p = c.getSharedPreferences(AgendaTelefono.CANAL,Context.MODE_PRIVATE);
        assertFalse(p.getAll().toString().contains("No seleccionado"));
        assertFalse(p.getAll().toString().contains("Privado"));

        resumen.put("fecha","2000-01-01");
        assertTrue(AgendaTelefono.guardar(c,datos.toString()));
        assertFalse(p.getAll().toString().contains("2 áreas activas"));
        assertEquals("Abre Patrones para actualizar", WidgetsAgenda.resumen(c,dia(),"areas"));
        resumen.put("fecha",hoy).put("reto", new String(new char[101]).replace((char)0,'a'));
        assertTrue(AgendaTelefono.guardar(c,datos.toString()));
        assertEquals("Abre Patrones para actualizar", WidgetsAgenda.resumen(c,dia(),"reto"));
        assertTrue(AgendaTelefono.guardar(c,""));
        assertTrue(p.getAll().isEmpty());
        assertEquals("", WidgetsAgenda.resumen(c,dia(),"medibles"));
    }

    @Test public void cadaDestinoSoloIncluyeElTipoDelWidget() {
        assertNull(WidgetsAgenda.seccionPatrones("metas"));
        assertNull(WidgetsAgenda.seccionPatrones("areas');alert();"));
        assertEquals("metas", WidgetsAgenda.seccionPatrones("medibles"));
        for (String id : WidgetsAgenda.TIPOS) {
            assertTrue(WidgetsAgenda.valido(id));
            assertFalse(WidgetsAgenda.nombre(id).isEmpty());
            Intent i = WidgetsAgenda.destino(c,id);
            assertNotEquals(0, i.getFlags() & Intent.FLAG_ACTIVITY_NEW_TASK);
            assertNull(i.getData());
            if ("meditacion".equals(id)) {
                assertEquals(MainActivity.class.getName(), i.getComponent().getClassName());
                assertEquals(PausaActivity.MEDITAR, i.getAction());
                assertNull(i.getExtras());
            } else if (Arrays.asList("areas","reto","medibles","evitar","diario","precision","historial","anual").contains(id)) {
                assertEquals(MainActivity.class.getName(), i.getComponent().getClassName());
                assertEquals(WidgetsAgenda.ABRIR_PATRONES, i.getAction());
                assertEquals(id, i.getStringExtra("grupoWidget"));
                assertEquals(1, i.getExtras().size());
                String seccion = "medibles".equals(id) ? "metas" : "anual".equals(id) ? "areas"
                        : "precision".equals(id) || "historial".equals(id) ? "reto" : id;
                assertEquals(seccion, WidgetsAgenda.seccionPatrones(id));
            } else if ("pausa".equals(id)) {
                assertEquals(PausaActivity.class.getName(), i.getComponent().getClassName());
                assertNull(i.getExtras());
            } else {
                assertEquals(AgendaRapidaActivity.class.getName(), i.getComponent().getClassName());
                assertEquals(id, i.getStringExtra("grupoWidget"));
                assertEquals(1, i.getExtras().size());
            }
        }
        assertFalse(WidgetsAgenda.valido(null));
        assertFalse(WidgetsAgenda.valido("otro"));
        assertEquals("agenda", WidgetsAgenda.destino(c,"otro").getStringExtra("grupoWidget"));
    }
}
