package io.github.gads4532.organizacion;

import android.app.Activity;
import android.app.KeyguardManager;
import android.content.Intent;
import android.content.SharedPreferences;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.os.Build;
import android.os.Bundle;
import android.text.SpannableString;
import android.text.style.RelativeSizeSpan;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowManager;
import android.widget.BaseAdapter;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.ListView;
import android.widget.TextView;

import androidx.core.view.ViewCompat;

import java.text.SimpleDateFormat;
import java.util.ArrayList;
import java.util.Calendar;
import java.util.List;
import java.util.Locale;

/** Vista del teléfono. Solo Editar y Meditación piden abrir la aplicación principal. */
public final class AgendaRapidaActivity extends Activity {
    private static final int FONDO = 0xff101819, PANEL = 0xff1c292a, TEXTO = 0xfff3f4ef,
            MENTA = 0xffb9e2d0, SUAVE = 0xffb9c9c5, ACTUAL = 0xff213937;
    private static final int LLENO = ViewGroup.LayoutParams.MATCH_PARENT, AUTO = ViewGroup.LayoutParams.WRAP_CONTENT;
    private static final Locale ES = new Locale("es");
    private static final String[] DIA = {"Lu","Ma","Mi","Ju","Vi","Sá","Do"};
    private static final int[] GRUPOS = {R.string.agenda_widget_manana, R.string.agenda_widget_tarde,
            R.string.agenda_widget_noche, R.string.agenda_widget_sin_hora, R.string.agenda_widget_completadas};
    private final Button[] dias = new Button[7];
    private final Filas filas = new Filas();
    private final Runnable actualizar = this::pintar;
    private final SharedPreferences.OnSharedPreferenceChangeListener cambios = (p, k) -> refrescar();
    private SharedPreferences copia;
    private LinearLayout raiz;
    private TextView titulo, fecha;
    private ListView lista;
    private Button editar, verTodo;
    private String filtro;
    private int dia;
    private int plegados = 1 << 4;
    private boolean visible;

    @Override protected void onCreate(Bundle estado) {
        super.onCreate(estado);
        if (Build.VERSION.SDK_INT >= 33) setRecentsScreenshotEnabled(false);
        else getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE);
        copia = getSharedPreferences(AgendaTelefono.CANAL, MODE_PRIVATE);
        filtro = filtroValido(estado == null ? getIntent().getStringExtra("grupoWidget") : estado.getString("grupoWidget"));
        if (estado != null) {
            dia = estado.getInt("dia");
            plegados = estado.getInt("plegados");
        }

        raiz = columna();
        raiz.setFitsSystemWindows(true);
        raiz.setBackgroundColor(FONDO);
        raiz.setHorizontalGravity(Gravity.CENTER_HORIZONTAL);
        int ancho = Math.min(dp(620), getResources().getDisplayMetrics().widthPixels);
        LinearLayout contenido = columna();
        contenido.setPadding(dp(16),dp(6),dp(16),dp(10));
        raiz.addView(contenido, ancho, LLENO);

        LinearLayout cabecera = fila();
        titulo = texto("",28,TEXTO);
        ViewCompat.setAccessibilityHeading(titulo,true);
        cabecera.addView(titulo,peso());
        verTodo = boton("Ver todo",MENTA,PANEL);
        verTodo.setContentDescription("Ver toda la agenda");
        verTodo.setOnClickListener(v -> {
            filtro = null;
            elegir(dia);
        });
        cabecera.addView(verTodo);
        Button cerrar = boton("Cerrar",SUAVE,FONDO);
        cerrar.setOnClickListener(v -> finish());
        cabecera.addView(cerrar);
        contenido.addView(cabecera, LLENO, AUTO);
        fecha = texto("",16,SUAVE);
        fecha.setPadding(0,0,0,dp(14));
        contenido.addView(fecha,LLENO,AUTO);
        LinearLayout semana = fila();
        for (int i = 0; i < dias.length; i++) {
            int n = i;
            Button b = dias[i] = boton("",TEXTO,FONDO);
            b.setTextSize(17);
            b.setPadding(0,dp(6),0,dp(6));
            b.setOnClickListener(v -> elegir(n));
            semana.addView(b, peso());
        }
        contenido.addView(semana, LLENO, AUTO);
        lista = new ListView(this);
        lista.setDivider(null);
        lista.setAdapter(filas);
        lista.setOnItemClickListener((p,v,i,id) -> {
            Object elemento = filas.getItem(i);
            if (elemento instanceof Integer) {
                plegados ^= 1 << (Integer) elemento;
                pintar();
            }
        });
        LinearLayout.LayoutParams centro = new LinearLayout.LayoutParams(LLENO,0,1);
        centro.topMargin = centro.bottomMargin = dp(8);
        contenido.addView(lista, centro);
        LinearLayout acciones = fila();
        editar = boton("Editar agenda",FONDO,MENTA);
        editar.setOnClickListener(v -> abrir(false));
        acciones.addView(editar,peso());
        Button meditar = boton("Meditación",MENTA,PANEL);
        meditar.setOnClickListener(v -> abrir(true));
        LinearLayout.LayoutParams derecha = peso();
        derecha.leftMargin = dp(8);
        acciones.addView(meditar,derecha);
        contenido.addView(acciones, LLENO, AUTO);
        setContentView(raiz);
    }

    private void abrir(boolean meditar) {
        Intent i = new Intent(this, MainActivity.class)
                .setAction(meditar ? PausaActivity.MEDITAR : AgendaTelefono.ABRIR)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP | Intent.FLAG_ACTIVITY_SINGLE_TOP);
        if (!meditar && dia > 0) i.putExtra("diaAgenda",dia);
        startActivity(i);
        finish();
    }

    private static String filtroValido(String tipo) {
        if (tipo == null) return null;
        switch (tipo) {
            case "habitos": case "tareas": case "estudio": case "metas": case "sueno": case "elegidas":
                return tipo;
            default: return null;
        }
    }

    @Override protected void onNewIntent(Intent i) {
        super.onNewIntent(i);
        filtro = filtroValido(i.getStringExtra("grupoWidget"));
        elegir(0);
    }

    @Override protected void onSaveInstanceState(Bundle estado) {
        estado.putInt("dia",dia);
        estado.putInt("plegados",plegados);
        estado.putString("grupoWidget",filtro);
        super.onSaveInstanceState(estado);
    }

    @Override protected void onResume() {
        super.onResume();
        visible = true;
        AgendaFlotante.vistaRapida(true);
        copia.registerOnSharedPreferenceChangeListener(cambios);
        pintar();
    }

    @Override protected void onPause() {
        visible = false;
        AgendaFlotante.vistaRapida(false);
        copia.unregisterOnSharedPreferenceChangeListener(cambios);
        raiz.removeCallbacks(actualizar);
        raiz.setVisibility(View.INVISIBLE);
        super.onPause();
    }

    @Override public void onWindowFocusChanged(boolean foco) {
        super.onWindowFocusChanged(foco);
        if (foco && visible) pintar();
    }

    private void elegir(int n) {
        dia = n;
        plegados = 1 << 4;
        pintar();
        lista.setSelection(0);
    }

    // Un guardado de siete fechas produce varios cambios en las mismas preferencias.
    private void refrescar() {
        raiz.removeCallbacks(actualizar);
        raiz.post(actualizar);
    }

    private void pintar() {
        if (!visible || isFinishing()) return;
        raiz.removeCallbacks(actualizar);
        KeyguardManager bloqueo = getSystemService(KeyguardManager.class);
        if (bloqueo != null && bloqueo.isKeyguardLocked()) {
            raiz.setVisibility(View.INVISIBLE);
            return;
        }

        titulo.setTextSize(filtro == null ? 28 : 24);
        titulo.setText(filtro == null ? "Agenda" : WidgetsAgenda.nombre(filtro));
        verTodo.setVisibility(filtro == null ? View.GONE : View.VISIBLE);
        Calendar cal = Calendar.getInstance();
        SimpleDateFormat formato = new SimpleDateFormat("EEEE d 'de' MMMM",ES);
        for (int i = 0; i < dias.length; i++) {
            String nombre = formato.format(cal.getTime());
            if (i == dia) fecha.setText((i == 0 ? "Hoy · " : "") + Character.toUpperCase(nombre.charAt(0)) + nombre.substring(1));
            String corto = DIA[(cal.get(Calendar.DAY_OF_WEEK) + 5) % 7];
            SpannableString rotulo = new SpannableString(corto + "\n" + cal.get(Calendar.DAY_OF_MONTH));
            rotulo.setSpan(new RelativeSizeSpan(.75f),0,corto.length(),0);
            Button b = dias[i];
            b.setText(rotulo);
            b.setContentDescription((i == 0 ? "Hoy, " : "") + nombre);
            b.setSelected(i == dia);
            b.setTextColor(i == dia ? FONDO : TEXTO);
            b.setBackground(fondo(i == dia ? MENTA : FONDO));
            cal.add(Calendar.DAY_OF_MONTH,1);
        }
        AgendaTelefono.Dia datos = AgendaTelefono.dia(this,dia);
        editar.setText(datos == null ? "Abrir agenda" : "Editar agenda");
        filas.cargar(datos);
        raiz.setVisibility(View.VISIBLE);
        // Actualizar tanto la siguiente cita como las fechas si se cruza la medianoche.
        raiz.postDelayed(actualizar,60000 - System.currentTimeMillis() % 60000);
    }

    private static int grupo(AgendaTelefono.Fila f) {
        if (f.hecha) return 4;
        if (f.hora.isEmpty()) return 3;
        if (f.hora.compareTo("12:00") < 0) return 0;
        return f.hora.compareTo("19:00") < 0 ? 1 : 2;
    }

    private final class Filas extends BaseAdapter {
        private final List<Object> datos = new ArrayList<>();
        private final int[] cuenta = new int[GRUPOS.length];
        private AgendaTelefono.Fila destacada;

        void cargar(AgendaTelefono.Dia agenda) {
            datos.clear();
            destacada = null;
            if (agenda == null) {
                datos.add("Abre tu agenda para actualizar los días de este teléfono.");
            } else {
                List<AgendaTelefono.Fila> visibles = filtro == null ? agenda.filas : WidgetsAgenda.filas(agenda,filtro);
                String cama = "sueno".equals(filtro) ? WidgetsAgenda.horaCama(AgendaRapidaActivity.this) : "";
                if (!cama.isEmpty()) datos.add("Acostarse · " + cama);
                else if (filtro != null && visibles.isEmpty()) datos.add("Sin actividades para esta fecha.");
                String ahora = new SimpleDateFormat("HH:mm", Locale.US).format(new java.util.Date());
                for (int i = 0; i < GRUPOS.length; i++) {
                    cuenta[i] = 0;
                    for (AgendaTelefono.Fila f : visibles) {
                        if (grupo(f) != i) continue;
                        if (cuenta[i]++ == 0) datos.add(i);
                        if (destacada == null && i < 3 && (dia > 0 || f.activa() || f.hora.compareTo(ahora) > 0))
                            destacada = f;
                        if ((plegados & 1 << i) == 0) datos.add(f);
                    }
                    if (i < 3 && cuenta[i] == 0) datos.add(i);
                }
            }
            notifyDataSetChanged();
        }

        @Override public int getCount() { return datos.size(); }
        @Override public Object getItem(int i) { return datos.get(i); }
        @Override public long getItemId(int i) { return i; }
        @Override public int getViewTypeCount() { return 3; }
        @Override public int getItemViewType(int i) {
            Object o = getItem(i);
            return o instanceof Integer ? 0 : o instanceof String ? 1 : 2;
        }
        @Override public boolean areAllItemsEnabled() { return false; }
        @Override public boolean isEnabled(int i) {
            Object o = getItem(i);
            return o instanceof Integer && cuenta[(Integer) o] != 0;
        }

        @Override public View getView(int i, View v, ViewGroup padre) {
            Object o = getItem(i);
            if (o instanceof String) {
                TextView aviso = texto((String)o,17,SUAVE);
                aviso.setPadding(0,dp(22),0,0);
                return aviso;
            }
            if (o instanceof Integer) {
                int k = (Integer)o;
                boolean abierto = (plegados & 1 << k) == 0;
                LinearLayout cabecera = (LinearLayout)v;
                if (cabecera == null) {
                    cabecera = fila();
                    cabecera.setMinimumHeight(dp(48));
                    cabecera.addView(texto("",15,MENTA),peso());
                    cabecera.addView(texto("",16,SUAVE));
                    ViewCompat.setAccessibilityHeading(cabecera,true);
                }
                String nombre = getString(GRUPOS[k]);
                ((TextView) cabecera.getChildAt(0)).setText(nombre);
                ((TextView) cabecera.getChildAt(1)).setText(cuenta[k] == 0 ? "—" : cuenta[k] + (abierto ? "  −" : "  +"));
                cabecera.setContentDescription(nombre + ", " + cuenta[k] +
                        (cuenta[k] == 0 ? " actividades" : abierto ? ", contraer" : ", expandir"));
                return cabecera;
            }
            AgendaTelefono.Fila f = (AgendaTelefono.Fila)o;
            LinearLayout ficha = (LinearLayout)v;
            if (ficha == null) {
                ficha = columna();
                ficha.setPadding(dp(12),dp(11),dp(12),dp(11));
                ficha.addView(texto("",17,TEXTO));
                TextView detalle = texto("",14,SUAVE);
                detalle.setPadding(0,dp(3),0,0);
                ficha.addView(detalle);
            }
            boolean resaltar = f == destacada;
            ficha.setBackground(resaltar ? fondo(ACTUAL) : null);
            TextView titulo = (TextView)ficha.getChildAt(0);
            titulo.setText(f.titulo);
            titulo.setTextColor(f.hecha ? SUAVE : TEXTO);
            String inicio = resaltar ? (f.activa() ? "Ahora" : dia == 0 ? "Siguiente" : "Primera") + " · " : "";
            String horario = f.hora.isEmpty() ? "" : f.horario() + " · ";
            ((TextView)ficha.getChildAt(1)).setText(inicio + horario + f.tipo);
            return ficha;
        }
    }

    private int dp(int n) { return Math.round(n * getResources().getDisplayMetrics().density); }
    private LinearLayout.LayoutParams peso() { return new LinearLayout.LayoutParams(0,AUTO,1); }
    private LinearLayout fila() {
        LinearLayout l = new LinearLayout(this);
        l.setGravity(Gravity.CENTER_VERTICAL);
        return l;
    }
    private LinearLayout columna() {
        LinearLayout l = new LinearLayout(this);
        l.setOrientation(LinearLayout.VERTICAL);
        return l;
    }
    private GradientDrawable fondo(int color) {
        GradientDrawable g = new GradientDrawable();
        g.setColor(color);
        g.setCornerRadius(dp(14));
        return g;
    }
    private TextView texto(String t, int tam, int color) {
        TextView v = new TextView(this);
        v.setText(t);
        v.setTextSize(tam);
        v.setTextColor(color);
        if (tam > 14) v.setTypeface(Typeface.create("sans-serif-medium",Typeface.NORMAL));
        return v;
    }
    private Button boton(String t, int color, int base) {
        Button b = new Button(this);
        b.setAllCaps(false);
        b.setText(t);
        b.setTextColor(color);
        b.setTextSize(15);
        b.setMinWidth(0);
        b.setMinimumWidth(0);
        b.setMinHeight(dp(48));
        b.setStateListAnimator(null);
        b.setElevation(0);
        b.setBackground(fondo(base));
        b.setPadding(dp(8),dp(8),dp(8),dp(8));
        b.setGravity(Gravity.CENTER);
        return b;
    }
}
