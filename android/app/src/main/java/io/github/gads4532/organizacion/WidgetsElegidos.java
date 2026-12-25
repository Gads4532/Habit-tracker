package io.github.gads4532.organizacion;

import android.content.Context;
import android.content.SharedPreferences;

import org.json.JSONArray;
import org.json.JSONException;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

/** El orden de selección coincide con el de las tarjetas. Forma parte de la misma copia que Agenda. */
final class WidgetsElegidos {
    private static final String CLAVE = "widgets";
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

    static void escribir(SharedPreferences.Editor editor, JSONArray tipos) throws JSONException {
        if (tipos != null) editor.putString(CLAVE,new JSONArray(validar(tipos)).toString());
    }

    static List<String> leer(Context c) {
        String json = c.getSharedPreferences(AgendaTelefono.CANAL,Context.MODE_PRIVATE).getString(CLAVE,"[]");
        try { return validar(new JSONArray(json)); }
        catch (JSONException e) { return Collections.emptyList(); }
    }
}
