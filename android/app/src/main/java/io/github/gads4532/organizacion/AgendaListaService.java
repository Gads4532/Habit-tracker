package io.github.gads4532.organizacion;

import android.content.Context;
import android.content.Intent;
import android.widget.RemoteViews;
import android.widget.RemoteViewsService;

import java.util.Collections;
import java.util.List;

/** El lanzador puede pedir cada fila por separado sin cargar la aplicación. */
public final class AgendaListaService extends RemoteViewsService {
    @Override public RemoteViewsFactory onGetViewFactory(Intent intent) {
        return new Lista(getApplicationContext());
    }

    private static final class Lista implements RemoteViewsFactory {
        private final Context c;
        private List<AgendaTelefono.Fila> filas = Collections.emptyList();

        Lista(Context c) { this.c = c; }

        @Override public void onCreate() { onDataSetChanged(); }
        @Override public void onDataSetChanged() {
            filas = WidgetsInicio.visibles(c) ? AgendaWidget.ordenar(AgendaTelefono.hoy(c)) : Collections.emptyList();
        }
        @Override public void onDestroy() { filas = Collections.emptyList(); }
        @Override public int getCount() { return filas.size(); }
        @Override public RemoteViews getViewAt(int i) {
            return i < 0 || i >= filas.size() ? null : AgendaWidget.fila(c, filas, i);
        }
        @Override public RemoteViews getLoadingView() { return null; }
        @Override public int getViewTypeCount() { return 1; }
        @Override public long getItemId(int i) { return i; }
        @Override public boolean hasStableIds() { return false; }
    }
}
