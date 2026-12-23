package io.github.gads4532.organizacion;

import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.content.SharedPreferences;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.os.Bundle;
import android.os.SystemClock;
import android.provider.Settings;
import android.text.InputFilter;
import android.text.InputType;
import android.view.Gravity;
import android.view.WindowManager;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;

import androidx.core.view.ViewCompat;

import java.util.Objects;

import static android.view.ViewGroup.LayoutParams.MATCH_PARENT;
import static android.view.ViewGroup.LayoutParams.WRAP_CONTENT;

/** La intercepción no da acceso a los ajustes. La espera solo cuenta con la pantalla al frente. */
public final class WhatsAppPausaActivity extends Activity {
    private static final int FONDO = 0xff101819, TEXTO = 0xfff3f4ef, MENTA = 0xffb9e2d0,
            GRIS = 0xffbecac7, PANEL = 0xff203132;
    private LinearLayout columna;
    private ScrollView panel;
    private boolean ajustes, visible, foco;
    private Button confirmar;
    private String accion, fecha, filas;
    private long inicio;
    private final Runnable reloj = this::actualizarReloj;
    private final SharedPreferences.OnSharedPreferenceChangeListener cambio = (p, k) -> {
        // Al reescribir la semana también se notifican cambios de otros días.
        if (visible && !ajustes && !isFinishing() && fecha != null && (k == null || k.equals(fecha))
                && !Objects.equals(filas,p.getString(fecha,null))) mostrar();
    };

    @Override protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE);
        LinearLayout raiz = new LinearLayout(this);
        raiz.setFitsSystemWindows(true);
        raiz.setBackgroundColor(FONDO);
        raiz.setGravity(Gravity.CENTER_HORIZONTAL);
        panel = new ScrollView(this);
        panel.setFillViewport(true);
        columna = new LinearLayout(this);
        columna.setOrientation(LinearLayout.VERTICAL);
        columna.setGravity(Gravity.CENTER_VERTICAL);
        columna.setPadding(dp(24),dp(20),dp(24),dp(28));
        panel.addView(columna,MATCH_PARENT,WRAP_CONTENT);
        raiz.addView(panel,Math.min(dp(476),getResources().getDisplayMetrics().widthPixels),MATCH_PARENT);
        setContentView(raiz);
    }

    @Override protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        setIntent(intent);
        if (visible) mostrar();
    }

    @Override protected void onResume() {
        super.onResume();
        visible = true;
        getSharedPreferences(AgendaTelefono.CANAL,MODE_PRIVATE).registerOnSharedPreferenceChangeListener(cambio);
        mostrar();
    }

    @Override protected void onPause() {
        visible = false;
        getSharedPreferences(AgendaTelefono.CANAL,MODE_PRIVATE).unregisterOnSharedPreferenceChangeListener(cambio);
        detener();
        super.onPause();
    }

    @Override public void onWindowFocusChanged(boolean tieneFoco) {
        super.onWindowFocusChanged(tieneFoco);
        foco = tieneFoco;
        if (foco) empezar(); else detener();
    }

    private void limpiar() {
        detener();
        confirmar = null;
        columna.removeAllViews();
        panel.scrollTo(0,0);
    }

    private void mostrar() {
        limpiar();
        ajustes = getIntent().getBooleanExtra("configurar", false);
        WhatsAppRegla.Estado e = WhatsAppRegla.estado(this);
        if (ajustes) configurar(e); else bloquear(e);
    }

    private void configurar(WhatsAppRegla.Estado e) {
        texto(!e.activa ? "Sin activar" : e.permiso ? "Bloqueo activo" : "Falta activar Accesibilidad",15,MENTA);
        titulo("WhatsApp");
        texto("¿Cuántas actividades de la agenda debes completar cada día?",17,TEXTO);
        EditText cantidad = selector(e.cantidad);
        texto("Hoy llevas " + e.hechas + " de " + e.total + ". Al cumplir tu meta, espera "
                + WhatsAppRegla.SEGUNDOS + " segundos y confirma una vez al día.",16,GRIS);
        if (!e.instalada)
            texto("No se encontró WhatsApp en este perfil de Android.",16,TEXTO);
        if (!e.permiso)
            texto("Para bloquear también el icono normal, activa «Bloqueo de WhatsApp» en Accesibilidad. "
                    + "Solo detecta cuándo abres WhatsApp. No lee mensajes ni guarda un historial.",16,GRIS);
        if (e.instalada) {
            String guardar = !e.permiso ? "Guardar y abrir Accesibilidad" :
                    e.activa ? "Guardar meta" : "Activar bloqueo";
            boton(guardar,true,() -> {
                String valor = cantidad.getText().toString();
                if (!valor.matches("[0-9]{1,2}") || Integer.parseInt(valor) < 1) {
                    cantidad.setError("Elige de 1 a 99");
                    return;
                }
                int n = Integer.parseInt(valor);
                WhatsAppRegla.Estado actual = WhatsAppRegla.estado(this);
                if (actual.activa && n < actual.cantidad) {
                    reducir(n);
                    return;
                }
                if (!actual.activa || n != actual.cantidad) WhatsAppRegla.activar(this,n);
                if (!actual.permiso) {
                    mostrar();
                    accesibilidad();
                } else finish();
            });
        }
        if (e.activa && e.instalada) {
            if (!e.permiso) texto("Android puede restringir este permiso. El acceso de Pausa comprueba la agenda antes de abrir WhatsApp.",15,GRIS);
            if (!PausaConfig.elegida(this,WhatsAppRegla.PAQUETE)) {
                boton("Añadir WhatsApp a Pausa",false,() -> {
                    PausaConfig.elegir(this,WhatsAppRegla.PAQUETE,true);
                    mostrar();
                });
            } else if (PausaAccesos.admite(this) && !PausaAccesos.fijados(this).contains(WhatsAppRegla.PAQUETE)) {
                boton("Fijar acceso con Pausa",false,() -> {
                    if (!PausaAccesos.fijar(this,WhatsAppRegla.PAQUETE))
                        Toast.makeText(this,"Abre WhatsApp desde Pausa.",Toast.LENGTH_LONG).show();
                });
            } else texto("Abre Pausa y elige WhatsApp para entrar por el acceso protegido.",15,GRIS);
        }
        boton("Cerrar",false,this::finish);
        if (e.activa) boton("Desactivar bloqueo",false,() -> reducir(0));
    }

    private void accesibilidad() {
        try {
            startActivity(new Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS));
        } catch (ActivityNotFoundException | SecurityException error) {
            Toast.makeText(this,"Busca «Bloqueo de WhatsApp» en Ajustes de Android, Accesibilidad.",
                    Toast.LENGTH_LONG).show();
        }
    }

    private void reducir(int nueva) {
        limpiar();
        titulo(nueva == 0 ? "¿Desactivar el bloqueo?" : "¿Bajar la meta a " + nueva + "?");
        texto("Tómate " + WhatsAppRegla.SEGUNDOS + " segundos para decidir. Si sales, conservarás tu meta.",17,GRIS);
        esperar(nueva == 0 ? "Sí, desactivar" : "Sí, bajar la meta",() -> {
            if (nueva == 0) WhatsAppRegla.desactivar(this);
            else WhatsAppRegla.activar(this,nueva);
            mostrar();
        });
        boton("Conservar mi meta",false,this::mostrar);
    }

    private void bloquear(WhatsAppRegla.Estado e) {
        fecha = e.fecha;
        filas = getSharedPreferences(AgendaTelefono.CANAL,MODE_PRIVATE).getString(fecha,null);
        texto("WhatsApp",16,MENTA);
        if (!e.activa || e.confirmada) {
            titulo("Acceso disponible");
            boton("Abrir WhatsApp",true,this::abrir);
        } else if (e.cumplida) {
            titulo("Meta de hoy cumplida");
            texto("Completaste " + e.hechas + " de " + e.cantidad + ". Quédate aquí "
                    + WhatsAppRegla.SEGUNDOS + " segundos y confirma que las hiciste.",17,GRIS);
            esperar("Confirmar y abrir WhatsApp",() -> {
                if (WhatsAppRegla.confirmar(this,e,inicio)) abrir();
                else mostrar();
            });
        } else {
            titulo("Primero, tu agenda");
            texto(e.hechas + " de " + e.cantidad + " completadas",21,MENTA);
            if (e.dia == null) {
                texto("Abre tu agenda para actualizar las actividades de hoy.",17,GRIS);
            } else if (e.total < e.cantidad) {
                int n = e.cantidad - e.total;
                texto("Añade " + (n == 1 ? "una actividad" : n + " actividades") + " más a la agenda de hoy.",17,GRIS);
            } else {
                int n = e.cantidad - e.hechas;
                texto(n == 1 ? "Te falta una actividad." : "Te faltan " + n + " actividades.",17,GRIS);
            }
            if (e.dia != null) {
                int vistas = 0;
                for (AgendaTelefono.Fila fila : e.dia.filas) {
                    if (fila.hecha) continue;
                    TextView pendiente = texto("·  " + fila.titulo,16,TEXTO);
                    pendiente.setMaxLines(2);
                    pendiente.setEllipsize(android.text.TextUtils.TruncateAt.END);
                    if (++vistas == 3) break;
                }
            }
            boton("Ir a la agenda de hoy",true,() -> {
                startActivity(new Intent(this,MainActivity.class).setAction(AgendaTelefono.ABRIR)
                        .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_SINGLE_TOP
                                | Intent.FLAG_ACTIVITY_CLEAR_TOP));
                finish();
            });
        }
        boton("Volver al inicio",false,this::volver);
    }

    private void abrir() {
        WhatsAppRegla.Estado e = WhatsAppRegla.estado(this);
        if (e.activa && !e.confirmada) {
            mostrar();
            return;
        }
        WhatsAppRegla.abrir(this);
        finish();
    }

    private void volver() {
        if (ajustes) finish();
        else WhatsAppRegla.inicio(this);
    }

    @SuppressWarnings("deprecation")
    @Override public void onBackPressed() { volver(); }

    private void esperar(String etiqueta, Runnable alConfirmar) {
        accion = etiqueta;
        confirmar = boton("",false,() -> {
            if (visible && foco && confirmar != null && confirmar.isEnabled()
                    && SystemClock.elapsedRealtime() - inicio >= WhatsAppRegla.SEGUNDOS * 1000L)
                alConfirmar.run();
        });
        detener();
        empezar();
    }

    private void empezar() {
        if (visible && foco && confirmar != null && inicio == -1) {
            inicio = SystemClock.elapsedRealtime();
            confirmar.setKeepScreenOn(true);
            actualizarReloj();
        }
    }

    private void detener() {
        inicio = -1;
        if (confirmar == null) return;
        confirmar.removeCallbacks(reloj);
        confirmar.setKeepScreenOn(false);
        confirmar.setEnabled(false);
        confirmar.setText("Espera " + WhatsAppRegla.SEGUNDOS + " s");
        estilo(confirmar,false);
    }

    private void actualizarReloj() {
        if (confirmar == null || inicio == -1) return;
        long resta = WhatsAppRegla.SEGUNDOS * 1000L - (SystemClock.elapsedRealtime() - inicio);
        if (resta > 0) {
            confirmar.setText("Espera " + ((resta + 999) / 1000) + " s");
            confirmar.postDelayed(reloj, (resta - 1) % 1000 + 1);
        } else {
            confirmar.setKeepScreenOn(false);
            confirmar.setEnabled(true);
            confirmar.setText(accion);
            estilo(confirmar,true);
        }
    }

    private EditText selector(int inicial) {
        LinearLayout fila = new LinearLayout(this);
        fila.setGravity(Gravity.CENTER);
        EditText n = new EditText(this);
        n.setContentDescription("Actividades por día");
        n.setGravity(Gravity.CENTER);
        n.setTextColor(TEXTO);
        n.setTextSize(28);
        n.setInputType(InputType.TYPE_CLASS_NUMBER);
        n.setFilters(new InputFilter[]{new InputFilter.LengthFilter(2)});
        n.setSelectAllOnFocus(true);
        n.setText(String.valueOf(inicial));
        for (int d : new int[]{-1,1}) {
            if (d == 1) fila.addView(n,new LinearLayout.LayoutParams(0,WRAP_CONTENT,1));
            Button cambio = new Button(this);
            cambio.setText(d < 0 ? "−" : "+");
            cambio.setContentDescription(d < 0 ? "Una menos" : "Una más");
            cambio.setTextSize(22);
            estilo(cambio,false);
            cambio.setOnClickListener(v -> {
                String valor = n.getText().toString();
                int actual = valor.matches("[0-9]{1,2}") ? Integer.parseInt(valor) : 0;
                n.setText(String.valueOf(Math.min(99,Math.max(1,actual+d))));
                n.selectAll();
            });
            fila.addView(cambio,dp(60),WRAP_CONTENT);
        }
        columna.addView(fila,MATCH_PARENT,WRAP_CONTENT);
        return n;
    }

    private void titulo(String valor) {
        TextView v = texto(valor,28,TEXTO);
        v.setTypeface(Typeface.create("sans-serif-medium",Typeface.NORMAL));
        ViewCompat.setAccessibilityHeading(v,true);
    }

    private TextView texto(String valor,int tam,int color) {
        TextView v = new TextView(this);
        v.setText(valor);
        v.setTextSize(tam);
        v.setTextColor(color);
        v.setLineSpacing(0,1.1f);
        v.setPadding(0,0,0,dp(14));
        columna.addView(v,MATCH_PARENT,WRAP_CONTENT);
        return v;
    }

    private Button boton(String titulo,boolean principal,Runnable hacer) {
        Button b = new Button(this);
        b.setText(titulo);
        b.setTextSize(17);
        b.setAllCaps(false);
        b.setSingleLine(false);
        b.setLetterSpacing(0);
        estilo(b,principal);
        b.setOnClickListener(v -> {
            if (visible && b.isEnabled() && b.getParent() == columna && !isFinishing()) hacer.run();
        });
        LinearLayout.LayoutParams caja = new LinearLayout.LayoutParams(MATCH_PARENT,WRAP_CONTENT);
        caja.topMargin = dp(10);
        columna.addView(b,caja);
        return b;
    }

    private void estilo(Button b,boolean principal) {
        GradientDrawable fondo = new GradientDrawable();
        fondo.setColor(principal ? MENTA : PANEL);
        fondo.setCornerRadius(dp(16));
        b.setBackground(fondo);
        b.setTextColor(principal ? FONDO : TEXTO);
        b.setPadding(dp(12),dp(10),dp(12),dp(10));
        b.setMinHeight(dp(52));
    }

    private int dp(int n) { return Math.round(n * getResources().getDisplayMetrics().density); }
}
