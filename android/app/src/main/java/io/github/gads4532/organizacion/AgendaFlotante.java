package io.github.gads4532.organizacion;

import android.app.KeyguardManager;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.content.SharedPreferences;
import android.content.pm.ServiceInfo;
import android.content.res.Configuration;
import android.graphics.PixelFormat;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.os.Build;
import android.os.Handler;
import android.os.IBinder;
import android.os.Looper;
import android.os.PowerManager;
import android.provider.Settings;
import android.view.Gravity;
import android.view.MotionEvent;
import android.view.View;
import android.view.ViewConfiguration;
import android.view.WindowManager;
import android.widget.LinearLayout;
import android.widget.TextView;

import androidx.core.app.NotificationCompat;

import java.lang.ref.WeakReference;
import java.text.SimpleDateFormat;
import java.util.Calendar;
import java.util.Date;
import java.util.Locale;

/** Ventana opcional con la agenda local o los widgets elegidos en el teléfono. */
public final class AgendaFlotante extends Service {
    static final String CANAL = "agenda_flotante";
    private static final String CONTINUA = "continua";
    private static final String OCULTAR = "io.github.gads4532.organizacion.OCULTAR_FLOTANTE";
    private static final int ID = 2470;
    private static final int FONDO = 0xff101819, TINTA = 0xfff3f4ef, ACENTO = 0xffb9e2d0;
    private static final Locale ES = new Locale("es");
    private static volatile boolean activo;
    private static WeakReference<AgendaFlotante> actual = new WeakReference<>(null);
    private boolean viendoSemana, persistente;
    private static boolean pidiendoPermiso;
    private String ultimoResumen;
    private final Handler hilo = new Handler(Looper.getMainLooper());
    private WindowManager ventanas;
    private WindowManager.LayoutParams posicion;
    private LinearLayout contenido;
    private TarjetasWidgets tarjetas;
    private boolean plegado;
    private int desplazamiento;
    private SharedPreferences agenda;
    private boolean agregado, abierto, escuchando, arrastrando;
    private final Runnable cerrar = () -> dibujar(false);
    private final Runnable actualizar = () -> {
        if (!arrastrando) dibujar(abierto);
    };
    private final SharedPreferences.OnSharedPreferenceChangeListener cambio = (p,k) -> {
        if (p.getAll().isEmpty()) detener();
        else {
            hilo.removeCallbacks(actualizar);
            hilo.post(actualizar);
        }
    };
    private final BroadcastReceiver pantalla = new BroadcastReceiver() {
        @Override public void onReceive(Context c, Intent i) {
            if (Intent.ACTION_SCREEN_OFF.equals(i.getAction())) retirar();
            else if (!bloqueado() && !arrastrando) dibujar(abierto);
        }
    };

    static boolean disponible() { return Build.VERSION.SDK_INT >= 26; }
    static boolean activo() { return activo; }

    // El panel nativo ya muestra toda la semana. No tapar su encabezado ni el botón Cerrar.
    static void vistaRapida(boolean visible) {
        AgendaFlotante barra = actual.get();
        if (barra == null) return;
        barra.viendoSemana = visible;
        if (visible) barra.retirar();
        else barra.dibujar(false);
    }
    static void visibilidadApp() {
        AgendaFlotante barra = actual.get();
        if (barra != null) barra.dibujar(false);
    }
    static void durantePermiso(boolean esperando) {
        pidiendoPermiso = esperando;
        visibilidadApp();
    }

    static SharedPreferences preferencias(Context c) {
        return c.getSharedPreferences(CANAL, MODE_PRIVATE);
    }

    static boolean continua(Context c) {
        return disponible() && preferencias(c).getBoolean(CONTINUA,false);
    }

    private static void desactivar(Context c) {
        preferencias(c).edit().remove(CONTINUA).apply();
    }

    static void apagar(Context c) {
        desactivar(c);
        c.stopService(new Intent(c, AgendaFlotante.class));
    }

    // Solo se llama después de aceptar el diálogo de la app y el permiso de Android.
    static void iniciar(Context c, boolean continua) {
        if (!disponible() || !Settings.canDrawOverlays(c)) return;
        preferencias(c).edit().putBoolean(CONTINUA,continua).apply();
        try {
            c.startForegroundService(new Intent(c,AgendaFlotante.class).putExtra(CONTINUA,continua));
        } catch (RuntimeException e) {
            desactivar(c);
            throw e;
        }
    }

    // BOOT_COMPLETED y MY_PACKAGE_REPLACED permiten recuperar el servicio specialUse.
    // Si Android lo impide, no programamos reintentos ni abrimos ventanas de permisos.
    static void restaurar(Context c) {
        if (!continua(c) || activo) return;
        if (!Settings.canDrawOverlays(c) || !c.getSharedPreferences(AgendaTelefono.CANAL,MODE_PRIVATE).contains("panel")) {
            desactivar(c);
            return;
        }
        try {
            c.startForegroundService(new Intent(c,AgendaFlotante.class).putExtra(CONTINUA,true));
        } catch (RuntimeException ignorado) { }
    }

    @Override public IBinder onBind(Intent intent) { return null; }

    @Override public int onStartCommand(Intent intent, int flags, int id) {
        // Un intent nulo es una recuperación del proceso solicitada por Android.
        persistente = intent == null || intent.getBooleanExtra(CONTINUA,false);
        agenda = getSharedPreferences(AgendaTelefono.CANAL,MODE_PRIVATE);
        if (!disponible() || !Settings.canDrawOverlays(this) || !agenda.contains("panel")
                || (persistente && !continua(this)) || (intent != null && OCULTAR.equals(intent.getAction()))) {
            detener();
            return START_NOT_STICKY;
        }
        try {
            notificacion(true);
            if (!escuchando) {
                ventanas = getSystemService(WindowManager.class);
                IntentFilter f = new IntentFilter(Intent.ACTION_SCREEN_OFF);
                f.addAction(Intent.ACTION_USER_PRESENT);
                f.addAction(Intent.ACTION_SCREEN_ON);
                f.addAction(Intent.ACTION_DATE_CHANGED);
                f.addAction(Intent.ACTION_TIME_CHANGED);
                f.addAction(Intent.ACTION_TIMEZONE_CHANGED);
                f.addAction(Intent.ACTION_TIME_TICK);
                // El filtro contiene únicamente eventos protegidos del sistema.
                if (Build.VERSION.SDK_INT >= 33) registerReceiver(pantalla,f,RECEIVER_NOT_EXPORTED);
                else registerReceiver(pantalla,f);
                agenda.registerOnSharedPreferenceChangeListener(cambio);
                escuchando = true;
            }
            activo = true;
            actual = new WeakReference<>(this);
            dibujar(false);
        } catch (RuntimeException e) {
            detener();
        }
        return activo && persistente ? START_STICKY : START_NOT_STICKY;
    }

    private String resumen() {
        // Sin nombres, notas ni títulos, incluso si se muestra en la pantalla de bloqueo.
        AgendaTelefono.Dia datos = AgendaTelefono.hoy(this);
        if (datos == null) return "Abre Agenda para actualizar.";
        int n = 0;
        for (AgendaTelefono.Fila fila : datos.filas) if (!fila.hecha) n++;
        return (n == 0 ? "Sin pendientes" : n == 1 ? "1 pendiente" : n + " pendientes") + " · Ver agenda de hoy";
    }

    private void notificacion(boolean iniciar) {
        NotificationManager gestor = getSystemService(NotificationManager.class);
        if (iniciar) {
            NotificationChannel canal = new NotificationChannel(CANAL,"Agenda flotante",NotificationManager.IMPORTANCE_LOW);
            canal.setShowBadge(false);
            gestor.createNotificationChannel(canal);
        }
        // El servicio necesita una notificación incluso si aún no puede enseñarla.
        // Cuando Android conceda el permiso publicamos el resumen sin esperar otra tarea.
        NotificationChannel canal = gestor.getNotificationChannel(CANAL);
        boolean permitido = AvisoReceptor.permitidos(this) && canal != null
                && canal.getImportance() != NotificationManager.IMPORTANCE_NONE;
        if (!permitido) ultimoResumen = null;
        if (!iniciar && !permitido) return;
        String resumen = resumen();
        if (!iniciar && resumen.equals(ultimoResumen)) return;
        if (permitido) ultimoResumen = resumen;
        PendingIntent abrir = PendingIntent.getActivity(this,ID,rapida(),PendingIntent.FLAG_IMMUTABLE);
        PendingIntent fin = PendingIntent.getService(this,ID,new Intent(this,AgendaFlotante.class)
                .setAction(OCULTAR),PendingIntent.FLAG_IMMUTABLE);
        android.app.Notification n = new NotificationCompat.Builder(this,CANAL)
                .setSmallIcon(R.drawable.ic_agenda_rapida)
                .setContentTitle(persistente ? "Agenda flotante 24/7" : "Agenda flotante")
                .setContentText(resumen).setVisibility(NotificationCompat.VISIBILITY_PRIVATE)
                .setForegroundServiceBehavior(NotificationCompat.FOREGROUND_SERVICE_IMMEDIATE)
                .setContentIntent(abrir).setOngoing(true).setOnlyAlertOnce(true).setSilent(true).setShowWhen(false)
                .addAction(0,"Apagar barra",fin).build();
        if (!iniciar) {
            try { gestor.notify(ID,n); } catch (SecurityException ignorado) { }
        } else if (Build.VERSION.SDK_INT >= 34) startForeground(ID,n,ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE);
        else startForeground(ID,n);
    }

    private Intent rapida() {
        return new Intent(this,AgendaRapidaActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK
                | Intent.FLAG_ACTIVITY_EXCLUDE_FROM_RECENTS | Intent.FLAG_ACTIVITY_SINGLE_TOP);
    }

    private boolean bloqueado() {
        return getSystemService(KeyguardManager.class).isKeyguardLocked() ||
                !getSystemService(PowerManager.class).isInteractive();
    }

    private void detener() {
        desactivar(this);
        activo = false;
        actual.clear();
        retirar();
        stopForeground(STOP_FOREGROUND_REMOVE);
        stopSelf();
    }

    private void retirar() {
        hilo.removeCallbacks(cerrar);
        hilo.removeCallbacks(actualizar);
        abierto = arrastrando = false;
        if (tarjetas != null) {
            tarjetas.parar();
            tarjetas = null;
        }
        if (agregado) {
            try { ventanas.removeViewImmediate(contenido); } catch (IllegalArgumentException ignored) {}
            agregado = false;
        }
        contenido = null;
    }

    @Override public void onDestroy() {
        activo = false;
        actual.clear();
        if (escuchando) {
            agenda.unregisterOnSharedPreferenceChangeListener(cambio);
            unregisterReceiver(pantalla);
            escuchando = false;
        }
        retirar();
        super.onDestroy();
    }

    @Override public void onConfigurationChanged(Configuration c) {
        super.onConfigurationChanged(c);
        if (activo) dibujar(false);
    }

    private int dp(int n) { return Math.round(n * getResources().getDisplayMetrics().density); }
    private int ancho() { return getResources().getDisplayMetrics().widthPixels; }
    private int alto() { return getResources().getDisplayMetrics().heightPixels; }

    private void dibujar(boolean expandir) {
        if (!activo) return;
        if (!Settings.canDrawOverlays(this) || (persistente && !continua(this))) { detener(); return; }
        if (viendoSemana || pidiendoPermiso || bloqueado() || (AvisoReceptor.appVisible && !persistente)) {
            retirar();
            return;
        }
        notificacion(false);
        hilo.removeCallbacks(cerrar);
        abierto = expandir;
        SharedPreferences p = getSharedPreferences(CANAL,MODE_PRIVATE);
        boolean compacto = p.getBoolean("compacto",false);
        boolean elegidos = !WidgetsElegidos.leer(this).isEmpty() || !WidgetsExternos.ids(this).isEmpty();
        boolean mostrar = elegidos && !plegado && !compacto;
        int extra = persistente ? 48 : 0;
        int w = Math.min(ancho()-dp(20),dp(expandir ? 304 : compacto ? 50+extra
                : mostrar ? 306 : elegidos ? 190+extra : 242+extra));
        if (tarjetas != null) {
            desplazamiento = tarjetas.getScrollY();
            tarjetas.parar();
            tarjetas = null;
        }
        if (contenido == null) {
            contenido = new LinearLayout(this) {
                @Override public boolean onTouchEvent(MotionEvent evento) {
                    if (evento.getActionMasked() == MotionEvent.ACTION_OUTSIDE && abierto) {
                        hilo.post(cerrar);
                        return true;
                    }
                    return super.onTouchEvent(evento);
                }
            };
            contenido.setOrientation(LinearLayout.VERTICAL);
        }
        contenido.removeAllViews();
        posicion = new WindowManager.LayoutParams(w, WindowManager.LayoutParams.WRAP_CONTENT,
                WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY,
                WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE | WindowManager.LayoutParams.FLAG_NOT_TOUCH_MODAL
                | WindowManager.LayoutParams.FLAG_SECURE | (abierto ? WindowManager.LayoutParams.FLAG_WATCH_OUTSIDE_TOUCH : 0),
                PixelFormat.TRANSLUCENT);
        posicion.gravity = Gravity.TOP | Gravity.START;
        posicion.setTitle("Agenda flotante");
        posicion.x = p.contains("derecha") ? (p.getBoolean("derecha",true) ? ancho()-w-dp(6) : dp(6)) : (ancho()-w)/2;
        posicion.y = Math.min(Math.round(alto()*p.getFloat("altura",0))+dp(4),Math.max(0,alto()-dp(86)));
        if (expandir) {
            posicion.y = Math.min(posicion.y,Math.max(0,alto()-dp(370)));
            panel();
            hilo.postDelayed(cerrar,20000);
        } else if (elegidos) {
            int limite = Math.max(dp(94), Math.min(alto()*2/5,dp(360)));
            if (mostrar) posicion.y = Math.min(posicion.y,Math.max(0,alto()-limite-dp(116)));
            widgets(compacto,mostrar,w,limite);
        } else boton(compacto);
        try {
            if (agregado) ventanas.updateViewLayout(contenido,posicion);
            else { ventanas.addView(contenido,posicion); agregado = true; }
        } catch (RuntimeException e) { detener(); }
    }

    private GradientDrawable fondo(int color, int radio) {
        GradientDrawable g = new GradientDrawable();
        g.setColor(color);
        g.setCornerRadius(dp(radio));
        return g;
    }

    private TextView rotulo(String texto,int tam,int color) {
        TextView v = new TextView(this);
        v.setText(texto);
        v.setTextSize(tam);
        v.setTextColor(color);
        v.setTypeface(Typeface.create("sans-serif-medium",Typeface.NORMAL));
        return v;
    }

    private AgendaTelefono.Fila siguiente(AgendaTelefono.Dia datos) {
        if (datos == null) return null;
        AgendaTelefono.Fila atrasada = null;
        String hm = new SimpleDateFormat("HH:mm",Locale.US).format(new Date());
        for (AgendaTelefono.Fila f : datos.filas) {
            if (f.hecha) continue;
            if (f.activa() || f.hora.isEmpty() || f.hora.compareTo(hm)>=0) return f;
            if (atrasada == null) atrasada = f;
        }
        return atrasada;
    }

    static String cuentaSueno(SharedPreferences p, Calendar ahora) {
        String hora = p.getString("acostarse", null);
        int antes = p.getInt("anticipo",0);
        if (hora == null || antes <= 0) return "";
        int faltan = (1440 + Integer.parseInt(hora.substring(0,2))*60 + Integer.parseInt(hora.substring(3))
                - ahora.get(Calendar.HOUR_OF_DAY)*60 - ahora.get(Calendar.MINUTE)) % 1440;
        if (faltan > antes) return "";
        return faltan == 0 ? "Hora de acostarte" : "Dormir en " + faltan + " min";
    }

    private String avisoNocturno() {
        long ahora = System.currentTimeMillis();
        if (AvisoReceptor.enSilencio(this,ahora)) return "";
        String desconexion = AgendaTelefono.textoDesconexion(this,ahora);
        return desconexion.isEmpty() ? cuentaSueno(agenda,Calendar.getInstance()) : desconexion;
    }

    private void boton(boolean compacto) {
        contenido.setPadding(0,0,0,0);
        contenido.setBackground(null);
        String dia = new SimpleDateFormat("d", ES).format(new Date());
        AgendaTelefono.Dia datos = compacto ? null : AgendaTelefono.hoy(this);
        AgendaTelefono.Fila f = siguiente(datos);
        String noche = compacto ? "" : avisoNocturno();
        String hora = f == null ? "" : f.activa() ? "Ahora" : f.horario().split(" – ")[0];
        String titulo = f != null ? f.titulo : datos == null ? "Abre Agenda para actualizar" : "Sin pendientes";
        String cab = !noche.isEmpty() ? noche : "Agenda · " + (hora.isEmpty() ? "Día " + dia : hora);
        TextView b = rotulo(compacto ? dia : cab + "\n" + titulo,compacto ? 18 : 14,TINTA);
        b.setGravity(Gravity.CENTER);
        b.setMaxLines(compacto ? 1 : 2);
        b.setEllipsize(android.text.TextUtils.TruncateAt.END);
        if (!compacto) b.setPadding(dp(13),dp(5),dp(13),dp(5));
        GradientDrawable g = fondo(FONDO,25);
        g.setStroke(dp(2),ACENTO);
        b.setBackground(g);
        b.setFocusable(true);
        b.setContentDescription((compacto ? "Agenda de hoy, día " + dia : cab + ". " + titulo)
                + ". Toca para ver o arrastra para mover.");
        b.setOnClickListener(v -> dibujar(true));
        moverCon(b);
        b.setMinHeight(dp(50));
        conApagado(b);
    }

    // La X queda accesible incluso al plegar o mostrar solo la fecha.
    private void conApagado(TextView boton) {
        if (!persistente) { contenido.addView(boton,-1,-2); return; }
        LinearLayout fila = new LinearLayout(this);
        fila.setGravity(Gravity.CENTER_VERTICAL);
        fila.addView(boton,new LinearLayout.LayoutParams(0,-2,1));
        agregarApagado(fila);
        contenido.addView(fila,-1,-2);
    }

    private void agregarApagado(LinearLayout fila) {
        TextView apagar = accion("×",this::detener);
        apagar.setTextSize(22);
        apagar.setContentDescription("Apagar barra flotante");
        fila.addView(apagar,dp(48),dp(48));
    }

    private void moverCon(TextView b) {
        b.setOnTouchListener(new View.OnTouchListener() {
            float x, y;
            int inicialX, inicialY;
            boolean mover;
            final int margen = ViewConfiguration.get(AgendaFlotante.this).getScaledTouchSlop();

            @Override public boolean onTouch(View v,MotionEvent e) {
                if (e.getActionMasked() == MotionEvent.ACTION_DOWN) {
                    arrastrando = true;
                    x = e.getRawX(); y = e.getRawY();
                    inicialX = posicion.x; inicialY = posicion.y; mover = false;
                    return true;
                }
                int dx = Math.round(e.getRawX()-x), dy = Math.round(e.getRawY()-y);
                if (e.getActionMasked() == MotionEvent.ACTION_MOVE) {
                    if (!mover && Math.hypot(dx,dy) < margen) return true;
                    mover = true;
                    posicion.x = Math.max(0,Math.min(ancho()-posicion.width,inicialX+dx));
                    posicion.y = Math.max(0,Math.min(alto()-contenido.getHeight()-dp(28),inicialY+dy));
                    try { if (agregado) ventanas.updateViewLayout(contenido,posicion); }
                    catch (RuntimeException ex) { detener(); }
                } else if (e.getActionMasked() == MotionEvent.ACTION_UP) {
                    arrastrando = false;
                    if (!mover) return v.performClick();
                    getSharedPreferences(CANAL,MODE_PRIVATE).edit()
                        .putBoolean("derecha",posicion.x+posicion.width/2 >= ancho()/2)
                        .putFloat("altura",Math.max(0,posicion.y-dp(4))/(float)Math.max(1,alto())).apply();
                    dibujar(false);
                } else if (e.getActionMasked() == MotionEvent.ACTION_CANCEL) {
                    arrastrando = false;
                    dibujar(false);
                }
                return true;
            }
        });
    }

    private void widgets(boolean compacto,boolean mostrar,int w,int limite) {
        contenido.setPadding(0,0,0,0);
        GradientDrawable base = fondo(FONDO,compacto ? 25 : 18);
        base.setStroke(dp(1),0xff41605d);
        contenido.setBackground(base);
        String noche = compacto ? "" : avisoNocturno();
        String dia = new SimpleDateFormat("d",ES).format(new Date());
        String titulo = noche.isEmpty() ? "Mis widgets · " + dia : noche;
        TextView asa = rotulo(compacto ? dia : titulo,compacto ? 18 : 15,ACENTO);
        asa.setFocusable(true);
        asa.setGravity(Gravity.CENTER);
        asa.setMinHeight(dp(50));
        asa.setContentDescription(compacto ? "Mostrar mis widgets" : "Toca para abrir el panel o arrastra para mover");
        moverCon(asa);
        if (compacto) {
            asa.setOnClickListener(v -> {
                getSharedPreferences(CANAL,MODE_PRIVATE).edit().putBoolean("compacto",false).apply();
                plegado = false;
                dibujar(false);
            });
            conApagado(asa);
            return;
        }
        LinearLayout fila = new LinearLayout(this);
        fila.setGravity(Gravity.CENTER_VERTICAL);
        fila.setPadding(dp(6),0,dp(6),0);
        asa.setOnClickListener(v -> {
            if (!bloqueado()) startActivity(new Intent(this,PanelWidgetsActivity.class)
                    .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK|Intent.FLAG_ACTIVITY_EXCLUDE_FROM_RECENTS|Intent.FLAG_ACTIVITY_SINGLE_TOP));
        });
        fila.addView(asa,new LinearLayout.LayoutParams(0,-2,1));
        TextView plegar = accion(mostrar ? "−" : "+",() -> {
            plegado = mostrar;
            dibujar(false);
        });
        plegar.setContentDescription(mostrar ? "Plegar widgets" : "Mostrar widgets");
        fila.addView(plegar,dp(44),dp(44));
        if (persistente) agregarApagado(fila);
        contenido.addView(fila,-1,-2);
        if (!mostrar) return;
        tarjetas = new TarjetasWidgets(this,w-dp(12),limite,false);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(-1,-2);
        lp.leftMargin = lp.rightMargin = dp(6);
        contenido.addView(tarjetas,lp);
        TarjetasWidgets lista = tarjetas;
        lista.post(() -> lista.scrollTo(0,desplazamiento));
        LinearLayout acciones = new LinearLayout(this);
        acciones.setPadding(dp(6),0,dp(6),dp(6));
        acciones.addView(accion("Solo fecha",() -> {
            getSharedPreferences(CANAL,MODE_PRIVATE).edit().putBoolean("compacto",true).apply();
            dibujar(false);
        }),new LinearLayout.LayoutParams(0,-2,1));
        if (!persistente) {
            LinearLayout.LayoutParams lpQuitar = new LinearLayout.LayoutParams(0,-2,1);
            lpQuitar.leftMargin = dp(6);
            acciones.addView(accion("Quitar",this::detener),lpQuitar);
        }
        contenido.addView(acciones);
    }

    private TextView accion(String nombre,Runnable tarea) {
        TextView b = rotulo(nombre,14,ACENTO);
        b.setGravity(Gravity.CENTER);
        b.setFocusable(true);
        b.setMinHeight(dp(44));
        b.setBackground(fondo(0xff203132,12));
        b.setOnClickListener(v -> tarea.run());
        return b;
    }

    private void panel() {
        contenido.setPadding(dp(14),dp(10),dp(14),dp(12));
        GradientDrawable g = fondo(FONDO,20);
        g.setStroke(dp(1),0xff41605d);
        contenido.setBackground(g);
        LinearLayout cab = new LinearLayout(this);
        cab.setGravity(Gravity.CENTER_VERTICAL);
        String fecha = new SimpleDateFormat("EEE d MMM",ES).format(new Date());
        String noche = avisoNocturno();
        cab.addView(rotulo(noche.isEmpty() ? "Agenda · " + fecha : noche,15,ACENTO),new LinearLayout.LayoutParams(0,-2,1));
        TextView minimizar = accion("−",cerrar);
        minimizar.setContentDescription("Minimizar agenda");
        cab.addView(minimizar,dp(44),dp(44));
        contenido.addView(cab);
        AgendaTelefono.Dia datos = AgendaTelefono.hoy(this);
        AgendaTelefono.Fila elegida = siguiente(datos);
        int n = 0;
        if (datos != null) for (AgendaTelefono.Fila f : datos.filas) if (!f.hecha) n++;
        String titulo = elegida != null ? elegida.titulo : datos == null ? "Abre Agenda para actualizar" : "Sin pendientes";
        TextView principal = rotulo(titulo,18,TINTA);
        principal.setMaxLines(2);
        principal.setEllipsize(android.text.TextUtils.TruncateAt.END);
        principal.setPadding(0,dp(7),0,dp(5));
        contenido.addView(principal);
        if (elegida != null) {
            String hora = (elegida.activa() ? "Ahora · " : "") + elegida.horario();
            contenido.addView(rotulo(hora,14,ACENTO));
            contenido.addView(rotulo(n == 1 ? "1 pendiente" : n + " pendientes",14,0xffb6c8c0));
        }
        LinearLayout acciones = new LinearLayout(this);
        acciones.setPadding(0,dp(14),0,0);
        acciones.addView(accion("Ver agenda",() -> {
            dibujar(false);
            if (!bloqueado()) startActivity(rapida());
        }),new LinearLayout.LayoutParams(0,-2,1));
        LinearLayout.LayoutParams fin = new LinearLayout.LayoutParams(0,-2,1);
        fin.leftMargin = dp(8);
        acciones.addView(accion("Apagar barra",this::detener),fin);
        contenido.addView(acciones);
        SharedPreferences p = getSharedPreferences(CANAL,MODE_PRIVATE);
        boolean compacto = p.getBoolean("compacto",false);
        TextView alternar = accion(compacto ? "Mostrar la actividad" : "Mostrar solo la fecha", () -> {
            p.edit().putBoolean("compacto",!compacto).apply();
            dibujar(false);
        });
        LinearLayout.LayoutParams ajuste = new LinearLayout.LayoutParams(-1,-2);
        ajuste.topMargin = dp(8);
        contenido.addView(alternar,ajuste);
    }
}
