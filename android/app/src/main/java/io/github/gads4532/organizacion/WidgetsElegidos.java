package io.github.gads4532.organizacion;

import android.content.Context;
import android.content.SharedPreferences;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.text.SimpleDateFormat;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Date;
import java.util.List;
import java.util.Locale;

/** El orden de selección coincide con el de las tarjetas. Forma parte de la misma copia que Agenda. */
final class WidgetsElegidos {
    private static final String CLAVE = "widgets";
    private static final String PATRONES = "patrones.";
    private static final String METAS = PATRONES + "metas.";
    private WidgetsElegidos() {}

    private static List<String> validar(JSONArray tipos) throws JSONException {
        if (tipos == null) return Collections.emptyList();
        if (tipos.length() > WidgetsAgenda.TIPOS.length) throw new JSONException("Demasiados widgets");
        List<String> elegidos = new ArrayList<>();
        for (int i=0; i<tipos.length(); i++) {
            String tipo = tipos.getString(i);
            if (!WidgetsAgenda.valido(tipo) || elegidos.contains(tipo)) throw new JSONException("Widget no válido");
            elegidos.add(tipo);
        }
        return elegidos;
    }

    private static String hoy() {
        return new SimpleDateFormat("yyyy-MM-dd", Locale.US).format(new Date());
    }

    static void escribir(SharedPreferences.Editor editor, JSONArray tipos, JSONObject patrones) throws JSONException {
        if (tipos == null) return;
        List<String> elegidos = validar(tipos);
        editor.putString(CLAVE,new JSONArray(elegidos).toString());

        // Se reemplaza la copia completa al cambiar de perfil, desmarcar una tarjeta o salir.
        // El título y el detalle se envían solo al autorizar las tarjetas individuales.
        // El resumen anterior sigue disponible si no se autorizan o no hay metas.
        String fecha = hoy();
        if (patrones == null || !fecha.equals(patrones.opt("fecha"))) return;
        JSONArray metas = patrones.optJSONArray("metas");
        if (elegidos.contains("medibles") && metas != null && metas.length() > 0) {
            editor.putString(METAS + fecha,MetaWidget.depurar(metas));
        }
        for (String tipo : elegidos) {
            if (WidgetsAgenda.seccionPatrones(tipo) == null) continue;
            Object valor = patrones.opt(tipo);
            if (!(valor instanceof String) || ((String)valor).length() > 100) continue;
            String texto = ((String)valor).replaceAll("[\\p{Cntrl}\\u2028\\u2029]", " ").trim();
            if (!texto.isEmpty()) editor.putString(PATRONES + fecha + "." + tipo, texto);
        }
    }

    static List<MetaWidget> metas(Context c) {
        SharedPreferences p = c.getSharedPreferences(AgendaTelefono.CANAL,Context.MODE_PRIVATE);
        if (!p.contains("panel") || !leer(c).contains("medibles")) return Collections.emptyList();
        String datos = p.getString(METAS + hoy(),null);
        if (datos == null) return Collections.emptyList();
        try { return MetaWidget.leer(new JSONArray(datos)); }
        catch (JSONException e) { return Collections.emptyList(); }
    }

    static String resumenPatrones(Context c, String tipo) {
        SharedPreferences p = c.getSharedPreferences(AgendaTelefono.CANAL,Context.MODE_PRIVATE);
        // La presencia de «panel» señala una sesión, incluso con el aviso permanente apagado.
        if (!p.contains("panel")) return "";
        return p.getString(PATRONES + hoy() + "." + tipo, "Abre Patrones para actualizar");
    }

    static List<String> leer(Context c) {
        String json = c.getSharedPreferences(AgendaTelefono.CANAL,Context.MODE_PRIVATE).getString(CLAVE,"[]");
        try { return validar(new JSONArray(json)); }
        catch (JSONException e) { return Collections.emptyList(); }
    }
}
