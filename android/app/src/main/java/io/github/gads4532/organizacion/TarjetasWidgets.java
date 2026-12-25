package io.github.gads4532.organizacion;

import android.app.AlertDialog;
import android.app.KeyguardManager;
import android.appwidget.AppWidgetManager;
import android.appwidget.AppWidgetProviderInfo;
import android.appwidget.AppWidgetHostView;
import android.content.Context;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.text.TextUtils;
import android.view.Gravity;
import android.view.View;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

import java.util.List;

/** Mismo contenido en el acceso del inicio y en la ventana flotante. */
final class TarjetasWidgets extends ScrollView {
    private static final int TINTA = 0xfff3f4ef, ACENTO = 0xffb9e2d0, PANEL = 0xff1c292a;
    private final WidgetsExternos host = new WidgetsExternos();
    private final LinearLayout filas;
    private final int ancho, alturaMax;
    private final boolean editable;

    TarjetasWidgets(Context c,int anchoPx,int maxPx,boolean editar) {
        super(c);
        ancho = anchoPx;
        alturaMax = maxPx;
        editable = editar;
        filas = new LinearLayout(c);
        filas.setOrientation(LinearLayout.VERTICAL);
        addView(filas,-1,-2);
        setVerticalScrollBarEnabled(true);
        setScrollBarStyle(SCROLLBARS_INSIDE_OVERLAY);
        setOverScrollMode(OVER_SCROLL_IF_CONTENT_SCROLLS);
        actualizar();
    }

    @Override protected void onMeasure(int w,int h) {
        if (alturaMax > 0) h = MeasureSpec.makeMeasureSpec(Math.min(alturaMax,
                MeasureSpec.getMode(h) == MeasureSpec.UNSPECIFIED ? alturaMax : MeasureSpec.getSize(h)),MeasureSpec.AT_MOST);
        super.onMeasure(w,h);
    }

    private int dp(int n) { return Math.round(n * getResources().getDisplayMetrics().density); }
    private int aDp(int px) { return Math.round(px / getResources().getDisplayMetrics().density); }

    private TextView texto(String s,int tam,int color) {
        TextView v = new TextView(getContext());
        v.setText(s);
        v.setTextColor(color);
        v.setTextSize(tam);
        return v;
    }

    private LinearLayout tarjeta() {
        LinearLayout l = new LinearLayout(getContext());
        l.setOrientation(LinearLayout.VERTICAL);
        GradientDrawable g = new GradientDrawable();
        g.setColor(PANEL);
        g.setCornerRadius(dp(15));
        l.setBackground(g);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(-1,-2);
        lp.bottomMargin = dp(6);
        filas.addView(l,lp);
        return l;
    }

    void actualizar() {
        Context c = getContext();
        host.parar();
        filas.removeAllViews();
        if (c.getSystemService(KeyguardManager.class).isKeyguardLocked()) return;
        List<String> tipos = WidgetsElegidos.leer(c);
        AgendaTelefono.Dia dia = AgendaTelefono.hoy(c);
        for (String tipo : tipos) {
            LinearLayout fila = tarjeta();
            fila.setPadding(dp(14),dp(10),dp(14),dp(10));
            TextView titulo = texto(WidgetsAgenda.nombre(tipo),14,ACENTO);
            titulo.setTypeface(Typeface.DEFAULT_BOLD);
            fila.addView(titulo);
            for (String resumen : WidgetsAgenda.tarjetas(c,dia,tipo)) {
                TextView detalle = texto(resumen,16,TINTA);
                detalle.setPadding(0,dp(4),0,0);
                detalle.setEllipsize(TextUtils.TruncateAt.END);
                detalle.setMaxLines(editable ? 4 : 2);
                fila.addView(detalle);
            }
            fila.setFocusable(true);
            fila.setOnClickListener(v -> {
                if (!c.getSystemService(KeyguardManager.class).isKeyguardLocked() && WidgetsElegidos.leer(c).contains(tipo))
                    c.startActivity(WidgetsAgenda.destino(c,tipo));
            });
        }
        for (int id : WidgetsExternos.ids(c)) externo(id);
        if (editable && filas.getChildCount() == 0) {
            TextView vacia = texto("Elige los apartados de tu agenda o añade un widget de otra app.",17,TINTA);
            vacia.setPadding(dp(16),dp(24),dp(16),dp(24));
            tarjeta().addView(vacia);
        }
        host.iniciar();
    }

    private void externo(int id) {
        Context c = getContext();
        LinearLayout fila = tarjeta();
        AppWidgetProviderInfo info = null;
        String nombre = "Widget";
        try {
            info = AppWidgetManager.getInstance(c).getAppWidgetInfo(id);
            if (info != null) nombre = info.loadLabel(c.getPackageManager());
        } catch (RuntimeException ignored) {}
        if (editable) {
            LinearLayout cab = new LinearLayout(c);
            cab.setGravity(Gravity.CENTER_VERTICAL);
            cab.setPadding(dp(14),0,dp(8),0);
            TextView titulo = texto(nombre,14,ACENTO);
            titulo.setMaxLines(2);
            titulo.setEllipsize(TextUtils.TruncateAt.END);
            cab.addView(titulo,new LinearLayout.LayoutParams(0,-2,1));
            TextView quitar = texto("Quitar",15,TINTA);
            quitar.setMinHeight(dp(48));
            quitar.setPadding(dp(8),0,dp(8),0);
            quitar.setGravity(Gravity.CENTER);
            quitar.setFocusable(true);
            quitar.setContentDescription("Quitar " + nombre);
            quitar.setOnClickListener(v -> new AlertDialog.Builder(c)
                    .setTitle("¿Quitar este widget del panel?")
                    .setNegativeButton("Cancelar",null)
                    .setPositiveButton("Quitar",(d,k) -> { WidgetsExternos.descartar(c,id); actualizar(); }).show());
            cab.addView(quitar);
            fila.addView(cab);
        }
        if (info != null) {
            try {
                int alto = Math.max(dp(84),Math.min(info.minHeight + dp(16),dp(520)));
                AppWidgetHostView v = host.vista(c,id,info,Math.max(1,aDp(ancho)),aDp(alto));
                fila.addView(v,-1,alto);
                return;
            } catch (RuntimeException ignored) {}
        }
        TextView error = texto("Widget no disponible",15,TINTA);
        error.setPadding(dp(14),dp(10),dp(14),dp(14));
        fila.addView(error);
    }

    void parar() { host.parar(); }
    @Override protected void onDetachedFromWindow() { parar(); super.onDetachedFromWindow(); }
}
