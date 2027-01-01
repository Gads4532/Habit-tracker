package io.github.gads4532.organizacion;

import android.app.Application;
import android.appwidget.AppWidgetManager;
import android.content.ComponentName;
import android.content.Intent;
import android.view.View;
import android.widget.RemoteViewsService;
import android.widget.TextView;

import org.json.JSONArray;
import org.json.JSONObject;
import org.junit.Before;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.Robolectric;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.annotation.Config;
import org.robolectric.shadows.ShadowAppWidgetManager;

import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.Locale;

import static org.junit.Assert.*;
import static org.robolectric.Shadows.shadowOf;

@RunWith(RobolectricTestRunner.class)
@Config(sdk = {24,35})
public class MisWidgetsTest {
    private Application app;
    private ShadowAppWidgetManager gestor;

    @Before public void preparar() {
        app = RuntimeEnvironment.getApplication();
        gestor = shadowOf(AppWidgetManager.getInstance(app));
        assertTrue(AgendaTelefono.guardar(app, ""));
    }

    private void guardar(String... tipos) throws Exception {
        String fecha = new SimpleDateFormat("yyyy-MM-dd", Locale.US).format(new Date());
        JSONObject tarea = new JSONObject().put("titulo","Preparar informe").put("tipo","Tarea")
                .put("hora","").put("min",15).put("hecha",false);
        JSONObject dia = new JSONObject().put("fecha",fecha).put("filas",new JSONArray().put(tarea));
        JSONObject datos = new JSONObject().put("v",1).put("panel",false)
                .put("dias",new JSONArray().put(dia)).put("widgets",new JSONArray(tipos));
        assertTrue(AgendaTelefono.guardar(app, datos.toString()));
    }

    @Test public void pausaReemplazaTodasLasVistasHastaReactivarSinPerderLaSeleccion() throws Exception {
        guardar("tareas","sueno");
        int uno = gestor.createWidget(MisWidgets.class,R.layout.mw_lista);
        int dos = gestor.createWidget(AgendaWidget.class,R.layout.agenda_widget);
        int tres = gestor.createWidget(PausaWidget.class,R.layout.pausa_widget_lista);
        assertEquals(3,new JSONObject(InicioTelefono.estado(app)).getInt("widgetsColocados"));
        WidgetsInicio.desactivar(app);
        guardar("tareas","sueno");
        for (int id : new int[]{uno,dos,tres}) {
            View oculta = gestor.getViewFor(id);
            assertNotNull(oculta.findViewById(R.id.mw_pausado));
            assertNull(oculta.findViewById(R.id.mw_lista));
            assertNull(oculta.findViewById(R.id.aw_lista));
            assertNull(oculta.findViewById(R.id.pausa_widget_apps));
        }
        gestor.getViewFor(uno).findViewById(R.id.mw_pausado).performClick();
        assertTrue(shadowOf(app).getNextStartedActivity().getBooleanExtra("elegirWidgets",false));
        assertEquals(WidgetsInicio.SIN_BARRA,WidgetsInicio.reactivar(app));
        assertEquals(java.util.Arrays.asList("tareas","sueno"),WidgetsElegidos.leer(app));
        assertNotNull(gestor.getViewFor(uno).findViewById(R.id.mw_lista));
        assertNotNull(gestor.getViewFor(dos).findViewById(R.id.aw_lista));
        assertNotNull(gestor.getViewFor(tres).findViewById(R.id.pausa_widget_apps));
    }

    @Test public void seleccionActualizaTodasLasCopiasYSaleSinMostrarContenido() throws Exception {
        assertFalse(MisWidgets.activo(app));
        int uno = gestor.createWidget(MisWidgets.class,R.layout.mw_lista);
        int dos = gestor.createWidget(MisWidgets.class,R.layout.mw_lista);
        assertTrue(MisWidgets.activo(app));
        View vacio = gestor.getViewFor(uno).findViewById(R.id.mw_elegir);
        assertEquals(View.VISIBLE,vacio.getVisibility());
        vacio.performClick();
        assertEquals(AbrirAgendaActivity.ABRIR,shadowOf(app).getNextStartedActivity().getAction());
        guardar("tareas","sueno");
        for (int id : new int[]{uno,dos}) {
            View v = gestor.getViewFor(id);
            assertEquals(View.VISIBLE,v.findViewById(R.id.mw_lista).getVisibility());
            assertEquals(View.GONE,v.findViewById(R.id.mw_elegir).getVisibility());
            v.findViewById(R.id.mw_cabecera).performClick();
            Intent editar = shadowOf(app).getNextStartedActivity();
            assertEquals(new ComponentName(app, MainActivity.class),editar.getComponent());
            assertEquals(AbrirAgendaActivity.ABRIR,editar.getAction());
            assertTrue(editar.getBooleanExtra("elegirWidgets",false));
        }
        assertTrue(AgendaTelefono.guardar(app,""));
        for (int id : new int[]{uno,dos})
            assertEquals(View.GONE,gestor.getViewFor(id).findViewById(R.id.mw_lista).getVisibility());
    }

    @Test public void rechazaTiposDesconocidosYAlSalirRevocaLaSeleccion() throws Exception {
        guardar("agenda","sueno");
        String token = WidgetsExternos.sesion(app);
        assertFalse(token.isEmpty());
        String d = new SimpleDateFormat("yyyy-MM-dd", Locale.US).format(new Date());
        String mal = "{'v':1,'panel':false,'dias':[{'fecha':'"+d+"','filas':[]}],'widgets':['otro']}";
        assertFalse(AgendaTelefono.guardar(app,mal));
        assertFalse(AgendaTelefono.guardar(app,mal.replace("'otro'","'agenda','agenda'")));
        assertEquals(java.util.Arrays.asList("agenda","sueno"),WidgetsElegidos.leer(app));
        assertTrue(AgendaTelefono.guardar(app,""));
        assertTrue(WidgetsExternos.sesion(app).isEmpty());
        assertTrue(WidgetsElegidos.leer(app).isEmpty());
        guardar("meditacion");
        assertNotEquals(token,WidgetsExternos.sesion(app));
    }

    @Test public void cadaActividadElegidaTieneSuPropiaFila() throws Exception {
        String d = new SimpleDateFormat("yyyy-MM-dd", Locale.US).format(new Date());
        String fila = "{'tipo':'Tarea','hora':'11:30','min':15,'hecha':false,'elegida':true,'titulo':";
        String json = "{'v':1,'panel':false,'dias':[{'fecha':'"+d+"','filas':["+
                fila+"'Leer'},"+fila+"'Correr'}]}],'widgets':['elegidas']}";
        assertTrue(AgendaTelefono.guardar(app,json));
        MisWidgets.Filas servicio = Robolectric.buildService(MisWidgets.Filas.class).create().get();
        RemoteViewsService.RemoteViewsFactory lista = servicio.onGetViewFactory(new Intent());
        lista.onCreate();
        assertEquals(2,lista.getCount());
        View segunda = lista.getViewAt(1).apply(app,null);
        assertEquals("11:30 AM · Correr",((TextView)segunda.findViewById(R.id.mw_resumen)).getText());
        lista.onDestroy();
    }

    @Test public void servicioConservaOrdenYSoloPresentaLoElegido() throws Exception {
        guardar("meditacion","tareas","habitos");
        MisWidgets.Filas servicio = Robolectric.buildService(MisWidgets.Filas.class).create().get();
        RemoteViewsService.RemoteViewsFactory lista = servicio.onGetViewFactory(new Intent());
        lista.onCreate();
        assertEquals(3,lista.getCount());
        assertNull(lista.getViewAt(-1));
        assertNull(lista.getViewAt(3));
        View meditacion = lista.getViewAt(0).apply(app,null);
        assertEquals("Meditación",((TextView)meditacion.findViewById(R.id.mw_titulo)).getText().toString());
        View tarea = lista.getViewAt(1).apply(app,null);
        assertTrue(((TextView)tarea.findViewById(R.id.mw_resumen)).getText().toString().contains("Preparar informe"));
        guardar("habitos");
        lista.onDataSetChanged();
        assertEquals(1,lista.getCount());
        assertNull(lista.getViewAt(1));
        assertTrue(AgendaTelefono.guardar(app,""));
        lista.onDataSetChanged();
        assertEquals(0,lista.getCount());
        lista.onDestroy();
    }

    private void tocar(String tipo) throws Exception {
        MisWidgets.plantilla(app).send(app,0,new Intent().putExtra("tipoWidget",tipo));
        Intent entrada = shadowOf(app).getNextStartedActivity();
        assertEquals(new ComponentName(app,MisWidgets.Abrir.class),entrada.getComponent());
        assertTrue(Robolectric.buildActivity(MisWidgets.Abrir.class,entrada).create().get().isFinishing());
    }

    @Test public void toqueDeFilaValidaSeleccionAntesDeAbrir() throws Exception {
        guardar("meditacion","tareas");
        tocar("meditacion");
        assertEquals(PausaActivity.MEDITAR,shadowOf(app).getNextStartedActivity().getAction());
        tocar("tareas");
        Intent agenda = shadowOf(app).getNextStartedActivity();
        assertEquals(new ComponentName(app,AgendaRapidaActivity.class),agenda.getComponent());
        assertEquals("tareas",agenda.getStringExtra("grupoWidget"));
        guardar("pausa");
        tocar("meditacion");
        assertNull(shadowOf(app).getNextStartedActivity());
        tocar("otro");
        assertNull(shadowOf(app).getNextStartedActivity());
        tocar("pausa");
        assertEquals(new ComponentName(app,PausaActivity.class),shadowOf(app).getNextStartedActivity().getComponent());
    }

    @Test public void lasOchoTarjetasDePatronesConvivenConLasAnteriores() throws Exception {
        String fecha = new SimpleDateFormat("yyyy-MM-dd", Locale.US).format(new Date());
        JSONObject resumen = new JSONObject().put("fecha",fecha);
        String[] nuevas = {"areas","reto","medibles","evitar","diario","precision","historial","anual"};
        for (String id : nuevas) resumen.put(id, "Resumen " + id);
        JSONObject datos = new JSONObject().put("v",1).put("panel",false)
                .put("dias",new JSONArray().put(new JSONObject().put("fecha",fecha).put("filas",new JSONArray())))
                .put("widgets",new JSONArray(WidgetsAgenda.TIPOS)).put("patrones",resumen);
        assertTrue(AgendaTelefono.guardar(app,datos.toString()));
        MisWidgets.Filas servicio = Robolectric.buildService(MisWidgets.Filas.class).create().get();
        RemoteViewsService.RemoteViewsFactory lista = servicio.onGetViewFactory(new Intent());
        lista.onCreate();
        assertEquals(17, lista.getCount());
        for (String id : nuevas) {
            int posicion = WidgetsElegidos.leer(app).indexOf(id);
            View tarjeta = lista.getViewAt(posicion).apply(app,null);
            assertEquals("Resumen " + id,((TextView)tarjeta.findViewById(R.id.mw_resumen)).getText());
            tocar(id);
            Intent destino = shadowOf(app).getNextStartedActivity();
            assertEquals(new ComponentName(app,MainActivity.class),destino.getComponent());
            assertEquals(WidgetsAgenda.ABRIR_PATRONES,destino.getAction());
            assertEquals(id,destino.getStringExtra("grupoWidget"));
        }
        assertTrue(AgendaTelefono.guardar(app,""));
        lista.onDataSetChanged();
        assertEquals(0,lista.getCount());
        tocar("anual");
        assertNull(shadowOf(app).getNextStartedActivity());
        lista.onDestroy();
    }
}
