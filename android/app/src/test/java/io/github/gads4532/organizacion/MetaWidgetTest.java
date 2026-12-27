package io.github.gads4532.organizacion;

import android.app.Application;
import android.app.KeyguardManager;
import android.content.Context;
import android.content.Intent;
import android.view.View;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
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

import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.Locale;

import static org.junit.Assert.*;
import static org.robolectric.Shadows.shadowOf;

@RunWith(RobolectricTestRunner.class)
@Config(sdk={24,35}, qualifiers="es-w320dp-h640dp-port-mdpi")
public class MetaWidgetTest {
    private final Application app = RuntimeEnvironment.getApplication();
    private final String hoy = new SimpleDateFormat("yyyy-MM-dd",Locale.US).format(new Date());

    @Before public void preparar() {
        assertTrue(AgendaTelefono.guardar(app,""));
        shadowOf(app.getSystemService(KeyguardManager.class)).setKeyguardLocked(false);
    }

    private JSONObject copia(int cantidad) throws Exception {
        JSONArray metas = new JSONArray();
        for (int i=0; i<cantidad; i++) {
            JSONObject m = new JSONObject().put("titulo","Objetivo "+(i+1)).put("detalle","Detalle "+i)
                    .put("pct",i==1?JSONObject.NULL:i%101).put("motivo","dato reservado");
            metas.put(m);
        }
        JSONObject datos = new JSONObject().put("fecha",hoy).put("medibles","Resumen").put("metas",metas);
        return new JSONObject().put("v",1).put("panel",false)
                .put("dias",new JSONArray().put(new JSONObject().put("fecha",hoy).put("filas",new JSONArray())))
                .put("widgets",new JSONArray().put("medibles").put("agenda")).put("patrones",datos);
    }

    private String almacenado() {
        return app.getSharedPreferences(AgendaTelefono.CANAL,Context.MODE_PRIVATE).getAll().toString();
    }

    @Test public void seleccionFechaYRetiradaControlanLosDatos() throws Exception {
        JSONObject datos = copia(4);
        JSONArray lista = datos.getJSONObject("patrones").getJSONArray("metas");
        lista.put(new JSONObject().put("titulo","Indebido").put("pct",101));
        lista.put(new JSONObject().put("titulo","Indebido").put("pct","2"));
        lista.put(new JSONObject().put("titulo","Indebido").put("pct",-1));
        assertTrue(AgendaTelefono.guardar(app,datos.toString()));
        assertEquals(4,WidgetsElegidos.metas(app).size());
        assertFalse(almacenado().contains("Indebido"));
        assertFalse(almacenado().contains("dato reservado"));
        datos.getJSONObject("patrones").remove("metas");
        assertTrue(AgendaTelefono.guardar(app,datos.toString()));
        assertFalse(almacenado().contains("Objetivo"));
        assertEquals("Resumen",WidgetsAgenda.resumen(app,null,"medibles"));
        datos = copia(4);
        datos.getJSONObject("patrones").put("fecha","2000-01-01");
        assertTrue(AgendaTelefono.guardar(app,datos.toString()));
        assertTrue(WidgetsElegidos.metas(app).isEmpty());
        assertTrue(AgendaTelefono.guardar(app,copia(4).put("widgets",new JSONArray().put("metas")).toString()));
        assertFalse(almacenado().contains("Objetivo"));
        assertTrue(AgendaTelefono.guardar(app,copia(3).toString()));
        assertTrue(AgendaTelefono.guardar(app,""));
        assertFalse(almacenado().contains("Objetivo"));
    }

    @Test public void elInicioRecorreTodasLasMetasConPorcentajeYBarra() throws Exception {
        assertTrue(AgendaTelefono.guardar(app,copia(101).toString()));
        MisWidgets.Filas servicio=Robolectric.buildService(MisWidgets.Filas.class).create().get();
        RemoteViewsService.RemoteViewsFactory lista=servicio.onGetViewFactory(new Intent());
        lista.onCreate();
        assertEquals(102,lista.getCount());
        assertEquals(2,lista.getViewTypeCount());
        View primera = lista.getViewAt(0).apply(app,null);
        assertEquals("0 %",((TextView)primera.findViewById(R.id.mw_porcentaje)).getText());
        View segunda = lista.getViewAt(1).apply(app,null);
        assertEquals("—",((TextView)segunda.findViewById(R.id.mw_porcentaje)).getText());
        assertEquals(View.GONE,segunda.findViewById(R.id.mw_progreso).getVisibility());
        View meta = lista.getViewAt(100).apply(app,null);
        assertEquals("Objetivo 101",((TextView)meta.findViewById(R.id.mw_titulo)).getText());
        assertEquals("Detalle 100",((TextView)meta.findViewById(R.id.mw_resumen)).getText());
        assertEquals("100 %",((TextView)meta.findViewById(R.id.mw_porcentaje)).getText());
        assertEquals(100,((ProgressBar)meta.findViewById(R.id.mw_progreso)).getProgress());
        assertEquals("Agenda",((TextView)lista.getViewAt(101).apply(app,null).findViewById(R.id.mw_titulo)).getText());
        JSONObject retirado = copia(1);
        retirado.getJSONObject("patrones").remove("metas");
        assertTrue(AgendaTelefono.guardar(app,retirado.toString()));
        assertNull(lista.getViewAt(100));
        assertEquals("Resumen",((TextView)lista.getViewAt(0).apply(app,null).findViewById(R.id.mw_resumen)).getText());
        assertTrue(AgendaTelefono.guardar(app,""));
        assertEquals(0,lista.getCount());
        lista.onDestroy();
    }

    @Test public void laBarraYPantallaRecorrenTodasLasPaginasSinDesbordar() throws Exception {
        assertTrue(AgendaTelefono.guardar(app,copia(14).toString()));
        for (boolean editar : new boolean[]{false,true}) {
            TarjetasWidgets tarjetas = new TarjetasWidgets(app,280,editar?0:250,editar);
            tarjetas.measure(View.MeasureSpec.makeMeasureSpec(280,View.MeasureSpec.EXACTLY),
                    View.MeasureSpec.makeMeasureSpec(600,View.MeasureSpec.AT_MOST));
            if (!editar) assertTrue(tarjetas.getMeasuredHeight()<=250);
            LinearLayout filas = (LinearLayout)tarjetas.getChildAt(0);
            LinearLayout grupo = (LinearLayout)filas.getChildAt(0);
            for (int i : new int[]{1,7,13}) {
                assertEquals("Objetivo "+i,((TextView)grupo.findViewById(R.id.mw_titulo)).getText());
                LinearLayout nav = (LinearLayout)grupo.getChildAt(grupo.getChildCount()-1);
                if (i<13) assertTrue(nav.getChildAt(2).performClick());
                else {
                    assertFalse(nav.getChildAt(2).isEnabled());
                    assertTrue(nav.getChildAt(0).performClick());
                }
            }
            assertEquals("Objetivo 7",((TextView)grupo.findViewById(R.id.mw_titulo)).getText());
            grupo.getChildAt(0).performClick();
            assertEquals("medibles",shadowOf(app).getNextStartedActivity().getStringExtra("grupoWidget"));
            tarjetas.parar();
        }
    }
}
