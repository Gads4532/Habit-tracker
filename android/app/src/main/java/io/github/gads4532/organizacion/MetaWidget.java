package io.github.gads4532.organizacion;

import android.content.Context;
import android.view.View;
import android.widget.RemoteViews;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.util.ArrayList;
import java.util.List;
import java.util.regex.Pattern;

/** Solo los tres campos autorizados para el inicio y la barra. Nunca motivos, fotos ni claves. */
final class MetaWidget {
    private static final Pattern CONTROL = Pattern.compile("[\\p{Cntrl}\\u2028\\u2029\\u202a-\\u202e\\u2066-\\u2069]");
    final String titulo, detalle;
    final Integer pct;

    private MetaWidget(String titulo, Integer pct, String detalle) {
        this.titulo = titulo;
        this.pct = pct;
        this.detalle = detalle;
    }

    private static String texto(Object valor, int max) {
        if (!(valor instanceof String) || ((String)valor).length() > max) return "";
        return CONTROL.matcher((String)valor).replaceAll(" ").trim();
    }

    static List<MetaWidget> leer(JSONArray datos) {
        List<MetaWidget> metas = new ArrayList<>();
        for (int i = 0; i < datos.length(); i++) {
            JSONObject m = datos.optJSONObject(i);
            if (m == null) continue;
            String titulo = texto(m.opt("titulo"),160);
            if (titulo.isEmpty()) continue;
            Object avance = m.opt("pct");
            if (avance != JSONObject.NULL && (!(avance instanceof Integer)
                    || (int)avance < 0 || (int)avance > 100)) continue;
            metas.add(new MetaWidget(titulo, avance == JSONObject.NULL ? null : (Integer)avance,
                    texto(m.opt("detalle"),80)));
        }
        return metas;
    }

    static String depurar(JSONArray originales) throws JSONException {
        JSONArray datos = new JSONArray();
        for (MetaWidget m : leer(originales)) {
            datos.put(new JSONObject().put("titulo",m.titulo).put("detalle",m.detalle)
                    .put("pct",m.pct == null ? JSONObject.NULL : m.pct));
        }
        return datos.toString();
    }

    // Mismo diseño en RemoteViews (inicio) y en el panel desplazable de la app.
    RemoteViews tarjeta(Context c) {
        RemoteViews v = new RemoteViews(c.getPackageName(),R.layout.mw_meta);
        v.setTextViewText(R.id.mw_titulo,titulo);
        v.setTextViewText(R.id.mw_porcentaje,pct == null ? "—" : pct + " %");
        v.setProgressBar(R.id.mw_progreso,100,pct == null ? 0 : pct,false);
        v.setViewVisibility(R.id.mw_progreso,pct == null ? View.GONE : View.VISIBLE);
        v.setTextViewText(R.id.mw_resumen,detalle);
        v.setViewVisibility(R.id.mw_resumen,detalle.isEmpty() ? View.GONE : View.VISIBLE);
        return v;
    }
}
