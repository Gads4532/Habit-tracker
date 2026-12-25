package io.github.gads4532.organizacion;

import android.app.PendingIntent;
import android.appwidget.AppWidgetManager;
import android.appwidget.AppWidgetProvider;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.pm.ActivityInfo;
import android.content.pm.PackageManager;
import android.content.pm.ResolveInfo;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.Rect;
import android.graphics.drawable.Drawable;
import android.net.Uri;
import android.os.Build;
import android.view.View;
import android.widget.RemoteViews;

import java.text.Collator;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;

/** Accesos de inicio. Ni la plantilla ni sus filas lanzan la aplicación elegida. */
public final class PausaWidget extends AppWidgetProvider {
    @Override public void onReceive(Context c, Intent intent) {
        String accion = intent.getAction();
        if (Intent.ACTION_PACKAGE_FULLY_REMOVED.equals(accion) || Intent.ACTION_PACKAGE_REMOVED.equals(accion)
                || Intent.ACTION_PACKAGE_ADDED.equals(accion) || Intent.ACTION_PACKAGE_CHANGED.equals(accion)) {
            Uri datos = intent.getData();
            if (datos != null && PausaConfig.seleccion(c).contains(datos.getSchemeSpecificPart())) actualizar(c);
            return;
        }
        super.onReceive(c, intent);
    }

    @Override public void onUpdate(Context c, AppWidgetManager gestor, int[] ids) {
        mostrar(c, gestor, ids);
    }

    static void actualizar(Context c) {
        AppWidgetManager gestor = AppWidgetManager.getInstance(c);
        if (gestor != null) mostrar(c, gestor, gestor.getAppWidgetIds(new ComponentName(c, PausaWidget.class)));
    }

    static final class Fila {
        final ActivityInfo app;
        final String nombre;

        Fila(ActivityInfo app, PackageManager pm) {
            this.app = app;
            CharSequence etiqueta = app.loadLabel(pm);
            String texto = etiqueta == null ? "" : etiqueta.toString().trim();
            nombre = texto.isEmpty() ? app.packageName : texto;
        }
    }

    static List<Fila> filas(Context c) {
        List<Fila> lista = new ArrayList<>();
        if (!WidgetsInicio.visibles(c)) return lista;
        Set<String> elegidas = PausaConfig.seleccion(c);
        if (elegidas.isEmpty()) return lista;
        // Una sola consulta para toda la lista. El mismo paquete puede tener varios iconos.
        Set<String> reservadas = PausaConfig.reservadas(c);
        PackageManager pm = c.getPackageManager();
        for (ResolveInfo r : pm.queryIntentActivities(PausaConfig.lanzables(), 0)) {
            ActivityInfo a = r.activityInfo;
            if (PausaConfig.admite(a, reservadas) && elegidas.remove(a.packageName))
                lista.add(new Fila(a, pm));
        }
        Collator orden = Collator.getInstance();
        lista.sort((a, b) -> orden.compare(a.nombre, b.nombre));
        return lista;
    }

    static PendingIntent plantilla(Context c) {
        // Android añade la URI de la fila al tocarla. El componente y la acción están
        // fijados y Pausa vuelve a validar la selección antes de permitir continuar.
        Intent pausa = PausaAccesos.pausa(c, null).setPackage(c.getPackageName());
        int flags = Build.VERSION.SDK_INT >= 31 ? PendingIntent.FLAG_MUTABLE : 0;
        return PendingIntent.getActivity(c, 2451, pausa, flags);
    }

    @SuppressWarnings("deprecation") // RemoteViewsService para Android 7–11 o listas de gran tamaño.
    private static void mostrar(Context c, AppWidgetManager gestor, int[] ids) {
        if (ids.length == 0 || WidgetsInicio.pausados(c,gestor,ids)) return;
        List<Fila> apps = filas(c);
        Intent editar = new Intent(c, PausaActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK
                | Intent.FLAG_ACTIVITY_SINGLE_TOP | Intent.FLAG_ACTIVITY_CLEAR_TOP);
        PendingIntent ajustes = PendingIntent.getActivity(c, 2450, editar, PendingIntent.FLAG_IMMUTABLE);
        // Los iconos pequeños y el límite acotan el tamaño de la transacción de Android.
        boolean directo = Build.VERSION.SDK_INT >= 31 && apps.size() <= 24;
        for (int id : ids) {
            RemoteViews vista = new RemoteViews(c.getPackageName(), R.layout.pausa_widget_lista);
            vista.setOnClickPendingIntent(R.id.pausa_widget_cabecera, ajustes);
            vista.setOnClickPendingIntent(R.id.pausa_widget_vacio, ajustes);
            vista.setViewVisibility(R.id.pausa_widget_vacio, apps.isEmpty() ? View.VISIBLE : View.GONE);
            vista.setViewVisibility(R.id.pausa_widget_apps, apps.isEmpty() ? View.GONE : View.VISIBLE);
            vista.setPendingIntentTemplate(R.id.pausa_widget_apps, plantilla(c));
            if (directo) {
                RemoteViews.RemoteCollectionItems.Builder datos = new RemoteViews.RemoteCollectionItems.Builder()
                        .setHasStableIds(false).setViewTypeCount(1);
                for (int i = 0; i < apps.size(); i++) datos.addItem(i, fila(c, apps.get(i)));
                vista.setRemoteAdapter(R.id.pausa_widget_apps, datos.build());
            } else {
                Intent servicio = new Intent(c, PausaListaService.class)
                        .setData(Uri.parse("pausa-widget://inicio/" + id));
                vista.setRemoteAdapter(R.id.pausa_widget_apps, servicio);
            }
            gestor.updateAppWidget(id, vista);
        }
        if (!directo) gestor.notifyAppWidgetViewDataChanged(ids, R.id.pausa_widget_apps);
    }

    static RemoteViews fila(Context c, Fila f) {
        RemoteViews fila = new RemoteViews(c.getPackageName(), R.layout.pausa_widget_fila);
        fila.setTextViewText(R.id.pausa_widget_app, f.nombre);
        fila.setContentDescription(R.id.pausa_widget_fila, c.getString(R.string.pausa_widget_abrir, f.nombre));
        Drawable icono = f.app.loadIcon(c.getPackageManager());
        if (icono != null) {
            Bitmap mini = Bitmap.createBitmap(64, 64, Bitmap.Config.ARGB_8888);
            Rect original = icono.copyBounds();
            icono.setBounds(0, 0, 64, 64);
            icono.draw(new Canvas(mini));
            icono.setBounds(original);
            fila.setImageViewBitmap(R.id.pausa_widget_icono, mini);
        } else {
            fila.setImageViewResource(R.id.pausa_widget_icono, R.drawable.pausa_perfil);
        }
        Intent dato = new Intent().setData(Uri.fromParts("package", f.app.packageName, null));
        fila.setOnClickFillInIntent(R.id.pausa_widget_fila, dato);
        return fila;
    }
}
