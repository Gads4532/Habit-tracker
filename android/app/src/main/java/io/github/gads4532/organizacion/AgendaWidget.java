package io.github.gads4532.organizacion;

import android.app.PendingIntent;
import android.appwidget.AppWidgetManager;
import android.appwidget.AppWidgetProvider;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.net.Uri;
import android.os.Build;
import android.view.View;
import android.widget.RemoteViews;

import java.text.SimpleDateFormat;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.Date;
import java.util.List;
import java.util.Locale;

/** Agenda de hoy. Solo lee la copia local que comparte la app con el panel del teléfono. */
public final class AgendaWidget extends AppWidgetProvider {
    @Override public void onEnabled(Context c) { AgendaTelefono.actualizar(c); }

    @Override public void onDisabled(Context c) { AgendaTelefono.actualizar(c); }

    @Override public void onUpdate(Context c, AppWidgetManager manager, int[] ids) {
        mostrar(c, manager, ids);
    }

    static void refrescar(Context c) {
        AppWidgetManager manager = AppWidgetManager.getInstance(c);
        if (manager != null) mostrar(c, manager, manager.getAppWidgetIds(new ComponentName(c, AgendaWidget.class)));
    }

    // Mantiene el orden que dio Agenda en cada grupo y conserva también las filas sin hora.
    static List<AgendaTelefono.Fila> ordenar(AgendaTelefono.Dia dia) {
        if (dia == null) return Collections.emptyList();
        List<AgendaTelefono.Fila> filas = new ArrayList<>(dia.filas);
        filas.sort(Comparator.comparingInt(AgendaWidget::grupo));
        return filas;
    }

    private static int grupo(AgendaTelefono.Fila f) {
        return f.hecha ? 2 : f.hora.isEmpty() ? 1 : 0;
    }

    // Mismos límites de agFranja en Agenda, con completadas y sin hora al final.
    private static int encabezado(AgendaTelefono.Fila f) {
        if (f.hecha) return R.string.agenda_widget_completadas;
        if (f.hora.isEmpty()) return R.string.agenda_widget_sin_hora;
        if (f.hora.compareTo("12:00") < 0) return R.string.agenda_widget_manana;
        return f.hora.compareTo("19:00") < 0 ? R.string.agenda_widget_tarde : R.string.agenda_widget_noche;
    }

    // Los widgets se repintan al cambiar de fase, no cada minuto. Usar la hora
    // de desconexión para que el aviso siga siendo correcto mientras esté fijo.
    static void avisoDesconexion(RemoteViews vista, String texto) {
        vista.setTextViewText(R.id.aw_desconexion, texto);
        vista.setViewVisibility(R.id.aw_desconexion, texto.isEmpty() ? View.GONE : View.VISIBLE);
    }

    @SuppressWarnings("deprecation") // El adaptador de servicio cubre Android 7–11 y agendas grandes.
    private static void mostrar(Context c, AppWidgetManager manager, int[] ids) {
        if (ids.length == 0 || WidgetsInicio.pausados(c,manager,ids)) return;
        AgendaTelefono.Dia dia = AgendaTelefono.hoy(c);
        List<AgendaTelefono.Fila> filas = ordenar(dia);
        int total = filas.size(), hechas = 0;
        for (AgendaTelefono.Fila f : filas) if (f.hecha) hechas++;
        PendingIntent abrir = AgendaTelefono.abrir(c);
        String fecha = new SimpleDateFormat("EEE d MMM", new Locale("es")).format(new Date());
        String desconexion = dia == null ? "" : AgendaTelefono.horaDesconexion(c,System.currentTimeMillis());
        // Con una agenda muy larga no conviene mandar todas las vistas en una transacción Binder.
        boolean directo = Build.VERSION.SDK_INT >= 31 && total <= 80;
        for (int id : ids) {
            RemoteViews w = new RemoteViews(c.getPackageName(), R.layout.agenda_widget);
            avisoDesconexion(w,desconexion);
            w.setTextViewText(R.id.aw_fecha, fecha);
            w.setOnClickPendingIntent(R.id.aw_cabecera, abrir);
            w.setOnClickPendingIntent(R.id.aw_vacia, abrir);
            w.setTextViewText(R.id.aw_progreso, c.getString(R.string.agenda_widget_progreso, hechas, total));
            w.setContentDescription(R.id.aw_progreso, c.getString(R.string.agenda_widget_cuenta, hechas, total));
            w.setTextViewText(R.id.aw_vacia, c.getString(dia == null
                    ? R.string.agenda_widget_actualizar : R.string.agenda_widget_vacia));
            w.setViewVisibility(R.id.aw_progreso, total == 0 ? View.GONE : View.VISIBLE);
            w.setViewVisibility(R.id.aw_lista, total == 0 ? View.GONE : View.VISIBLE);
            w.setViewVisibility(R.id.aw_vacia, total == 0 ? View.VISIBLE : View.GONE);
            w.setPendingIntentTemplate(R.id.aw_lista, abrir);
            if (directo) {
                RemoteViews.RemoteCollectionItems.Builder lista = new RemoteViews.RemoteCollectionItems.Builder()
                        .setHasStableIds(false).setViewTypeCount(1);
                for (int i = 0; i < total; i++) lista.addItem(i, fila(c, filas, i));
                w.setRemoteAdapter(R.id.aw_lista, lista.build());
            } else {
                Intent servicio = new Intent(c, AgendaListaService.class)
                        .setData(Uri.parse("agenda-widget://hoy/" + id));
                w.setRemoteAdapter(R.id.aw_lista, servicio);
            }
            manager.updateAppWidget(id, w);
        }
        if (!directo) manager.notifyAppWidgetViewDataChanged(ids, R.id.aw_lista);
    }

    static RemoteViews fila(Context c, List<AgendaTelefono.Fila> filas, int i) {
        AgendaTelefono.Fila f = filas.get(i);
        int grupo = grupo(f);
        int seccion = encabezado(f);
        boolean cabecera = i == 0 || seccion != encabezado(filas.get(i - 1));
        RemoteViews v = new RemoteViews(c.getPackageName(), R.layout.agenda_widget_fila);
        v.setViewVisibility(R.id.aw_grupo, cabecera ? View.VISIBLE : View.GONE);
        if (cabecera) v.setTextViewText(R.id.aw_grupo, c.getString(seccion));
        String titulo = f.hecha ? c.getString(R.string.agenda_widget_hecha, f.titulo) : f.titulo;
        String detalle = grupo == 1 ? f.tipo : f.horario() + " · " + f.tipo;
        if (f.activa()) titulo = c.getString(R.string.agenda_widget_ahora, titulo);
        v.setTextViewText(R.id.aw_titulo, titulo);
        v.setTextColor(R.id.aw_titulo, c.getColor(f.hecha ? R.color.aw_secundario : R.color.aw_texto));
        v.setTextViewText(R.id.aw_detalle, detalle);
        v.setInt(R.id.aw_marca, "setBackgroundColor", c.getColor(f.hecha ? R.color.aw_suave : color(f.tipo)));
        // La misma acción del encabezado. Los títulos y horarios nunca viajan en el Intent.
        v.setOnClickFillInIntent(R.id.aw_fila, new Intent());
        return v;
    }

    private static int color(String tipo) {
        switch (tipo.split(" · ", 2)[0]) {
            case "Hábito": case "Meta de consistencia": case "Meta": return R.color.aw_habito;
            case "Tarea": case "Tarea recurrente": case "Trabajo": return R.color.aw_tarea;
            case "Estudio": return R.color.aw_estudio;
            case "Bloque protegido": case "Prioridad": return R.color.aw_prioridad;
            case "Evento": case "Plan": case "Evento o plan": case "Sueño": return R.color.aw_evento;
            case "Rutina": case "Iniciativa": return R.color.aw_rutina;
            default: return R.color.aw_otro;
        }
    }
}
