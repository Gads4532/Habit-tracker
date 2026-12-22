package io.github.gads4532.organizacion;

import android.content.Context;
import android.content.res.ColorStateList;
import android.content.res.Configuration;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.graphics.drawable.RippleDrawable;
import android.os.SystemClock;
import android.text.Layout;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.View;
import android.widget.Button;
import android.widget.FrameLayout;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

import androidx.core.view.ViewCompat;
import androidx.core.view.WindowInsetsCompat;

import static android.view.ViewGroup.LayoutParams.MATCH_PARENT;
import static android.view.ViewGroup.LayoutParams.WRAP_CONTENT;

/** Pausa de Android. No muestra datos personales ni el nombre de la app abierta. */
final class PausaVista {
    private static final int FONDO = 0xff101819, TINTA = 0xfff3f4ef, MENTA = 0xffb9e2d0;

    private PausaVista() {}

    static View personaje(Context c) {
        ImageView perfil = new ImageView(c);
        perfil.setImageResource(R.drawable.pausa_perfil);
        perfil.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
        return perfil;
    }

    static View crear(Context c, String titulo, String detalle, int segundos,
                      Runnable volver, Runnable continuar) {
        FrameLayout fondo = new FrameLayout(c);
        fondo.setBackgroundColor(FONDO);
        fondo.setClickable(true); // Los toques sobre el fondo no llegan a la app de abajo.
        fondo.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
        ViewCompat.setOnApplyWindowInsetsListener(fondo, (v, insets) -> {
            androidx.core.graphics.Insets bordes = insets.getInsets(WindowInsetsCompat.Type.systemBars()
                    | WindowInsetsCompat.Type.displayCutout());
            v.setPadding(bordes.left, bordes.top, bordes.right, bordes.bottom);
            return insets;
        });

        Configuration pantalla = c.getResources().getConfiguration();
        boolean lateral = pantalla.screenWidthDp >= 500 && pantalla.screenHeightDp < 480;
        boolean compacto = pantalla.screenHeightDp < 520;
        LinearLayout columna = new LinearLayout(c) {
            @Override protected void onMeasure(int ancho, int alto) {
                int maximo = Math.min(MeasureSpec.getSize(ancho), dp(c, lateral ? 800 : 424));
                super.onMeasure(MeasureSpec.makeMeasureSpec(maximo, MeasureSpec.EXACTLY), alto);
            }
        };
        columna.setOrientation(lateral ? LinearLayout.HORIZONTAL : LinearLayout.VERTICAL);
        columna.setGravity(Gravity.CENTER_VERTICAL);
        columna.setPadding(dp(c, 24), dp(c, 12), dp(c, 24), dp(c, 12));
        fondo.addView(columna, new FrameLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT, Gravity.CENTER));

        // Solo el encabezado se desplaza si aumenta la fuente o se gira el teléfono.
        ScrollView scroll = new ScrollView(c);
        scroll.setVerticalScrollBarEnabled(false);
        columna.addView(scroll, new LinearLayout.LayoutParams(lateral ? 0 : MATCH_PARENT, WRAP_CONTENT, 1));
        LinearLayout mensaje = new LinearLayout(c);
        mensaje.setOrientation(LinearLayout.VERTICAL);
        mensaje.setGravity(Gravity.CENTER_HORIZONTAL);
        mensaje.setPadding(0, compacto ? 0 : dp(c, 12), 0, lateral ? 0 : dp(c, 32));
        scroll.addView(mensaje, new ScrollView.LayoutParams(MATCH_PARENT, WRAP_CONTENT));
        int tam = dp(c, compacto ? 72 : 100);
        mensaje.addView(personaje(c), tam, tam);

        TextView marca = texto(c, c.getString(R.string.pausa_marca), 12, MENTA, compacto ? 8 : 16);
        marca.setLetterSpacing(.22f);
        mensaje.addView(marca);
        TextView encabezado = texto(c, titulo, compacto ? 26 : 30, TINTA, compacto ? 10 : 18);
        encabezado.setLetterSpacing(-.025f);
        ViewCompat.setAccessibilityHeading(encabezado, true);
        mensaje.addView(encabezado);
        if (detalle != null && !detalle.trim().isEmpty()) {
            TextView linea = texto(c, detalle, 17, 0xffb9c6c2, 12);
            linea.setTypeface(Typeface.DEFAULT);
            linea.setLineSpacing(0, 1.14f);
            mensaje.addView(linea);
        }

        LinearLayout acciones = new LinearLayout(c);
        acciones.setOrientation(LinearLayout.VERTICAL);
        LinearLayout.LayoutParams caja = new LinearLayout.LayoutParams(
                lateral ? 0 : MATCH_PARENT, WRAP_CONTENT, lateral ? 1 : 0);
        if (lateral) caja.setMarginStart(dp(c, 24));
        columna.addView(acciones, caja);
        Button inicio = boton(c, true);
        inicio.setText(R.string.pausa_inicio);
        inicio.setOnClickListener(v -> volver.run());
        acciones.addView(inicio, MATCH_PARENT, WRAP_CONTENT);
        Button seguir = boton(c, false);
        seguir.setOnClickListener(v -> { if (v.isEnabled()) continuar.run(); });
        LinearLayout.LayoutParams margen = new LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT);
        margen.topMargin = dp(c, 12);
        acciones.addView(seguir, margen);
        cuentaAtras(seguir, Math.max(0, segundos));
        return fondo;
    }

    private static void cuentaAtras(Button boton, int segundos) {
        long fin = SystemClock.elapsedRealtime() + segundos * 1000L;
        Runnable paso = new Runnable() {
            @Override public void run() {
                long faltan = fin - SystemClock.elapsedRealtime();
                boton.setEnabled(faltan <= 0);
                if (faltan <= 0) {
                    boton.setText(R.string.pausa_continuar);
                } else {
                    boton.setText(boton.getResources().getString(R.string.pausa_faltan, (faltan + 999) / 1000));
                    if (boton.isAttachedToWindow()) boton.postDelayed(this, (faltan - 1) % 1000 + 1);
                }
            }
        };
        boton.addOnAttachStateChangeListener(new View.OnAttachStateChangeListener() {
            @Override public void onViewAttachedToWindow(View v) {
                v.removeCallbacks(paso);
                paso.run();
            }
            @Override public void onViewDetachedFromWindow(View v) { v.removeCallbacks(paso); }
        });
        paso.run();
    }

    private static TextView texto(Context c, String valor, int tam, int color, int arriba) {
        TextView v = new TextView(c);
        v.setGravity(Gravity.CENTER);
        v.setTypeface(Typeface.create("sans-serif-medium", Typeface.NORMAL));
        v.setTextSize(TypedValue.COMPLEX_UNIT_SP, tam);
        v.setIncludeFontPadding(false);
        v.setBreakStrategy(Layout.BREAK_STRATEGY_BALANCED);
        v.setPadding(0, dp(c, arriba), 0, 0);
        v.setTextColor(color);
        v.setText(valor);
        return v;
    }

    private static Button boton(Context c, boolean principal) {
        Button b = new Button(c, null, android.R.attr.borderlessButtonStyle);
        b.setTag(principal ? "pausa_inicio" : "pausa_continuar");
        b.setAllCaps(false);
        b.setSingleLine(false);
        b.setTextSize(TypedValue.COMPLEX_UNIT_SP, 17);
        b.setTypeface(Typeface.create("sans-serif-medium", Typeface.NORMAL));
        b.setLetterSpacing(0);
        b.setGravity(Gravity.CENTER);
        b.setPadding(dp(c, 12), dp(c, 10), dp(c, 12), dp(c, 10));
        b.setMinHeight(dp(c, 56));
        b.setTextColor(new ColorStateList(new int[][]{{-android.R.attr.state_enabled}, {}},
                new int[]{0xffa6b7b1, principal ? FONDO : TINTA}));
        GradientDrawable forma = new GradientDrawable();
        forma.setColor(principal ? MENTA : FONDO);
        forma.setCornerRadius(dp(c, 18));
        if (!principal) forma.setStroke(dp(c, 1), 0xff425451);
        b.setBackground(new RippleDrawable(ColorStateList.valueOf(0x268daea6), forma, null));
        return b;
    }

    private static int dp(Context c, int valor) {
        return Math.round(valor * c.getResources().getDisplayMetrics().density);
    }
}
