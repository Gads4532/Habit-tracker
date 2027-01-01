package io.github.gads4532.organizacion;

import android.app.AlarmManager;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.BroadcastReceiver;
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
import java.util.Date;
import java.util.Locale;
import java.util.TimeZone;

/** Una sola alarma del sistema, independiente de los temporizadores y de la agenda. */
public final class DesconexionReceptor extends BroadcastReceiver {
    static final String CANAL = "desconexion";
    private static final int ID = 2430;
    private static final String PLAN = "desconexion_plan", ENTREGADO = "desconexion_entregado";
    private static final String CAMBIO = "io.github.gads4532.organizacion.DESCONEXION";

    static boolean canalPermitido(Context c) {
        if (Build.VERSION.SDK_INT < 26) return true;
        NotificationManager nm = c.getSystemService(NotificationManager.class);
        NotificationChannel canal = nm == null ? null : nm.getNotificationChannel(CANAL);
        return canal == null || canal.getImportance() != NotificationManager.IMPORTANCE_NONE;
    }

    private static HorarioDesconexion leer(String json, boolean paraAgenda) throws JSONException {
        if (json.length() > 1024) throw new IllegalArgumentException();
        JSONObject plan = new JSONObject(json);
        JSONArray dias = plan.getJSONArray("dias");
        if (dias.length() != 7 || !(plan.get("antes") instanceof Integer)) throw new IllegalArgumentException();
        String[] inicios = new String[7], fines = new String[7];
        for (int i = 0; i < 7; i++) {
            if (dias.isNull(i)) continue;
            JSONObject dia = dias.getJSONObject(i);
            inicios[i] = dia.getString("inicio");
            fines[i] = dia.getString("fin");
        }
        // El panel se anticipa una hora, sin mover el aviso sonoro elegido por la persona.
        return new HorarioDesconexion(inicios, fines, paraAgenda ? 60 : plan.getInt("antes"));
    }

    static HorarioDesconexion.Estado paraAgenda(Context c, long ahora) {
        String plan = AvisoReceptor.prefs(c).getString(PLAN, "");
        if (plan.isEmpty()) return null;
        try {
            return leer(plan, true).estado(ahora, TimeZone.getDefault());
        } catch (JSONException | IllegalArgumentException e) {
            return null;
        }
    }

    static synchronized boolean configurar(Context c, String json) {
        if (json == null) return false;
        SharedPreferences p = AvisoReceptor.prefs(c);
        if (json.isEmpty()) {
            if (p.contains(PLAN)) {
                p.edit().remove(PLAN).remove(ENTREGADO).apply();
                AlarmManager am = c.getSystemService(AlarmManager.class);
                if (am != null) am.cancel(alarma(c));
                NotificationManagerCompat.from(c).cancel(ID);
                AgendaTelefono.cambioDesconexion(c);
            }
            return true;
        }
        try {
            HorarioDesconexion horario = leer(json, false);
            if (!json.equals(p.getString(PLAN, ""))) {
                p.edit().putString(PLAN, json).apply();
                AgendaTelefono.cambioDesconexion(c);
            }
            return programar(c, horario);
        } catch (JSONException | IllegalArgumentException e) {
            return false;
        }
    }

    static synchronized void actualizar(Context c) {
        String plan = AvisoReceptor.prefs(c).getString(PLAN, "");
        if (!plan.isEmpty()) configurar(c, plan);
    }

    private static PendingIntent alarma(Context c) {
        Intent i = new Intent(c, DesconexionReceptor.class).setAction(CAMBIO);
        return PendingIntent.getBroadcast(c, ID, i, PendingIntent.FLAG_IMMUTABLE);
    }

    private static boolean programar(Context c, HorarioDesconexion horario) {
        long ahora = System.currentTimeMillis();
        TimeZone zona = TimeZone.getDefault();
        HorarioDesconexion.Estado fase = horario.estado(ahora, zona);
        SharedPreferences p = AvisoReceptor.prefs(c);
        long vacaciones = p.getLong("vac_desde", 0);
        if (vacaciones > ahora) fase.siguiente = Math.min(fase.siguiente, vacaciones);

        // Al sonar se lee de nuevo el horario guardado. Un evento en cola
        // de una edición anterior nunca trae texto ni datos de otra cuenta.
        AlarmManager am = c.getSystemService(AlarmManager.class);
        if (am == null) return false;
        PendingIntent pi = alarma(c);
        try {
            if (AvisoReceptor.exacto(c)) am.setExactAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, fase.siguiente, pi);
            else am.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, fase.siguiente, pi);
        } catch (SecurityException e) {
            am.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, fase.siguiente, pi);
        }

        NotificationManagerCompat nm = NotificationManagerCompat.from(c);
        String anterior = p.getString(ENTREGADO, "");
        if (fase.fin == 0 || AvisoReceptor.enSilencio(c, ahora) || AvisoReceptor.enSilencio(c, fase.inicio)
                || !AvisoReceptor.permitidos(c) || !canalPermitido(c)) {
            if (!anterior.isEmpty()) {
                nm.cancel(ID);
                p.edit().remove(ENTREGADO).apply();
            }
            return true;
        }
        // No volver a sonar ni reponer un aviso descartado al abrir o refrescar la app.
        String clave = fase.clave();
        if (clave.equals(anterior)) return true;

        if (Build.VERSION.SDK_INT >= 26) {
            nm.createNotificationChannel(new NotificationChannel(CANAL,
                    c.getString(R.string.canal_desconexion), NotificationManager.IMPORTANCE_HIGH));
        }
        SimpleDateFormat hora = new SimpleDateFormat("h:mm a", Locale.US);
        hora.setTimeZone(zona);
        String inicio = hora.format(new Date(fase.inicio)), fin = hora.format(new Date(fase.fin));
        String titulo = c.getString(fase.previo ? R.string.desconexion_previa : R.string.desconexion_inicio, inicio);
        String texto = fase.previo ? c.getString(R.string.desconexion_pendiente)
                : c.getString(fin.startsWith("1:") ? R.string.desconexion_fin_una : R.string.desconexion_fin, fin);
        Intent abrir = new Intent(c, MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK
                | Intent.FLAG_ACTIVITY_SINGLE_TOP | Intent.FLAG_ACTIVITY_CLEAR_TOP);
        NotificationCompat.Builder aviso = new NotificationCompat.Builder(c, CANAL)
                .setSmallIcon(R.drawable.ic_aviso).setContentTitle(titulo).setContentText(texto)
                .setStyle(new NotificationCompat.BigTextStyle().bigText(texto))
                .setCategory(NotificationCompat.CATEGORY_REMINDER)
                .setPriority(NotificationCompat.PRIORITY_HIGH)
                .setVisibility(NotificationCompat.VISIBILITY_PRIVATE)
                .setDefaults(NotificationCompat.DEFAULT_SOUND | NotificationCompat.DEFAULT_VIBRATE)
                .setContentIntent(PendingIntent.getActivity(c, ID, abrir, PendingIntent.FLAG_IMMUTABLE))
                .setOngoing(!fase.previo).setAutoCancel(fase.previo)
                .setTimeoutAfter((fase.previo ? fase.inicio : fase.fin) - ahora);
        try {
            nm.notify(ID, aviso.build());
            p.edit().putString(ENTREGADO, clave).apply();
            return true;
        } catch (SecurityException e) {
            return false;
        }
    }

    @Override public void onReceive(Context c, Intent intent) {
        // Android borra las alarmas al reiniciar. El aviso vigente se recupera una vez.
        if (Intent.ACTION_BOOT_COMPLETED.equals(intent.getAction())) {
            AvisoReceptor.prefs(c).edit().remove(ENTREGADO).apply();
        }
        actualizar(c);
    }
}
