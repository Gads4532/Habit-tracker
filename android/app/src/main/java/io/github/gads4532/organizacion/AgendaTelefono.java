package io.github.gads4532.organizacion;

import android.app.AlarmManager;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.appwidget.AppWidgetManager;
import android.content.BroadcastReceiver;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.os.Build;

import androidx.core.app.NotificationCompat;
import androidx.core.app.NotificationManagerCompat;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.text.SimpleDateFormat;
import java.util.ArrayList;
import java.util.Calendar;
import java.util.Collections;
import java.util.List;
import java.util.Locale;
import java.util.TimeZone;
import java.util.regex.Pattern;

/** El widget y el panel de Android comparten una copia local de la agenda, sin notas ni credenciales. */
public final class AgendaTelefono extends BroadcastReceiver {
    static final String ABRIR = "io.github.gads4532.organizacion.ABRIR_HOY";
    static final String CANAL = "agenda_hoy";
    private static final int ID = 2440;
    private static final Pattern HORA = Pattern.compile("([01][0-9]|2[0-3]):[0-5][0-9]");
    private static final Pattern FECHA = Pattern.compile("[0-9]{4}-[0-9]{2}-[0-9]{2}");
    private static String ultimaCopia;
    // Los adaptadores antiguos pueden seguir atendiendo al launcher durante un cambio de sesión.
    static volatile long revision;

    static final class Fila {
        final String titulo, tipo, hora, grupo;
        final int min;
        final boolean hecha, elegida;
        private final long inicio, fin;

        Fila(JSONObject datos, Calendar dia) throws JSONException {
            titulo = texto(datos, "titulo", 256);
            tipo = texto(datos, "tipo", 100);
            grupo = datos.optString("grupo", "");
            hora = datos.getString("hora");
            if (!(datos.get("hora") instanceof String) || (!hora.isEmpty() && !HORA.matcher(hora).matches())
                    || !(datos.get("hecha") instanceof Boolean) || !(datos.get("min") instanceof Integer))
                throw new JSONException("Horario no válido");
            hecha = datos.getBoolean("hecha");
            elegida = datos.optBoolean("elegida",false);
            min = datos.getInt("min");
            if (min < 0 || min > 1440) throw new JSONException("Duración no válida");
            if (hora.isEmpty()) {
                inicio = fin = Long.MAX_VALUE;
            } else {
                Calendar t = (Calendar) dia.clone();
                t.set(Calendar.HOUR_OF_DAY, Integer.parseInt(hora.substring(0, 2)));
                t.set(Calendar.MINUTE, Integer.parseInt(hora.substring(3)));
                t.set(Calendar.SECOND, 0);
                t.set(Calendar.MILLISECOND, 0);
                inicio = t.getTimeInMillis();
                fin = inicio + Math.max(1, min) * 60000L;
            }
        }

        private static String texto(JSONObject datos, String campo, int max) throws JSONException {
            Object valor = datos.get(campo);
            if (!(valor instanceof String)) throw new JSONException("Texto no válido");
            String s = ((String)valor).replace('\n', ' ').replace('\r', ' ').trim();
            if (s.isEmpty() || s.length() > max) throw new JSONException("Texto no válido");
            return s;
        }

        boolean activa() {
            long ahora = System.currentTimeMillis();
            return !hecha && inicio <= ahora && ahora < fin;
        }

        String horario() {
            if (hora.isEmpty()) return "Sin hora";
            SimpleDateFormat fmt = new SimpleDateFormat("h:mm a", Locale.US);
            return fmt.format(inicio) + (min > 0 ? " – " + fmt.format(fin) : "");
        }
    }

    static final class Dia {
        final String fecha;
        final List<Fila> filas;

        Dia(String fecha, JSONArray datos, Calendar dia) throws JSONException {
            this.fecha = fecha;
            List<Fila> lista = new ArrayList<>();
            for (int i = 0; i < datos.length(); i++) lista.add(new Fila(datos.getJSONObject(i), dia));
            lista.sort((a, b) -> Long.compare(a.inicio, b.inicio));
            filas = Collections.unmodifiableList(lista);
        }
    }

    private static SharedPreferences copia(Context c) {
        return c.getSharedPreferences(CANAL, Context.MODE_PRIVATE);
    }

    // Solo se leen las filas de la fecha local. Al acabar la semana nunca reaparece la de ayer.
    static Dia hoy(Context c) {
        return dia(c, 0);
    }

    static Dia dia(Context c, int offset) {
        if (offset < 0 || offset > 6) return null;
        Calendar dia = Calendar.getInstance();
        dia.add(Calendar.DAY_OF_MONTH, offset);
        String fecha = new SimpleDateFormat("yyyy-MM-dd", Locale.US).format(dia.getTime());
        String json = copia(c).getString(fecha, null);
        if (json == null) return null;
        try {
            return new Dia(fecha, new JSONArray(json), dia);
        } catch (JSONException e) {
            return null;
        }
    }

    static synchronized boolean guardar(Context c, String json) {
        if (json == null || json.length() > 1024 * 1024) return false;
        if (json.isEmpty()) {
            AgendaFlotante.apagar(c);
            WidgetsInicio.olvidarModo(c);
            WidgetsExternos.limpiar(c);
            Bloqueos.borrarTodo(c);
        }
        if (json.equals(ultimaCopia)) return true;
        SharedPreferences p = copia(c);
        SharedPreferences.Editor editor = p.edit();
        // Android 7–10 no avisa del cierre de sesión si solo se usa clear().
        if (json.isEmpty()) {
            for (String clave : p.getAll().keySet()) editor.remove(clave);
        } else editor.clear();
        // La cadena vacía es el cierre de sesión. El reemplazo de toda la semana es atómico.
        if (!json.isEmpty()) {
            try {
                JSONObject datos = new JSONObject(json);
                if (!Integer.valueOf(1).equals(datos.get("v")) || !(datos.get("panel") instanceof Boolean)) return false;
                JSONArray dias = datos.getJSONArray("dias");
                if (dias.length() == 0 || dias.length() > 7) return false;
                // "dias" conserva el formato de la semana visible para versiones anteriores.
                // La reserva se consulta por fecha al avanzar el reloj del teléfono.
                if (datos.has("reserva")) {
                    JSONArray reserva = datos.getJSONArray("reserva");
                    if (dias.length() != 7 || reserva.length() > 7) return false;
                    for (int i = 0; i < reserva.length(); i++) dias.put(reserva.getJSONObject(i));
                }
                editor.putBoolean("panel", datos.getBoolean("panel"));
                if (Boolean.TRUE.equals(datos.opt("avisoDesconexion"))) editor.putBoolean("avisoDesconexion", true);
                String horaCama = datos.optString("horaCama","");
                if (HORA.matcher(horaCama).matches()) editor.putString("horaCama",horaCama);
                WidgetsElegidos.escribir(editor,datos.optJSONArray("widgets"),datos.optJSONObject("patrones"));
                // La barra usa el horario real de acostarse, incluso si es después de medianoche.
                String cama = datos.optString("acostarse","");
                int antes = datos.optInt("anticipo",0);
                if (HORA.matcher(cama).matches() && antes > 0 && antes <= 60) {
                    editor.putString("acostarse",cama).putInt("anticipo",antes);
                }
                SimpleDateFormat fmt = new SimpleDateFormat("yyyy-MM-dd", Locale.US);
                // Solo validamos la fecha. En algunas zonas el cambio de hora omite la medianoche local.
                fmt.setTimeZone(TimeZone.getTimeZone("UTC"));
                fmt.setLenient(false);
                String anterior = "";
                for (int i = 0; i < dias.length(); i++) {
                    JSONObject d = dias.getJSONObject(i);
                    String fecha = d.getString("fecha");
                    if (!FECHA.matcher(fecha).matches() || fecha.compareTo(anterior) <= 0) return false;
                    Calendar dia = Calendar.getInstance();
                    dia.setTime(fmt.parse(fecha));
                    JSONArray filas = d.getJSONArray("filas");
                    for (int j = 0; j < filas.length(); j++) new Fila(filas.getJSONObject(j), dia);
                    editor.putString(fecha, filas.toString());
                    anterior = fecha;
                }
            } catch (JSONException | java.text.ParseException e) {
                return false;
            }
        }
        editor.apply();
        revision++;
        ultimaCopia = json;
        WhatsAppRegla.agendaActualizada(c);
        actualizar(c);
        return true;
    }

    static PendingIntent abrir(Context c) {
        Intent i = new Intent(c, MainActivity.class).setAction(ABRIR)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_SINGLE_TOP | Intent.FLAG_ACTIVITY_CLEAR_TOP);
        return PendingIntent.getActivity(c, ID, i, PendingIntent.FLAG_IMMUTABLE);
    }

    static boolean canalPermitido(Context c) {
        if (Build.VERSION.SDK_INT < 26) return true;
        NotificationManager nm = c.getSystemService(NotificationManager.class);
        NotificationChannel canal = nm == null ? null : nm.getNotificationChannel(CANAL);
        return canal == null || canal.getImportance() != NotificationManager.IMPORTANCE_NONE;
    }

    static void cambioDesconexion(Context c) {
        if (copia(c).getBoolean("avisoDesconexion", false)) actualizar(c);
    }

    private static HorarioDesconexion.Estado desconexion(Context c, long ahora) {
        SharedPreferences p = copia(c);
        if (!p.getBoolean("avisoDesconexion", false)) return null;
        HorarioDesconexion.Estado fase = DesconexionReceptor.paraAgenda(c, ahora);
        // Si hay horario propio, respetar también sus días sin desconexión.
        if (fase != null) return fase;
        // Sin horario, la hora de acostarse es solo una referencia visual. No crea una
        // desconexión, no silencia avisos y no presupone una hora de vuelta.
        String cama = p.getString("horaCama", "");
        if (!HORA.matcher(cama).matches()) return null;
        Calendar t = Calendar.getInstance();
        t.setTimeInMillis(ahora);
        t.set(Calendar.HOUR_OF_DAY, Integer.parseInt(cama.substring(0, 2)));
        t.set(Calendar.MINUTE, Integer.parseInt(cama.substring(3)));
        t.set(Calendar.SECOND, 0);
        t.set(Calendar.MILLISECOND, 0);
        if (ahora >= t.getTimeInMillis() + 60000L) t.add(Calendar.DAY_OF_MONTH, 1);
        long inicio = t.getTimeInMillis(), aviso = inicio - 3600000L;
        fase = new HorarioDesconexion.Estado();
        fase.siguiente = aviso;
        if (ahora >= aviso) {
            fase.inicio = inicio;
            fase.fin = inicio + 60000L;
            fase.previo = ahora < inicio;
            fase.siguiente = fase.previo ? inicio : fase.fin;
        }
        return fase;
    }

    static String textoDesconexion(Context c, long ahora) {
        return textoDesconexion(c, ahora, desconexion(c, ahora), true);
    }

    static String horaDesconexion(Context c, long ahora) {
        return textoDesconexion(c, ahora, desconexion(c, ahora), false);
    }

    private static String textoDesconexion(Context c, long ahora, HorarioDesconexion.Estado fase, boolean cuenta) {
        if (fase == null || fase.fin == 0 || AvisoReceptor.enSilencio(c, ahora)
                || AvisoReceptor.enSilencio(c, fase.inicio)) return "";
        if (!fase.previo) return "Deja el teléfono";
        if (cuenta) return "Desconexión en " + ((fase.inicio - ahora + 59999L) / 60000L) + " min";
        // La notificación solo se refresca al cambiar de actividad o de fase.
        return "Desconexión · " + new SimpleDateFormat("h:mm a", Locale.US).format(fase.inicio);
    }

    static synchronized void actualizar(Context c) {
        AppWidgetManager wm = AppWidgetManager.getInstance(c);
        boolean widget = wm != null && wm.getAppWidgetIds(new ComponentName(c, AgendaWidget.class)).length > 0;
        boolean panel = copia(c).getBoolean("panel", false) && AvisoReceptor.permitidos(c) && canalPermitido(c);
        boolean personales = MisWidgets.activo(c);
        Dia dia = panel || ((widget || personales) && WidgetsInicio.visibles(c)) ? hoy(c) : null;
        long ahora = System.currentTimeMillis();
        HorarioDesconexion.Estado fase = dia != null ? desconexion(c, ahora) : null;
        programar(c, dia, ahora, fase);
        if (widget) AgendaWidget.refrescar(c);
        if (personales) MisWidgets.refrescar(c);
        if (!panel || dia == null || AvisoReceptor.enSilencio(c, ahora)) {
            NotificationManagerCompat.from(c).cancel(ID);
            return;
        }
        mostrar(c, dia, ahora, textoDesconexion(c, ahora, fase, false));
    }

    // Una sola alarma sin datos personales. El receptor siempre relee la última agenda.
    private static void programar(Context c, Dia dia, long ahora, HorarioDesconexion.Estado fase) {
        AlarmManager am = c.getSystemService(AlarmManager.class);
        if (am == null) return;
        PendingIntent pi = PendingIntent.getBroadcast(c, ID, new Intent(c, AgendaTelefono.class), PendingIntent.FLAG_IMMUTABLE);
        if (dia == null) {
            am.cancel(pi);
            return;
        }
        Calendar manana = Calendar.getInstance();
        manana.add(Calendar.DAY_OF_MONTH, 1);
        manana.set(Calendar.HOUR_OF_DAY, 0);
        manana.set(Calendar.MINUTE, 0);
        manana.set(Calendar.SECOND, 0);
        manana.set(Calendar.MILLISECOND, 0);
        long cambio = manana.getTimeInMillis();
        if (fase != null && fase.siguiente > ahora) cambio = Math.min(cambio, fase.siguiente);
        for (Fila f : dia.filas) {
            if (f.hecha || f.hora.isEmpty()) continue;
            if (f.inicio > ahora) cambio = Math.min(cambio, f.inicio);
            else if (f.fin > ahora) cambio = Math.min(cambio, f.fin);
        }
        for (String clave : new String[]{"vac_desde", "vac_fin", "vac_vuelta"}) {
            long limite = AvisoReceptor.prefs(c).getLong(clave, 0);
            if (limite > ahora) cambio = Math.min(cambio, limite);
        }
        // El panel es silencioso. No despertar el teléfono para actualizarlo.
        try {
            if (AvisoReceptor.exacto(c)) am.setExactAndAllowWhileIdle(AlarmManager.RTC, cambio, pi);
            else am.setAndAllowWhileIdle(AlarmManager.RTC, cambio, pi);
        } catch (SecurityException e) {
            am.setAndAllowWhileIdle(AlarmManager.RTC, cambio, pi);
        }
    }

    private static void mostrar(Context c, Dia dia, long ahora, String desconexion) {
        List<Fila> pendientes = new ArrayList<>(), atrasadas = new ArrayList<>();
        for (Fila f : dia.filas) {
            if (f.hecha) continue;
            if (f.fin <= ahora) atrasadas.add(f);
            else pendientes.add(f);
        }
        pendientes.addAll(atrasadas);
        int n = pendientes.size();
        String total = n == 1 ? "1 pendiente" : n + " pendientes";
        String titulo, detalle;
        if (n == 0) {
            titulo = dia.filas.isEmpty() ? "Hoy sin actividades" : "Día completado";
            detalle = dia.filas.isEmpty() ? "Consulta los próximos días" :
                    dia.filas.size() == 1 ? "1 actividad hecha" : dia.filas.size() + " actividades hechas";
        } else {
            Fila f = pendientes.get(0);
            String momento = f.hora.isEmpty() || f.fin <= ahora ? "Pendiente" : f.inicio <= ahora ? "Ahora" : "Siguiente";
            titulo = momento + " · " + f.titulo;
            detalle = f.horario() + " · " + total;
        }
        if (!desconexion.isEmpty()) detalle = desconexion + " · " + detalle;
        NotificationManagerCompat nm = NotificationManagerCompat.from(c);
        if (Build.VERSION.SDK_INT >= 26) {
            NotificationChannel canal = new NotificationChannel(CANAL, "Agenda de hoy", NotificationManager.IMPORTANCE_LOW);
            canal.setShowBadge(false);
            nm.createNotificationChannel(canal);
        }
        NotificationCompat.Builder publico = new NotificationCompat.Builder(c, CANAL)
                .setSmallIcon(R.drawable.ic_aviso).setShowWhen(false).setContentTitle("Agenda de hoy")
                .setContentText("Desbloquea el teléfono para ver las actividades.");
        Intent guia = new Intent(c, MainActivity.class).setAction(PausaActivity.MEDITAR)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP | Intent.FLAG_ACTIVITY_SINGLE_TOP);
        NotificationCompat.Builder aviso = new NotificationCompat.Builder(c, CANAL)
                .setSmallIcon(R.drawable.ic_agenda_rapida).setShowWhen(false).setContentTitle(titulo).setContentText(detalle)
                .setSubText(AgendaTileService.fecha())
                .addAction(R.drawable.ic_agenda_rapida, c.getString(R.string.agenda_tile_ver), AgendaTileService.acceso(c))
                .addAction(R.drawable.ic_aviso, c.getString(R.string.agenda_tile_meditar),
                        PendingIntent.getActivity(c, 2455, guia, PendingIntent.FLAG_IMMUTABLE))
                .setVisibility(NotificationCompat.VISIBILITY_PRIVATE).setPublicVersion(publico.build())
                .setOngoing(true).setOnlyAlertOnce(true).setPriority(NotificationCompat.PRIORITY_LOW)
                .setSilent(true).setContentIntent(abrir(c));
        if (n > 0) {
            NotificationCompat.InboxStyle lista = new NotificationCompat.InboxStyle()
                    .setBigContentTitle("Agenda de hoy · " + total);
            if (!desconexion.isEmpty()) lista.addLine(desconexion);
            for (int i = 0; i < Math.min(n, 5); i++) {
                Fila f = pendientes.get(i);
                String momento = f.fin <= ahora ? "Pendiente · " : f.inicio <= ahora ? "Ahora · " : "";
                lista.addLine(momento + f.horario() + " · " + f.titulo);
            }
            if (n > 5) lista.setSummaryText("5 de " + n + " pendientes");
            aviso.setStyle(lista);
        }
        try {
            nm.notify(ID, aviso.build());
        } catch (SecurityException e) {
            nm.cancel(ID);
        }
    }

    @Override public void onReceive(Context c, Intent i) {
        String accion = i.getAction();
        if (AvisosAgenda.ACCION.equals(accion)) {
            AvisosAgenda.actualizar(c, System.currentTimeMillis());
            return;
        }
        if (Intent.ACTION_BOOT_COMPLETED.equals(accion) || Intent.ACTION_MY_PACKAGE_REPLACED.equals(accion))
            AgendaFlotante.restaurar(c);
        // El cambio de actividad o de fecha solo actualiza el panel y el widget.
        // Después de reiniciar o cambiar los permisos hay que recuperar también las alarmas.
        if (accion != null) {
            AvisoReceptor.restaurar(c, Intent.ACTION_BOOT_COMPLETED.equals(accion));
            AvisosAgenda.actualizar(c, System.currentTimeMillis());
        }
        actualizar(c);
    }
}
