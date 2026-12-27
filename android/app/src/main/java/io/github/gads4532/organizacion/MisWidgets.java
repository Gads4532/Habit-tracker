package io.github.gads4532.organizacion;

import android.app.Activity;
import android.app.PendingIntent;
import android.appwidget.AppWidgetManager;
import android.appwidget.AppWidgetProvider;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.view.View;
import android.widget.RemoteViews;
import android.widget.RemoteViewsService;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

/** Un widget desplazable con los apartados elegidos, en el mismo orden que en el teléfono. */
public final class MisWidgets extends AppWidgetProvider {
    private static final String TIPO = "tipoWidget";

    @Override public void onEnabled(Context c) { AgendaTelefono.actualizar(c); }

    @Override public void onDisabled(Context c) { AgendaTelefono.actualizar(c); }

    @Override public void onUpdate(Context c, AppWidgetManager manager, int[] ids) {
        mostrar(c, manager, ids);
    }

    static boolean activo(Context c) {
        AppWidgetManager manager = AppWidgetManager.getInstance(c);
        return manager != null && manager.getAppWidgetIds(new ComponentName(c, MisWidgets.class)).length > 0;
    }

    static void refrescar(Context c) {
        AppWidgetManager manager = AppWidgetManager.getInstance(c);
        if (manager != null) mostrar(c, manager, manager.getAppWidgetIds(new ComponentName(c, MisWidgets.class)));
    }

    // El componente de destino de la plantilla es fijo. Cada fila aporta solo su tipo.
    static PendingIntent plantilla(Context c) {
        Intent abrir = new Intent(c, Abrir.class).setPackage(c.getPackageName()).setAction(Intent.ACTION_VIEW);
        int flags = Build.VERSION.SDK_INT >= 31 ? PendingIntent.FLAG_MUTABLE : 0;
        return PendingIntent.getActivity(c, 2491, abrir, flags);
    }

    public static final class Abrir extends Activity {
        @Override protected void onCreate(Bundle estado) {
            super.onCreate(estado);
            String tipo = getIntent().getStringExtra(TIPO);
            if (WidgetsAgenda.valido(tipo) && WidgetsElegidos.leer(this).contains(tipo))
                startActivity(WidgetsAgenda.destino(this, tipo));
            finish();
        }
    }

    @SuppressWarnings("deprecation") // Android 7–11 carga las filas a través del servicio.
    private static void mostrar(Context c, AppWidgetManager manager, int[] ids) {
        if (ids.length == 0 || WidgetsInicio.pausados(c,manager,ids)) return;
        PendingIntent editar = WidgetsInicio.ajustes(c);
        List<String> tipos = WidgetsElegidos.leer(c);
        String desconexion = tipos.isEmpty() || AgendaTelefono.hoy(c) == null ? ""
                : AgendaTelefono.horaDesconexion(c,System.currentTimeMillis());
        List<Fila> filas = Build.VERSION.SDK_INT >= 31 ? filas(c, tipos) : Collections.emptyList();
        boolean directo = Build.VERSION.SDK_INT >= 31 && filas.size() <= 80;
        for (int id : ids) {
            RemoteViews v = new RemoteViews(c.getPackageName(), R.layout.mw_lista);
            AgendaWidget.avisoDesconexion(v,desconexion);
            v.setOnClickPendingIntent(R.id.mw_cabecera, editar);
            v.setOnClickPendingIntent(R.id.mw_elegir, editar);
            v.setViewVisibility(R.id.mw_elegir, tipos.isEmpty() ? View.VISIBLE : View.GONE);
            v.setViewVisibility(R.id.mw_lista, tipos.isEmpty() ? View.GONE : View.VISIBLE);
            v.setPendingIntentTemplate(R.id.mw_lista, plantilla(c));
            if (directo) {
                RemoteViews.RemoteCollectionItems.Builder lista = new RemoteViews.RemoteCollectionItems.Builder()
                        .setHasStableIds(false).setViewTypeCount(2);
                for (int i = 0; i < filas.size(); i++) lista.addItem(i, filas.get(i).vista(c));
                v.setRemoteAdapter(R.id.mw_lista, lista.build());
            } else {
                Intent servicio = new Intent(c, Filas.class).setData(Uri.parse("mis-widgets://inicio/" + id));
                v.setRemoteAdapter(R.id.mw_lista, servicio);
            }
            manager.updateAppWidget(id, v);
        }
        if (!directo) manager.notifyAppWidgetViewDataChanged(ids, R.id.mw_lista);
    }

    // El servicio de listas largas construye las vistas según el launcher las solicita.
    private interface Fila { RemoteViews vista(Context c); }

    private static RemoteViews destino(RemoteViews v,String tipo) {
        v.setOnClickFillInIntent(R.id.mw_fila, new Intent().putExtra(TIPO, tipo));
        return v;
    }

    private static List<Fila> filas(Context c, List<String> tipos) {
        if (tipos.isEmpty() || !WidgetsInicio.visibles(c)) return Collections.emptyList();
        AgendaTelefono.Dia dia = AgendaTelefono.hoy(c);
        List<Fila> filas = new ArrayList<>();
        for (String tipo : tipos) {
            if ("medibles".equals(tipo)) {
                List<MetaWidget> metas = WidgetsElegidos.metas(c);
                for (MetaWidget meta : metas) filas.add(ctx -> destino(meta.tarjeta(ctx), tipo));
                if (!metas.isEmpty()) continue;
            }
            for (String detalle : WidgetsAgenda.tarjetas(c,dia,tipo)) {
                filas.add(ctx -> {
                    RemoteViews v = new RemoteViews(ctx.getPackageName(), R.layout.mw_fila);
                    v.setTextViewText(R.id.mw_titulo, WidgetsAgenda.nombre(tipo));
                    v.setTextViewText(R.id.mw_resumen, detalle);
                    return destino(v, tipo);
                });
            }
        }
        return filas;
    }

    public static final class Filas extends RemoteViewsService {
        @Override public RemoteViewsFactory onGetViewFactory(Intent intent) {
            return new RemoteViewsFactory() {
                private List<Fila> vistas = Collections.emptyList();
                private long revision;
                @Override public void onCreate() { onDataSetChanged(); }
                @Override public void onDataSetChanged() {
                    revision = AgendaTelefono.revision;
                    vistas = filas(Filas.this, WidgetsElegidos.leer(Filas.this));
                }
                @Override public void onDestroy() { vistas = Collections.emptyList(); }
                @Override public int getCount() {
                    // Si se retira el permiso no servir los datos anteriores mientras Android
                    // procesa notifyAppWidgetViewDataChanged o pasa al adaptador directo.
                    if (revision != AgendaTelefono.revision) onDataSetChanged();
                    return vistas.size();
                }
                @Override public RemoteViews getViewAt(int i) {
                    return i < 0 || i >= getCount() ? null : vistas.get(i).vista(Filas.this);
                }
                @Override public RemoteViews getLoadingView() { return null; }
                @Override public int getViewTypeCount() { return 2; }
                @Override public long getItemId(int i) { return i; }
                @Override public boolean hasStableIds() { return false; }
            };
        }
    }
}
