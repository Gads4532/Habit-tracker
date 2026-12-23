package io.github.gads4532.organizacion;

import android.app.PendingIntent;
import android.appwidget.AppWidgetManager;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.widget.RemoteViews;

/** Pausa la presentación en el teléfono, sin tocar la selección ni las alarmas de Agenda. */
final class WidgetsInicio {
    private WidgetsInicio() {}
    private static final String VISIBLE = "inicioVisible";
    private static final String MODO_ANTERIOR = "barraAntesDePausar";
    private static final String INICIO_ANTERIOR = "inicioAntesDePausar";
    static final int SIN_BARRA = 0, TEMPORAL = 1, CONTINUA = 2;

    static boolean visibles(Context c) {
        return AgendaFlotante.preferencias(c).getBoolean(VISIBLE,true);
    }

    static void mostrar(Context c, boolean visible) {
        AgendaFlotante.preferencias(c).edit().putBoolean(VISIBLE,visible).apply();
        // Reemplazar también las listas que el lanzador ya tiene en memoria.
        AgendaTelefono.actualizar(c);
        PausaWidget.actualizar(c);
    }

    static void desactivar(Context c) {
        SharedPreferences p = AgendaFlotante.preferencias(c);
        if (!p.contains(MODO_ANTERIOR) || visibles(c)) {
            int modo = AgendaFlotante.continua(c) ? CONTINUA : AgendaFlotante.activo() ? TEMPORAL : SIN_BARRA;
            p.edit().putInt(MODO_ANTERIOR,modo).putBoolean(INICIO_ANTERIOR,visibles(c)).apply();
        }
        AgendaFlotante.apagar(c);
        mostrar(c,false);
    }

    // Devuelve el modo para volver a pedir confirmación antes de mostrar sobre otras apps.
    static int reactivar(Context c) {
        SharedPreferences p = AgendaFlotante.preferencias(c);
        int modo = p.getInt(MODO_ANTERIOR,SIN_BARRA);
        boolean visible = p.getBoolean(INICIO_ANTERIOR,true);
        olvidarModo(c);
        mostrar(c,visible);
        return modo;
    }

    static void olvidarModo(Context c) {
        AgendaFlotante.preferencias(c).edit().remove(MODO_ANTERIOR).remove(INICIO_ANTERIOR).apply();
    }

    static PendingIntent ajustes(Context c) {
        Intent abrir = new Intent(c, MainActivity.class).setAction(AbrirAgendaActivity.ABRIR)
                .putExtra("elegirWidgets",true)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP | Intent.FLAG_ACTIVITY_SINGLE_TOP);
        return PendingIntent.getActivity(c,2490,abrir,PendingIntent.FLAG_IMMUTABLE);
    }

    // Solo el lanzador puede retirar el espacio reservado en inicio.
    static boolean pausados(Context c, AppWidgetManager gestor, int[] ids) {
        if (visibles(c)) return false;
        RemoteViews v = new RemoteViews(c.getPackageName(),R.layout.mw_pausado);
        v.setOnClickPendingIntent(R.id.mw_pausado,ajustes(c));
        gestor.updateAppWidget(ids,v);
        return true;
    }
}
