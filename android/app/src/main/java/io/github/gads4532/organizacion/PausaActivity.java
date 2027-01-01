package io.github.gads4532.organizacion;

import android.app.Activity;
import android.app.AlertDialog;
import android.appwidget.AppWidgetManager;
import android.content.ComponentName;
import android.content.Intent;
import android.content.pm.ResolveInfo;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.os.Build;
import android.os.Bundle;
import android.text.Editable;
import android.text.TextUtils;
import android.text.TextWatcher;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowManager;
import android.view.inputmethod.InputMethodManager;
import android.widget.BaseAdapter;
import android.widget.CheckBox;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ListView;
import android.widget.TextView;
import android.widget.Toast;

import java.text.Collator;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.Locale;
import java.util.Set;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/** Selector nativo independiente. Ni el catálogo ni la selección pasan por el WebView. */
public final class PausaActivity extends Activity {
    static final String MEDITAR = "io.github.gads4532.organizacion.MEDITAR";
    private static final int FONDO = 0xff101819, PANEL = 0xff1c292a, TEXTO = 0xfff3f4ef,
            MENTA = 0xffb9e2d0, SUAVE = 0xffbecac7;
    private static final int LLENO = ViewGroup.LayoutParams.MATCH_PARENT, AUTO = ViewGroup.LayoutParams.WRAP_CONTENT;
    private static final Locale ES = new Locale("es");
    private final ExecutorService lector = Executors.newSingleThreadExecutor();
    private final ArrayList<App> catalogo = new ArrayList<>(), visibles = new ArrayList<>();
    private Set<String> marcadas, fijados = new HashSet<>();
    private boolean permiteFijar, permiteWidget, pausaFijada;
    private boolean editar, cargando = true;
    private int revision;
    private EditText buscar;
    private TextView accion, espera, ayuda, vacio, widget, dia;
    private LinearLayout enlaces;
    private ListView lista;
    private final Filas filas = new Filas();

    private static final class App {
        final String id, nombre;
        final ResolveInfo info;
        App(ResolveInfo r, String nombre) {
            id = r.activityInfo.packageName;
            info = r;
            this.nombre = nombre;
        }
    }

    @Override protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        getWindow().setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE);
        marcadas = PausaConfig.seleccion(this);
        if (saved != null && saved.getBoolean("editar")) {
            editar = true;
            marcadas = new HashSet<>(saved.getStringArrayList("marcadas"));
        }
        LinearLayout raiz = columna();
        raiz.setBackgroundColor(FONDO);
        raiz.setFitsSystemWindows(true);
        LinearLayout cuerpo = columna();
        cuerpo.setPadding(dp(18), dp(14), dp(18), dp(10));
        raiz.addView(cuerpo, new LinearLayout.LayoutParams(LLENO, LLENO));
        setContentView(raiz);

        LinearLayout cab = fila();
        cab.addView(PausaVista.personaje(this), new LinearLayout.LayoutParams(dp(46),dp(46)));
        TextView titulo = texto("Pausa",26,TEXTO,true);
        titulo.setPadding(dp(12),0,dp(4),0);
        cab.addView(titulo, new LinearLayout.LayoutParams(0,AUTO,1));
        espera = boton("",false);
        espera.setOnClickListener(v -> elegirTiempo());
        cab.addView(espera);
        cuerpo.addView(cab);

        // El segundo icono del teléfono también da acceso a Organización Personal.
        // La pantalla previa de cada app se mantiene separada de estos controles.
        enlaces = columna();
        enlaces.setPadding(0, dp(10), 0, dp(4));
        dia = enlace("", AgendaTelefono.ABRIR);
        dia.setTextColor(TEXTO);
        enlaces.addView(dia, new LinearLayout.LayoutParams(LLENO,AUTO));
        LinearLayout opciones = fila();
        LinearLayout.LayoutParams izquierda = new LinearLayout.LayoutParams(0,AUTO,1.15f);
        izquierda.rightMargin = dp(8);
        opciones.addView(enlace("Avisos y widgets", AbrirAgendaActivity.ABRIR), izquierda);
        opciones.addView(enlace("Meditación", MEDITAR), new LinearLayout.LayoutParams(0,AUTO,1));
        LinearLayout.LayoutParams acciones = new LinearLayout.LayoutParams(LLENO,AUTO);
        acciones.topMargin = dp(8);
        enlaces.addView(opciones,acciones);
        cuerpo.addView(enlaces,new LinearLayout.LayoutParams(LLENO,AUTO));
        ayuda = texto("",15,SUAVE,false);
        ayuda.setPadding(0,dp(16),0,dp(14));
        cuerpo.addView(ayuda);
        buscar = new EditText(this);
        buscar.setTextColor(TEXTO);
        buscar.setHintTextColor(SUAVE);
        buscar.setHint("Buscar aplicación");
        buscar.setTextSize(16);
        buscar.setSingleLine();
        buscar.setMinHeight(dp(48));
        buscar.setBackground(fondo(PANEL,14));
        buscar.setPadding(dp(14),0,dp(14),0);
        buscar.addTextChangedListener(new TextWatcher() {
            public void afterTextChanged(Editable s) { filtrar(); }
            public void beforeTextChanged(CharSequence s,int a,int b,int n) {}
            public void onTextChanged(CharSequence s,int a,int b,int n) {}
        });
        cuerpo.addView(buscar, new LinearLayout.LayoutParams(LLENO,AUTO));

        FrameLayout centro = new FrameLayout(this);
        cuerpo.addView(centro,new LinearLayout.LayoutParams(LLENO,0,1));
        lista = new ListView(this);
        lista.setDivider(null);
        lista.setItemsCanFocus(true);
        lista.setAdapter(filas);
        centro.addView(lista, new FrameLayout.LayoutParams(LLENO,LLENO));
        vacio = texto("",17,SUAVE,false);
        vacio.setGravity(Gravity.CENTER);
        centro.addView(vacio, new FrameLayout.LayoutParams(LLENO,LLENO));
        lista.setEmptyView(vacio);

        widget = boton("",false);
        widget.setOnClickListener(v -> anadirAlInicio());
        cuerpo.addView(widget, new LinearLayout.LayoutParams(LLENO,AUTO));
        accion = boton("",true);
        accion.setOnClickListener(v -> {
            if (editar) {
                PausaConfig.guardar(this, marcadas);
                ocultarTeclado();
                buscar.setText("");
            }
            editar = !editar;
            pintar();
            lista.setSelection(0);
        });
        LinearLayout.LayoutParams pie = new LinearLayout.LayoutParams(LLENO,AUTO);
        pie.topMargin = dp(10);
        cuerpo.addView(accion,pie);
        if (editar) buscar.setText(saved.getString("busqueda",""));
        pintar();
    }

    @Override protected void onResume() {
        super.onResume();
        permiteWidget = InicioTelefono.admiteWidgets(this);
        permiteFijar = InicioTelefono.admiteAccesos(this);
        pausaFijada = permiteFijar && InicioTelefono.fijados(this).contains("pausa");
        fijados = PausaAccesos.fijados(this);
        if (!editar) marcadas = PausaConfig.seleccion(this);
        pintar();
        int carga = ++revision;
        lector.execute(() -> {
            ArrayList<App> apps = new ArrayList<>();
            Set<String> excluidas = PausaConfig.reservadas(this);
            for (ResolveInfo info : getPackageManager().queryIntentActivities(PausaConfig.lanzables(), 0)) {
                if (!PausaConfig.admite(info.activityInfo,excluidas)) continue;
                excluidas.add(info.activityInfo.packageName);
                CharSequence nombre = info.loadLabel(getPackageManager());
                apps.add(new App(info,nombre == null ? info.activityInfo.packageName :
                        nombre.toString().replaceAll("[\\r\\n\\t]"," ").trim()));
            }
            Collator orden = Collator.getInstance(ES);
            apps.sort((a,b) -> orden.compare(a.nombre,b.nombre));
            runOnUiThread(() -> {
                if (isDestroyed() || isFinishing() || revision != carga) return;
                catalogo.clear();
                catalogo.addAll(apps);
                cargando = false;
                pintar();
            });
        });
    }

    @Override protected void onSaveInstanceState(Bundle b) {
        b.putBoolean("editar",editar);
        b.putStringArrayList("marcadas",new ArrayList<>(marcadas));
        b.putString("busqueda",buscar.getText().toString());
        super.onSaveInstanceState(b);
    }

    @Override protected void onDestroy() {
        lector.shutdownNow();
        super.onDestroy();
    }

    @SuppressWarnings("deprecation")
    @Override public void onBackPressed() {
        if (!editar) { super.onBackPressed(); return; }
        ocultarTeclado();
        marcadas = PausaConfig.seleccion(this);
        editar = false;
        buscar.setText("");
        pintar();
    }

    private void ocultarTeclado() {
        getSystemService(InputMethodManager.class).hideSoftInputFromWindow(buscar.getWindowToken(),0);
        buscar.clearFocus();
    }

    private boolean compacta() {
        return getResources().getConfiguration().screenHeightDp < 450;
    }

    private TextView enlace(String titulo, String destino) {
        TextView b = boton(titulo,false);
        b.setPadding(dp(6),dp(6),dp(6),dp(6));
        b.setOnClickListener(v -> startActivity(new Intent(this, MainActivity.class).setAction(destino)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_SINGLE_TOP | Intent.FLAG_ACTIVITY_CLEAR_TOP)));
        return b;
    }

    private void pintar() {
        enlaces.setVisibility(editar ? View.GONE : View.VISIBLE);
        String fecha = new java.text.SimpleDateFormat("EEEE d 'de' MMMM",ES).format(new java.util.Date());
        dia.setText("Agenda · " + fecha + "  ›");
        int s = PausaConfig.segundos(this);
        espera.setText(s + " s  ▾");
        espera.setContentDescription("Duración de la pausa, " + s + " segundos");
        buscar.setVisibility(editar ? View.VISIBLE : View.GONE);
        accion.setText(editar ? "Guardar selección" : marcadas.isEmpty() ? "Elegir aplicaciones" : "Editar aplicaciones");
        ayuda.setText(editar ? "Elige qué aplicaciones abrir con una pausa." :
                marcadas.isEmpty() ? "Elige las aplicaciones que quieras abrir desde Pausa." :
                permiteFijar ? "Sustituye el icono original por el acceso con pausa. Si usas el original, la app se abrirá directamente." :
                permiteWidget ? "Abre tus aplicaciones desde aquí o desde el widget Pausa. Los iconos originales abren la app directamente." :
                "Abre tus aplicaciones desde Pausa. Los iconos originales abren la app directamente.");
        ayuda.setVisibility(compacta() ? View.GONE : View.VISIBLE);
        widget.setVisibility(!editar && !compacta() && (!permiteWidget || !marcadas.isEmpty()) ? View.VISIBLE : View.GONE);
        widget.setText(permiteWidget ? "Añadir widget de Pausa" : !permiteFijar ? "Añadir Agenda a Ajustes rápidos" :
                pausaFijada ? "Pausa ya está en el inicio" : "Añadir Pausa al inicio");
        widget.setEnabled(permiteWidget || !pausaFijada);
        filtrar();
    }

    private void filtrar() {
        if (lista == null) return;
        String q = buscar.getText().toString().trim().toLowerCase(ES);
        visibles.clear();
        for (App app : catalogo) {
            if (editar ? app.nombre.toLowerCase(ES).contains(q) : marcadas.contains(app.id))
                visibles.add(app);
        }
        vacio.setText(cargando ? "Buscando aplicaciones…" : editar ? "Sin resultados" :
                "Desde estos accesos, la app solo se abre al pulsar «Continuar».");
        filas.notifyDataSetChanged();
    }

    private void elegirTiempo() {
        int[] tiempos = PausaConfig.TIEMPOS;
        String[] opciones = new String[tiempos.length];
        int sel = 0;
        for (int i = 0; i < tiempos.length; i++) {
            opciones[i] = tiempos[i] + " segundos";
            if (tiempos[i] == PausaConfig.segundos(this)) sel = i;
        }
        new AlertDialog.Builder(this).setTitle("Duración de la pausa")
                .setSingleChoiceItems(opciones,sel,(d,i) -> {
                    PausaConfig.segundos(this,tiempos[i]);
                    d.dismiss();
                    pintar();
                }).setNegativeButton("Cancelar",null).show();
    }

    private void anadirAlInicio() {
        if (permiteWidget && Build.VERSION.SDK_INT >= 26) {
            AppWidgetManager m = getSystemService(AppWidgetManager.class);
            try {
                if (m != null && m.requestPinAppWidget(new ComponentName(this,PausaWidget.class),null,null)) return;
            } catch (RuntimeException ignored) { }
            // Si el lanzador rechaza la petición, ofrecer la alternativa. La persona
            // decide si también quiere solicitar el acceso o el ajuste rápido.
            permiteWidget = false;
            pintar();
            aviso("El inicio no pudo colocar el widget.");
        } else if (permiteFijar) {
            if (!pausaFijada && !InicioTelefono.fijar(this, "pausa"))
                aviso("Abre Pausa desde tu lista de aplicaciones.");
            pausaFijada = InicioTelefono.fijados(this).contains("pausa");
            pintar();
        } else if (!AgendaTileService.solicitar(this)) {
            aviso(getString(R.string.agenda_tile_manual));
        }
    }
    private void aviso(String t) { Toast.makeText(this,t,Toast.LENGTH_LONG).show(); }

    private final class Filas extends BaseAdapter {
        @Override public int getCount() { return visibles.size(); }
        @Override public App getItem(int i) { return visibles.get(i); }
        @Override public long getItemId(int i) { return i; }
        @Override public int getViewTypeCount() { return 2; }
        @Override public int getItemViewType(int i) { return editar ? 1 : 0; }

        @Override public View getView(int i, View anterior, ViewGroup padre) {
            App app = getItem(i);
            LinearLayout linea;
            if (anterior == null) {
                linea = fila();
                linea.setPadding(0,dp(7),0,dp(7));
                LinearLayout abrir = fila();
                abrir.setMinimumHeight(dp(54));
                abrir.setPadding(dp(2),0,dp(6),0);
                abrir.addView(new ImageView(PausaActivity.this),new LinearLayout.LayoutParams(dp(38),dp(38)));
                TextView nombre = texto("",16,TEXTO,true);
                nombre.setMaxLines(2);
                nombre.setEllipsize(TextUtils.TruncateAt.END);
                nombre.setPadding(dp(12),0,0,0);
                abrir.addView(nombre,new LinearLayout.LayoutParams(0,AUTO,1));
                linea.addView(abrir, new LinearLayout.LayoutParams(0,AUTO,1));
                if (editar) {
                    CheckBox marca = new CheckBox(PausaActivity.this);
                    marca.setClickable(false);
                    marca.setFocusable(false);
                    marca.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
                    linea.addView(marca);
                } else linea.addView(boton("",false));
            } else linea = (LinearLayout) anterior;
            LinearLayout abrir = (LinearLayout) linea.getChildAt(0);
            ((ImageView) abrir.getChildAt(0)).setImageDrawable(app.info.loadIcon(getPackageManager()));
            ((TextView) abrir.getChildAt(1)).setText(app.nombre);
            if (editar) {
                CheckBox marca = (CheckBox) linea.getChildAt(1);
                marca.setChecked(marcadas.contains(app.id));
                linea.setFocusable(true);
                linea.setContentDescription(app.nombre + (marca.isChecked() ? ", seleccionada" : ", sin seleccionar"));
                linea.setOnClickListener(v -> {
                    if (!marcadas.remove(app.id)) marcadas.add(app.id);
                    marca.setChecked(marcadas.contains(app.id));
                    linea.setContentDescription(app.nombre + (marca.isChecked() ? ", seleccionada" : ", sin seleccionar"));
                    accion.setText(marcadas.isEmpty() ? "Guardar selección" : "Guardar selección (" + marcadas.size() + ")");
                });
            } else {
                abrir.setFocusable(true);
                abrir.setContentDescription("Abrir " + app.nombre + " con pausa");
                abrir.setOnClickListener(v -> startActivity(PausaAccesos.pausa(PausaActivity.this,app.id)));
                TextView fijar = (TextView) linea.getChildAt(1);
                fijar.setVisibility(permiteFijar ? View.VISIBLE : View.GONE);
                boolean fijado = fijados.contains(app.id);
                fijar.setText(fijado ? "En inicio" : "+ Inicio");
                fijar.setContentDescription((fijado ? "Volver a añadir " : "Añadir ") + app.nombre + " a inicio con pausa");
                fijar.setOnClickListener(v -> {
                    if (!PausaAccesos.fijar(PausaActivity.this,app.id))
                        aviso("No se pudo fijar el acceso. Abre la aplicación desde Pausa.");
                });
            }
            return linea;
        }
    }

    private int dp(int n) { return Math.round(n * getResources().getDisplayMetrics().density); }
    private GradientDrawable fondo(int color, int radio) {
        GradientDrawable g = new GradientDrawable();
        g.setColor(color);
        g.setCornerRadius(dp(radio));
        return g;
    }
    private LinearLayout columna() {
        LinearLayout l = new LinearLayout(this);
        l.setOrientation(LinearLayout.VERTICAL);
        return l;
    }
    private LinearLayout fila() {
        LinearLayout l = new LinearLayout(this);
        l.setGravity(Gravity.CENTER_VERTICAL);
        return l;
    }
    private TextView texto(String t, int sp, int color, boolean fuerte) {
        TextView v = new TextView(this);
        v.setText(t);
        v.setTextSize(sp);
        v.setTextColor(color);
        v.setTypeface(Typeface.create(fuerte ? "sans-serif-medium" : "sans-serif",Typeface.NORMAL));
        return v;
    }
    private TextView boton(String t, boolean principal) {
        android.widget.Button b = new android.widget.Button(this);
        b.setAllCaps(false);
        b.setText(t);
        b.setTextSize(15);
        b.setTextColor(principal ? FONDO : MENTA);
        b.setMinimumWidth(dp(48));
        b.setMinWidth(dp(48));
        b.setMinHeight(dp(48));
        b.setGravity(Gravity.CENTER);
        b.setPadding(dp(14),dp(9),dp(14),dp(9));
        b.setElevation(0);
        b.setStateListAnimator(null);
        b.setBackground(new android.graphics.drawable.RippleDrawable(
                android.content.res.ColorStateList.valueOf(0x33759289),
                fondo(principal ? MENTA : PANEL,16),null));
        return b;
    }
}
