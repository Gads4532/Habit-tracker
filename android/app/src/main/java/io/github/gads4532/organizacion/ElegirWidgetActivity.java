package io.github.gads4532.organizacion;

import android.app.Activity;
import android.appwidget.AppWidgetHost;
import android.appwidget.AppWidgetManager;
import android.appwidget.AppWidgetProviderInfo;
import android.content.ComponentName;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.os.Build;
import android.os.Bundle;
import android.text.Editable;
import android.text.InputType;
import android.text.TextUtils;
import android.text.TextWatcher;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowManager;
import android.widget.BaseAdapter;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ListView;
import android.widget.TextView;
import android.widget.Toast;

import java.text.Normalizer;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;

/** Selector local. Solo Android y el proveedor elegido participan en la vinculación. */
public final class ElegirWidgetActivity extends Activity {
    private static final int VINCULAR = 1, CONFIGURAR = 2;
    private static final String ID = AppWidgetManager.EXTRA_APPWIDGET_ID;
    private static final int FONDO = 0xff101819, PANEL = 0xff1c292a, TEXTO = 0xfff3f4ef,
            MENTA = 0xffb9e2d0, SUAVE = 0xffb9c9c5;
    private static final int LLENO = ViewGroup.LayoutParams.MATCH_PARENT, AUTO = ViewGroup.LayoutParams.WRAP_CONTENT;
    private final List<Opcion> opciones = new ArrayList<>();
    private final List<Opcion> visibles = new ArrayList<>();
    private AppWidgetManager manager;
    private AppWidgetHost host;
    private EditText buscar;
    private String sesion;
    private ComponentName proveedor;
    private int pendiente, paso;

    @Override protected void onCreate(Bundle estado) {
        super.onCreate(estado);
        setResult(RESULT_CANCELED);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE);
        getWindow().setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE
                | WindowManager.LayoutParams.SOFT_INPUT_STATE_HIDDEN);
        sesion = estado == null ? WidgetsExternos.sesion(this) : estado.getString("sesion", "");
        if (!vigente()) { finish(); return; }
        if (estado != null) {
            pendiente = estado.getInt(ID);
            paso = estado.getInt("paso");
            proveedor = estado.getParcelable("proveedor");
        }
        try {
            manager = AppWidgetManager.getInstance(this);
            host = WidgetsExternos.host(this);
            cargar();
        } catch (RuntimeException e) {
            cancelar("Android no pudo abrir el selector de widgets.");
            return;
        }
        mostrar(estado == null ? "" : estado.getString("buscar",""));
    }

    private boolean vigente() {
        return !sesion.isEmpty() && sesion.equals(WidgetsExternos.sesion(this));
    }

    @Override protected void onSaveInstanceState(Bundle estado) {
        super.onSaveInstanceState(estado);
        estado.putString("sesion",sesion);
        estado.putInt(ID,pendiente);
        estado.putInt("paso",paso);
        estado.putParcelable("proveedor",proveedor);
        if (buscar != null) estado.putString("buscar",buscar.getText().toString());
    }

    @Override protected void onResume() {
        super.onResume();
        if (isFinishing()) return;
        if (!vigente()) finish();
        else AgendaFlotante.vistaRapida(true);
    }

    @Override protected void onPause() {
        // Mantener la barra fuera del diálogo de permiso y la configuración.
        if (pendiente == 0) AgendaFlotante.vistaRapida(false);
        super.onPause();
    }

    @Override protected void onDestroy() {
        if (isFinishing()) liberar();
        super.onDestroy();
    }

    private void liberar() {
        // El cambio de cuenta elimina el host anterior y todos sus IDs pendientes.
        if (pendiente > 0 && vigente()) WidgetsExternos.descartar(this,pendiente);
        pendiente = 0;
    }

    private void cancelar(String mensaje) {
        liberar();
        if (mensaje != null) Toast.makeText(this,mensaje,Toast.LENGTH_SHORT).show();
        finish();
    }

    private void elegir(ComponentName elegido) {
        if (isFinishing() || pendiente != 0) return;
        if (!vigente()) { finish(); return; }
        try {
            proveedor = elegido;
            pendiente = host.allocateAppWidgetId();
            if (pendiente <= 0) { cancelar("Android no pudo reservar el widget."); return; }
            if (manager.bindAppWidgetIdIfAllowed(pendiente,proveedor)) {
                comprobar();
            } else {
                paso = VINCULAR;
                Intent i = new Intent(AppWidgetManager.ACTION_APPWIDGET_BIND)
                        .putExtra(ID,pendiente).putExtra(AppWidgetManager.EXTRA_APPWIDGET_PROVIDER,proveedor);
                startActivityForResult(i,paso);
            }
        } catch (RuntimeException e) {
            cancelar("Android no pudo vincular este widget.");
        }
    }

    @Override protected void onActivityResult(int solicitud, int resultado, Intent datos) {
        super.onActivityResult(solicitud,resultado,datos);
        if (isFinishing() || pendiente == 0 || solicitud != paso) return;
        if (resultado != RESULT_OK || !vigente()) { cancelar(null); return; }
        // Algunos proveedores no devuelven un Intent. Nunca se acepta un ID de sustitución.
        if (datos != null && datos.getIntExtra(ID,pendiente) != pendiente) {
            cancelar("El widget devuelto no coincide con tu elección.");
            return;
        }
        comprobar();
    }

    private void comprobar() {
        try {
            AppWidgetProviderInfo info = manager.getAppWidgetInfo(pendiente);
            if (info == null || proveedor == null || !proveedor.equals(info.provider)) {
                cancelar("El widget seleccionado ya no está disponible.");
                return;
            }
            if (info.configure != null && paso != CONFIGURAR) {
                paso = CONFIGURAR;
                host.startAppWidgetConfigureActivityForResult(this,pendiente,0,paso,null);
                return;
            }
            // El cierre de sesión puede proceder del puente web en otro hilo.
            synchronized (WidgetsExternos.class) {
                if (!vigente()) { finish(); return; }
                if (!WidgetsExternos.agregar(this,pendiente)) {
                    cancelar("No se pudo añadir. Prueba a quitar otro widget.");
                    return;
                }
                pendiente = 0;
            }
            setResult(RESULT_OK);
            finish();
        } catch (RuntimeException e) {
            cancelar("No se pudo configurar este widget.");
        }
    }

    private static String clave(String s) {
        return Normalizer.normalize(s,Normalizer.Form.NFD).replaceAll("\\p{M}+","").toLowerCase(Locale.ROOT);
    }

    private static final class Opcion {
        final ComponentName componente;
        final String nombre, detalle, indice;

        Opcion(AppWidgetProviderInfo info, PackageManager pm) {
            componente = info.provider;
            String app = componente.getPackageName();
            try { app = pm.getApplicationLabel(pm.getApplicationInfo(app,0)).toString(); }
            catch (PackageManager.NameNotFoundException ignored) {}
            String etiqueta = info.loadLabel(pm);
            nombre = TextUtils.isEmpty(etiqueta) ? app : etiqueta;
            String tam = Build.VERSION.SDK_INT >= 31 && info.targetCellWidth > 0 && info.targetCellHeight > 0
                    ? info.targetCellWidth + " × " + info.targetCellHeight : "";
            detalle = nombre.equals(app) ? tam : app + (tam.isEmpty() ? "" : " · " + tam);
            indice = clave(app + " " + nombre);
        }
    }

    private void cargar() {
        for (AppWidgetProviderInfo info : manager.getInstalledProviders()) {
            if (info == null || info.provider == null || getPackageName().equals(info.provider.getPackageName())) continue;
            if ((info.widgetCategory & AppWidgetProviderInfo.WIDGET_CATEGORY_HOME_SCREEN) == 0) continue;
            if (Build.VERSION.SDK_INT >= 28 && (info.widgetFeatures & AppWidgetProviderInfo.WIDGET_FEATURE_HIDE_FROM_PICKER) != 0) continue;
            try { opciones.add(new Opcion(info,getPackageManager())); }
            catch (RuntimeException ignored) { /* Puede haberse desinstalado mientras se cargaba la lista. */ }
        }
        opciones.sort(Comparator.comparing(o -> o.indice));
    }

    private int dp(int n) { return Math.round(n * getResources().getDisplayMetrics().density); }

    private TextView texto(String s, int tam, int color) {
        TextView t = new TextView(this);
        t.setText(s);
        t.setTextColor(color);
        t.setTextSize(tam);
        return t;
    }

    private void mostrar(String consulta) {
        LinearLayout raiz = new LinearLayout(this);
        raiz.setOrientation(LinearLayout.VERTICAL);
        raiz.setFitsSystemWindows(true);
        raiz.setBackgroundColor(FONDO);
        raiz.setGravity(Gravity.CENTER_HORIZONTAL);
        LinearLayout cuerpo = new LinearLayout(this);
        cuerpo.setOrientation(LinearLayout.VERTICAL);
        cuerpo.setPadding(dp(16),dp(10),dp(16),dp(8));
        raiz.addView(cuerpo,Math.min(dp(620),getResources().getDisplayMetrics().widthPixels),LLENO);
        LinearLayout cab = new LinearLayout(this);
        cab.setGravity(Gravity.CENTER_VERTICAL);
        TextView titulo = texto("Añadir widget",24,TEXTO);
        titulo.setTypeface(Typeface.DEFAULT_BOLD);
        cab.addView(titulo,new LinearLayout.LayoutParams(0,AUTO,1));
        Button cerrar = new Button(this);
        cerrar.setAllCaps(false);
        cerrar.setText("Cerrar");
        cerrar.setTextColor(MENTA);
        cerrar.setBackgroundColor(FONDO);
        cerrar.setOnClickListener(v -> cancelar(null));
        cab.addView(cerrar);
        cuerpo.addView(cab);
        buscar = new EditText(this);
        buscar.setHint("Buscar app o widget");
        buscar.setTextColor(TEXTO);
        buscar.setHintTextColor(SUAVE);
        buscar.setTextSize(16);
        buscar.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);
        buscar.setSingleLine();
        buscar.setMinHeight(dp(48));
        buscar.setPadding(dp(14),0,dp(14),0);
        GradientDrawable fondo = new GradientDrawable();
        fondo.setColor(PANEL);
        fondo.setCornerRadius(dp(14));
        buscar.setBackground(fondo);
        cuerpo.addView(buscar,LLENO,AUTO);
        ListView lista = new ListView(this);
        lista.setDivider(null);
        lista.setPadding(0,dp(8),0,0);
        BaseAdapter adaptador = new BaseAdapter() {
            @Override public int getCount() { return visibles.size(); }
            @Override public Opcion getItem(int i) { return visibles.get(i); }
            @Override public long getItemId(int i) { return i; }
            @Override public View getView(int i, View v, ViewGroup padre) {
                Opcion opcion = getItem(i);
                LinearLayout fila = new LinearLayout(ElegirWidgetActivity.this);
                fila.setPadding(dp(5),dp(10),dp(5),dp(10));
                fila.setGravity(Gravity.CENTER_VERTICAL);
                fila.setMinimumHeight(dp(60));
                LinearLayout bloque = new LinearLayout(ElegirWidgetActivity.this);
                bloque.setOrientation(LinearLayout.VERTICAL);
                bloque.addView(texto(opcion.nombre,17,TEXTO));
                if (!opcion.detalle.isEmpty()) bloque.addView(texto(opcion.detalle,14,SUAVE));
                fila.addView(bloque,new LinearLayout.LayoutParams(0,AUTO,1));
                TextView agregar = texto("+",24,MENTA);
                agregar.setGravity(Gravity.CENTER);
                fila.addView(agregar,dp(38),AUTO);
                return fila;
            }
        };
        lista.setAdapter(adaptador);
        lista.setOnItemClickListener((p,v,i,id) -> elegir(visibles.get(i).componente));
        cuerpo.addView(lista,new LinearLayout.LayoutParams(LLENO,0,1));
        TextView vacio = texto(opciones.isEmpty() ? "No hay widgets de otras apps disponibles."
                : "No se encontró ese widget.",16,SUAVE);
        vacio.setPadding(0,dp(22),0,0);
        cuerpo.addView(vacio);
        lista.setEmptyView(vacio);
        buscar.addTextChangedListener(new TextWatcher() {
            public void beforeTextChanged(CharSequence s,int a,int b,int n) {}
            public void onTextChanged(CharSequence s,int a,int b,int n) {}
            public void afterTextChanged(Editable s) {
                String filtro = clave(s.toString().trim());
                visibles.clear();
                for (Opcion o : opciones) if (o.indice.contains(filtro)) visibles.add(o);
                adaptador.notifyDataSetChanged();
                lista.setSelection(0);
            }
        });
        buscar.setText(consulta);
        setContentView(raiz);
    }
}
