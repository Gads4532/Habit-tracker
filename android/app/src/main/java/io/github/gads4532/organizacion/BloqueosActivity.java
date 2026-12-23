package io.github.gads4532.organizacion;

import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.content.pm.ResolveInfo;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.os.Bundle;
import android.provider.Settings;
import android.text.Editable;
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

import java.text.Collator;
import java.text.Normalizer;
import java.util.ArrayList;
import java.util.Locale;
import java.util.Set;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

import static android.view.ViewGroup.LayoutParams.MATCH_PARENT;
import static android.view.ViewGroup.LayoutParams.WRAP_CONTENT;

/** Selector local de reglas. El catálogo del teléfono nunca pasa al WebView. */
public final class BloqueosActivity extends Activity {
    private static final int FONDO = 0xff101819, TEXTO = 0xfff3f4ef, MENTA = 0xffb9e2d0,
            GRIS = 0xffbecac7, PANEL = 0xff203132;
    private static final Locale ES = new Locale("es");
    private final ExecutorService lector = Executors.newSingleThreadExecutor();
    private final ArrayList<App> catalogo = new ArrayList<>(), visibles = new ArrayList<>();
    private final Filas filas = new Filas();
    private EditText buscar;
    private TextView vacio;
    private Button permiso;
    private ListView lista;
    private int revision;

    private static final class App {
        final String paquete, nombre, resumen, clave;
        App(String paquete, String nombre, String resumen) {
            this.paquete = paquete;
            this.nombre = nombre;
            this.resumen = resumen;
            clave = normalizar(nombre + " " + paquete);
        }
    }

    private static String normalizar(String s) {
        return Normalizer.normalize(s.trim().toLowerCase(ES), Normalizer.Form.NFD)
                .replaceAll("\\p{M}+", "");
    }

    @Override protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE);
        getWindow().setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_STATE_HIDDEN
                | WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE);
        LinearLayout raiz = new LinearLayout(this);
        raiz.setBackgroundColor(FONDO);
        raiz.setFitsSystemWindows(true);
        raiz.setGravity(Gravity.CENTER_HORIZONTAL);
        LinearLayout panel = new LinearLayout(this);
        panel.setOrientation(LinearLayout.VERTICAL);
        panel.setPadding(dp(18), dp(12), dp(18), dp(8));
        raiz.addView(panel, Math.min(dp(560), getResources().getDisplayMetrics().widthPixels), MATCH_PARENT);
        setContentView(raiz);

        LinearLayout cabecera = new LinearLayout(this);
        cabecera.setGravity(Gravity.CENTER_VERTICAL);
        TextView titulo = texto("Bloqueos", 26, TEXTO);
        titulo.setTypeface(Typeface.DEFAULT_BOLD);
        cabecera.addView(titulo, new LinearLayout.LayoutParams(0, WRAP_CONTENT, 1));
        Button cerrar = boton("Cerrar");
        cerrar.setOnClickListener(v -> finish());
        cabecera.addView(cerrar);
        panel.addView(cabecera, MATCH_PARENT, WRAP_CONTENT);
        TextView ayuda = texto("Elige una aplicación para configurar su bloqueo.", 15, GRIS);
        ayuda.setPadding(0, dp(4), 0, dp(12));
        panel.addView(ayuda, MATCH_PARENT, WRAP_CONTENT);

        permiso = boton("");
        permiso.setVisibility(View.GONE);
        panel.addView(permiso, MATCH_PARENT, WRAP_CONTENT);

        buscar = new EditText(this);
        buscar.setId(android.R.id.input);
        buscar.setHint("Buscar aplicación");
        buscar.setHintTextColor(GRIS);
        buscar.setTextColor(TEXTO);
        buscar.setTextSize(16);
        buscar.setSingleLine();
        buscar.setMinHeight(dp(48));
        buscar.setPadding(dp(14), 0, dp(14), 0);
        GradientDrawable fondo = new GradientDrawable();
        fondo.setColor(PANEL);
        fondo.setCornerRadius(dp(14));
        buscar.setBackground(fondo);
        buscar.addTextChangedListener(new TextWatcher() {
            @Override public void beforeTextChanged(CharSequence s, int a, int b, int n) {}
            @Override public void onTextChanged(CharSequence s, int a, int b, int n) {}
            @Override public void afterTextChanged(Editable s) { filtrar(); }
        });
        panel.addView(buscar, MATCH_PARENT, WRAP_CONTENT);

        lista = new ListView(this);
        lista.setId(android.R.id.list);
        lista.setAdapter(filas);
        lista.setOnItemClickListener((parent, row, pos, id) -> configurar(filas.getItem(pos).paquete));
        panel.addView(lista, new LinearLayout.LayoutParams(MATCH_PARENT, 0, 1));
        vacio = texto("Buscando aplicaciones…", 16, GRIS);
        vacio.setId(android.R.id.empty);
        vacio.setGravity(Gravity.CENTER);
        panel.addView(vacio, new LinearLayout.LayoutParams(MATCH_PARENT, 0, 1));
        lista.setEmptyView(vacio);
    }

    @Override protected void onResume() {
        super.onResume();
        cargar();
    }

    private void cargar() {
        int carga = ++revision;
        lector.execute(() -> {
            ArrayList<App> apps = new ArrayList<>();
            Set<String> excluir = PausaConfig.reservadas(this);
            try {
                for (ResolveInfo r : getPackageManager().queryIntentActivities(PausaConfig.lanzables(), 0)) {
                    if (!PausaConfig.admite(r.activityInfo, excluir)) continue;
                    String paquete = r.activityInfo.packageName;
                    excluir.add(paquete);
                    CharSequence etiqueta = r.loadLabel(getPackageManager());
                    String nombre = etiqueta == null ? "" : etiqueta.toString().replaceAll("[\\r\\n\\t]", " ").trim();
                    apps.add(new App(paquete, nombre.isEmpty() ? paquete : nombre, Bloqueos.resumen(this, paquete)));
                }
            } catch (SecurityException ignored) { /* El perfil puede restringir las consultas. */ }
            Collator orden = Collator.getInstance(ES);
            apps.sort((a,b) -> {
                int grupo = Boolean.compare(a.resumen.isEmpty(), b.resumen.isEmpty());
                return grupo != 0 ? grupo : orden.compare(a.nombre, b.nombre);
            });
            boolean requiereUso = apps.stream().anyMatch(a -> !a.resumen.isEmpty()
                    && new Bloqueos(this, a.paquete).conUso());
            runOnUiThread(() -> {
                if (isFinishing() || isDestroyed() || carga != revision) return;
                catalogo.clear();
                catalogo.addAll(apps);
                boolean reglas = !apps.isEmpty() && !apps.get(0).resumen.isEmpty();
                boolean servicio = reglas && !WhatsAppServicio.conectado();
                permiso.setVisibility(servicio || (requiereUso && !UsoDiario.permitido(this)) ? View.VISIBLE : View.GONE);
                permiso.setText(servicio ? "Activar el bloqueo en Accesibilidad" : "Permitir acceso de uso");
                permiso.setOnClickListener(v -> ajustes(servicio));
                filtrar();
            });
        });
    }

    @Override protected void onDestroy() {
        lector.shutdownNow();
        super.onDestroy();
    }

    private void filtrar() {
        String q = normalizar(buscar.getText().toString());
        visibles.clear();
        for (App app : catalogo) if (app.clave.contains(q)) visibles.add(app);
        vacio.setText(catalogo.isEmpty() ? "No hay aplicaciones disponibles." : "Sin coincidencias.");
        filas.notifyDataSetChanged();
        lista.setSelection(0);
    }

    private void configurar(String paquete) {
        if (PausaConfig.destino(this, paquete) == null) {
            Toast.makeText(this, "Esta aplicación ya no está disponible.", Toast.LENGTH_SHORT).show();
            cargar();
            return;
        }
        // El selector solo abre la configuración interna. Nunca inicia la aplicación elegida.
        startActivity(new Intent(this, WhatsAppPausaActivity.class)
                .putExtra("configurar", true).putExtra("paquete", paquete));
    }

    private void ajustes(boolean servicio) {
        try {
            startActivity(new Intent(servicio ? Settings.ACTION_ACCESSIBILITY_SETTINGS : Settings.ACTION_USAGE_ACCESS_SETTINGS));
        } catch (ActivityNotFoundException | SecurityException error) {
            String nombre = servicio ? "Accesibilidad" : "Acceso de uso";
            Toast.makeText(this, "Busca " + nombre + " en los ajustes de Android.", Toast.LENGTH_LONG).show();
        }
    }

    private final class Filas extends BaseAdapter {
        @Override public int getCount() { return visibles.size(); }
        @Override public App getItem(int i) { return visibles.get(i); }
        @Override public long getItemId(int i) { return i; }

        @Override public View getView(int i, View convertView, ViewGroup parent) {
            LinearLayout fila = (LinearLayout)convertView;
            if (fila == null) {
                fila = new LinearLayout(BloqueosActivity.this);
                fila.setGravity(Gravity.CENTER_VERTICAL);
                fila.setPadding(dp(4), dp(12), dp(8), dp(12));
                fila.setMinimumHeight(dp(56));
                LinearLayout datos = new LinearLayout(BloqueosActivity.this);
                datos.setOrientation(LinearLayout.VERTICAL);
                TextView titulo = texto("", 17, TEXTO), regla = texto("", 15, MENTA);
                titulo.setId(android.R.id.text1);
                regla.setId(android.R.id.text2);
                datos.addView(titulo);
                datos.addView(regla);
                fila.addView(datos, new LinearLayout.LayoutParams(0, WRAP_CONTENT, 1));
                TextView flecha = texto("›", 24, GRIS);
                flecha.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
                fila.addView(flecha);
            }
            App app = getItem(i);
            TextView titulo = fila.findViewById(android.R.id.text1), regla = fila.findViewById(android.R.id.text2);
            titulo.setText(app.nombre);
            regla.setText(app.resumen);
            regla.setVisibility(app.resumen.isEmpty() ? View.GONE : View.VISIBLE);
            return fila;
        }
    }

    private Button boton(String s) {
        Button b = new Button(this, null, android.R.attr.borderlessButtonStyle);
        b.setText(s);
        b.setAllCaps(false);
        b.setTextSize(15);
        b.setTextColor(MENTA);
        b.setMinHeight(dp(48));
        return b;
    }

    private TextView texto(String s, int tamano, int color) {
        TextView t = new TextView(this);
        t.setText(s);
        t.setTextSize(tamano);
        t.setTextColor(color);
        return t;
    }

    private int dp(int n) { return Math.round(n * getResources().getDisplayMetrics().density); }
}
