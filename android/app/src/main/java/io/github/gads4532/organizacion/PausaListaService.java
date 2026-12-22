package io.github.gads4532.organizacion;

import android.content.Intent;
import android.widget.RemoteViews;
import android.widget.RemoteViewsService;

import java.util.Collections;
import java.util.List;

/** El lanzador solicita las filas a medida que se desplaza por la lista. */
public final class PausaListaService extends RemoteViewsService {
    @Override public RemoteViewsFactory onGetViewFactory(Intent intent) {
        return new RemoteViewsFactory() {
            private List<PausaWidget.Fila> filas = Collections.emptyList();
            @Override public void onCreate() { onDataSetChanged(); }
            @Override public void onDataSetChanged() { filas = PausaWidget.filas(getApplicationContext()); }
            @Override public void onDestroy() { filas = Collections.emptyList(); }
            @Override public int getCount() { return filas.size(); }
            @Override public RemoteViews getViewAt(int i) {
                if (i < 0 || i >= filas.size()) return null;
                return PausaWidget.fila(getApplicationContext(), filas.get(i));
            }
            @Override public RemoteViews getLoadingView() { return null; }
            @Override public int getViewTypeCount() { return 1; }
            @Override public long getItemId(int i) { return i; }
            @Override public boolean hasStableIds() { return false; }
        };
    }
}
