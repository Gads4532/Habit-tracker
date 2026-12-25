package io.github.gads4532.organizacion;

import android.app.Activity;
import android.app.AlertDialog;
import android.app.TimePickerDialog;
import android.view.View;
import android.widget.CheckBox;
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
    private String accion, fecha, filas, nombre, paquete;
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
        paquete = getIntent().getStringExtra("paquete");
        if (paquete == null) paquete = WhatsAppRegla.PAQUETE;
        nombre = "WhatsApp";
        if (!WhatsAppRegla.PAQUETE.equals(paquete)) {
            try {
                nombre = getPackageManager().getApplicationLabel(getPackageManager().getApplicationInfo(paquete,0)).toString();
            } catch (android.content.pm.PackageManager.NameNotFoundException ex) { finish(); return; }
        }
        WhatsAppRegla.Estado e = WhatsAppRegla.estado(this, paquete);
        if (ajustes) configurar(e); else bloquear(e);
    }

    private void configurar(WhatsAppRegla.Estado e) {
        Bloqueos previa = new Bloqueos(this, paquete);
        boolean activa = previa.activa();
        texto(!activa ? "Sin activar" : !e.permiso ? "Falta activar Accesibilidad" :
                previa.conUso() && !UsoDiario.permitido(this) ? "Falta acceso de uso" : "Bloqueo activo",15,MENTA);
        titulo(nombre);
        if (!e.instalada || PausaConfig.reservadas(this).contains(paquete)) {
            texto("No se puede restringir esta aplicación.",16,TEXTO);
            boton("Cerrar",false,this::finish);
            return;
        }
        texto("Combina las reglas que quieras. Se bloquea el acceso si se cumple cualquiera.",16,GRIS);
        Bloqueos r = new Bloqueos(this, paquete);
        CheckBox meta = opcion("Completar actividades de Agenda", e.activa ||
                (!activa && !getIntent().hasExtra("paquete")));
        EditText cantidad = selector(e.cantidad);
        texto("Hoy llevas " + e.hechas + " de " + e.total + ". Al cumplir la meta, espera "
                + WhatsAppRegla.SEGUNDOS + " segundos y confirma una vez al día.",15,GRIS);
        detalles(meta);

        CheckBox horario = opcion("Horario semanal", r.dias != 0);
        if (r.dias == 0) r.dias = 127;
        Button dias = boton(dias(r.dias),false,() -> {});
        dias.setOnClickListener(v -> {
            boolean[] lista = new boolean[7];
            for (int i = 0; i < 7; i++) lista[i] = (r.dias & (1 << i)) != 0;
            new AlertDialog.Builder(this).setTitle("Días de inicio")
                    .setMultiChoiceItems(new String[]{"Lunes","Martes","Miércoles","Jueves","Viernes","Sábado","Domingo"},
                            lista,(dialog,i,si) -> lista[i] = si)
                    .setNegativeButton("Cancelar",null)
                    .setPositiveButton("Listo",(dialog,ok) -> {
                        int mask = 0;
                        for (int i = 0; i < 7; i++) if (lista[i]) mask |= 1 << i;
                        if (mask == 0) { aviso("Elige al menos un día."); return; }
                        r.dias = mask;
                        dias.setText(dias(mask));
                    }).show();
        });
        reloj(r,true);
        reloj(r,false);
        texto("Si cruza la medianoche, elige el día en que comienza.",15,GRIS);
        detalles(horario);

        CheckBox temporal = opcion("Bloquear durante un tiempo", r.finPausa > System.currentTimeMillis());
        int restantes = (int)Math.max(0, (r.finPausa - System.currentTimeMillis() + 59999) / 60000);
        EditText pausa = numero("Duración en minutos", restantes > 0 ? restantes : 30);
        detalles(temporal);

        CheckBox limite = opcion("Minutos al día", r.minutos > 0);
        EditText minutos = numero("Máximo de minutos", r.minutos > 0 ? r.minutos : 30);
        detalles(limite);
        CheckBox veces = opcion("Aperturas al día", r.aperturas > 0);
        EditText entradas = numero("Máximo de aperturas", r.aperturas > 0 ? r.aperturas : 5);
        detalles(veces);
        CheckBox total = opcion("Bloqueo total", r.siempre);
        texto("Impide abrir la app hasta que desactives la regla.",15,GRIS);
        detalles(total);

        TextView uso = texto("Minutos y aperturas requieren acceso de uso. Se cuentan en este teléfono desde medianoche. Sin él, el horario se revisa al abrir o cambiar de pantalla.",15,GRIS);
        Runnable informar = () -> uso.setVisibility(limite.isChecked() || veces.isChecked() || horario.isChecked()
                ? View.VISIBLE : View.GONE);
        horario.setOnClickListener(v -> informar.run());
        informar.run();
        if ((previa.conUso() || previa.dias != 0) && !UsoDiario.permitido(this))
            boton(previa.conUso() ? "Permitir acceso de uso" : "Comprobar el horario mientras uso la app",false,this::accesoUso);
        if (!e.permiso)
            texto("Activa «Bloqueo de apps» en Accesibilidad para cubrir el icono normal. Solo detecta cambios de ventana de las apps elegidas. No lee mensajes.",15,GRIS);
        Button guardar = boton("Guardar reglas",true,() -> {
            int n = valor(cantidad, meta, 99);
            int tiempo = valor(pausa, temporal, 1440);
            int min = valor(minutos, limite, 1439);
            int vecesDia = valor(entradas, veces, 999);
            if (n < 0 || tiempo < 0 || min < 0 || vecesDia < 0) return;
            if (horario.isChecked() && r.desde == r.hasta) {
                aviso("El inicio y el fin deben ser distintos.");
                return;
            }
            if (!meta.isChecked() && !temporal.isChecked() && !limite.isChecked() && !veces.isChecked()
                    && !horario.isChecked() && !total.isChecked()) {
                if (activa) reducir(null);
                else aviso("Elige al menos una regla.");
                return;
            }
            r.meta = n;
            r.siempre = total.isChecked();
            if (!horario.isChecked()) r.dias = 0;
            r.finPausa = tiempo == 0 ? 0 : (tiempo == restantes ? previa.finPausa :
                    System.currentTimeMillis() + tiempo * 60000L);
            r.minutos = min;
            r.aperturas = vecesDia;
            if (r.reduce(previa)) { reducir(r); return; }
            r.guardar(this);
            if (r.conUso() && !UsoDiario.permitido(this)) {
                mostrar();
                accesoUso();
            } else if (!e.permiso) {
                mostrar();
                accesibilidad();
            } else finish();
        });
        Runnable etiqueta = () -> guardar.setText((limite.isChecked() || veces.isChecked()) && !UsoDiario.permitido(this)
                ? "Guardar y abrir acceso de uso" : !e.permiso ? "Guardar y abrir Accesibilidad" : "Guardar reglas");
        etiqueta.run();
        for (CheckBox op : new CheckBox[]{limite,veces}) op.setOnClickListener(v -> {
            informar.run();
            etiqueta.run();
        });
        if (activa) {
            if (!PausaConfig.elegida(this,paquete)) {
                boton("Añadir " + nombre + " a Pausa",false,() -> {
                    PausaConfig.elegir(this,paquete,true);
                    mostrar();
                });
            } else if (PausaAccesos.admite(this) && !PausaAccesos.fijados(this).contains(paquete)) {
                boton("Fijar acceso con Pausa",false,() -> {
                    if (!PausaAccesos.fijar(this,paquete)) aviso("Usa el acceso desde Pausa.");
                });
            }
            boton("Desactivar bloqueo",false,() -> reducir(null));
        }
        boton("Cerrar",false,this::finish);
    }

    private CheckBox opcion(String titulo, boolean marcada) {
        CheckBox op = new CheckBox(this);
        op.setText(titulo);
        op.setTextColor(TEXTO);
        op.setTextSize(17);
        op.setMinHeight(dp(52));
        op.setChecked(marcada);
        op.setButtonTintList(android.content.res.ColorStateList.valueOf(MENTA));
        columna.addView(op,MATCH_PARENT,WRAP_CONTENT);
        return op;
    }

    private void detalles(CheckBox op) {
        int primero = columna.indexOfChild(op) + 1, fin = columna.getChildCount();
        Runnable dibujar = () -> {
            for (int i = primero; i < fin; i++)
                columna.getChildAt(i).setVisibility(op.isChecked() ? View.VISIBLE : View.GONE);
        };
        op.setOnCheckedChangeListener((btn,si) -> dibujar.run());
        dibujar.run();
    }

    private EditText numero(String titulo, int inicial) {
        EditText campo = new EditText(this);
        campo.setTextColor(TEXTO);
        campo.setInputType(InputType.TYPE_CLASS_NUMBER);
        campo.setSelectAllOnFocus(true);
        campo.setFilters(new InputFilter[]{new InputFilter.LengthFilter(4)});
        campo.setText(String.valueOf(inicial));
        campo.setContentDescription(titulo);
        campo.setMinHeight(dp(48));
        columna.addView(campo,MATCH_PARENT,WRAP_CONTENT);
        texto(titulo,14,GRIS);
        return campo;
    }

    private int valor(EditText campo, CheckBox op, int max) {
        if (!op.isChecked()) return 0;
        String s = campo.getText().toString();
        int n = s.matches("[0-9]{1,4}") ? Integer.parseInt(s) : 0;
        if (n >= 1 && n <= max) return n;
        campo.requestFocus();
        campo.setError("Elige de 1 a " + max);
        return -1;
    }

    private String dias(int mask) {
        if (mask == 127) return "Todos los días";
        if (mask == 31) return "Lunes a viernes";
        if (mask == 96) return "Fin de semana";
        String[] abrevia = {"Lu","Ma","Mi","Ju","Vi","Sá","Do"};
        StringBuilder s = new StringBuilder();
        for (int i = 0; i < 7; i++) if ((mask & (1 << i)) != 0) s.append(abrevia[i]).append(" ");
        return s.toString().trim();
    }

    private void reloj(Bloqueos r, boolean inicio) {
        String prefijo = inicio ? "Inicio · " : "Fin · ";
        Button hora = boton(prefijo + Bloqueos.hora(inicio ? r.desde : r.hasta),false,() -> {});
        hora.setOnClickListener(v -> {
            int t = inicio ? r.desde : r.hasta;
            new TimePickerDialog(this,(reloj,h,m) -> {
                int valor = h*60 + m;
                if (inicio) r.desde = valor; else r.hasta = valor;
                hora.setText(prefijo + Bloqueos.hora(valor));
            }, t / 60,t % 60,false).show();
        });
    }

    private void aviso(String msg) { Toast.makeText(this,msg,Toast.LENGTH_LONG).show(); }

    private void accesoUso() {
        try {
            startActivity(new Intent(Settings.ACTION_USAGE_ACCESS_SETTINGS));
        } catch (ActivityNotFoundException | SecurityException error) {
            aviso("Busca Acceso de uso en los ajustes de Android.");
        }
    }

    private void accesibilidad() {
        try {
            startActivity(new Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS));
        } catch (ActivityNotFoundException | SecurityException error) {
            aviso("Busca «Bloqueo de apps» en Accesibilidad.");
        }
    }

    private void reducir(Bloqueos nueva) {
        limpiar();
        boolean bajar = nueva != null && nueva.meta > 0 && nueva.meta < new Bloqueos(this, paquete).meta;
        titulo(nueva == null ? "¿Desactivar el bloqueo?" : bajar ? "¿Bajar la meta a " + nueva.meta + "?" : "¿Cambiar las reglas?");
        texto("Tómate " + WhatsAppRegla.SEGUNDOS + " segundos para decidir. Si sales, conservarás tus reglas.",17,GRIS);
        esperar(nueva == null ? "Sí, desactivar" : bajar ? "Sí, bajar la meta" : "Sí, cambiar",() -> {
            if (nueva == null) new Bloqueos(this, paquete).borrar(this);
            else nueva.guardar(this);
            mostrar();
        });
        boton("Conservar mis reglas",false,this::mostrar);
    }

    private void bloquear(WhatsAppRegla.Estado e) {
        fecha = e.fecha;
        filas = getSharedPreferences(AgendaTelefono.CANAL,MODE_PRIVATE).getString(fecha,null);
        texto(nombre,16,MENTA);
        String motivo = new Bloqueos(this, paquete).motivo(this, false);
        if (motivo != null) {
            titulo("Acceso bloqueado");
            texto(motivo,18,TEXTO);
            boton("Comprobar de nuevo",false,this::mostrar);
        } else if (!e.activa || e.confirmada) {
            titulo("Acceso disponible");
            boton("Abrir " + nombre,true,this::abrir);
        } else if (e.cumplida) {
            titulo("Meta de hoy cumplida");
            texto("Completaste " + e.hechas + " de " + e.cantidad + ". Quédate aquí "
                    + WhatsAppRegla.SEGUNDOS + " segundos y confirma que las hiciste.",17,GRIS);
            esperar("Confirmar y abrir " + nombre,() -> {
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
        if (Bloqueos.bloqueada(this, paquete, false)) {
            mostrar();
            return;
        }
        WhatsAppRegla.abrir(this, paquete);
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
