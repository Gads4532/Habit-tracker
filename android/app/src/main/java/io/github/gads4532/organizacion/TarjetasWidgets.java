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
    private static final int POR_PAGINA = 6;
    private int paginaMetas;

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
        return tarjeta(filas);
    }

    private LinearLayout tarjeta(LinearLayout contenedor) {
        LinearLayout l = new LinearLayout(getContext());
        l.setOrientation(LinearLayout.VERTICAL);
        GradientDrawable g = new GradientDrawable();
        g.setColor(PANEL);
        g.setCornerRadius(dp(15));
        l.setBackground(g);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(-1,-2);
        lp.bottomMargin = dp(6);
        contenedor.addView(l,lp);
        return l;
    }

    private void abrir(String tipo) {
        Context c = getContext();
        if (!c.getSystemService(KeyguardManager.class).isKeyguardLocked() && WidgetsElegidos.leer(c).contains(tipo))
            c.startActivity(WidgetsAgenda.destino(c,tipo));
    }

    // El panel se mide dentro de la ventana flotante. Nunca inflar cientos de tarjetas
    // a la vez ni agrandar la ventana al cambiar de página.
    private void metas(LinearLayout grupo, List<MetaWidget> datos) {
        grupo.removeAllViews();
        int ultima = (datos.size()-1)/POR_PAGINA;
        paginaMetas = Math.min(paginaMetas,ultima);
        int inicio = paginaMetas*POR_PAGINA, fin = Math.min(inicio+POR_PAGINA,datos.size());
        for (int i = inicio; i < fin; i++) {
            LinearLayout fila = tarjeta(grupo);
            fila.setPadding(dp(14),0,dp(14),0);
            fila.addView(datos.get(i).tarjeta(getContext()).apply(getContext(),fila));
            fila.setFocusable(true);
            fila.setOnClickListener(v -> abrir("medibles"));
        }
        if (ultima == 0) return;
        LinearLayout controles = new LinearLayout(getContext());
        controles.setGravity(Gravity.CENTER_VERTICAL);
        controles.addView(paso(grupo,datos,-1,paginaMetas>0),dp(48),dp(48));
        TextView pagina = texto((inicio+1)+"–"+fin+" de "+datos.size(),15,ACENTO);
        pagina.setGravity(Gravity.CENTER);
        controles.addView(pagina,new LinearLayout.LayoutParams(0,-2,1));
        controles.addView(paso(grupo,datos,1,paginaMetas<ultima),dp(48),dp(48));
        grupo.addView(controles);
    }

    private TextView paso(LinearLayout grupo,List<MetaWidget> datos,int paso,boolean habilitado) {
        TextView b = texto(paso<0 ? "‹" : "›",26,ACENTO);
        b.setGravity(Gravity.CENTER);
        b.setContentDescription(paso<0 ? "Metas anteriores" : "Metas siguientes");
        b.setFocusable(true);
        b.setEnabled(habilitado);
        if (!habilitado) b.setAlpha(0.35f);
        else b.setOnClickListener(v -> {
            paginaMetas += paso;
            metas(grupo,datos);
            grupo.post(() -> scrollTo(0,grupo.getTop()));
        });
        return b;
    }

    void actualizar() {
        Context c = getContext();
        host.parar();
        filas.removeAllViews();
        if (c.getSystemService(KeyguardManager.class).isKeyguardLocked()) return;
        List<String> tipos = WidgetsElegidos.leer(c);
        AgendaTelefono.Dia dia = AgendaTelefono.hoy(c);
        for (String tipo : tipos) {
            if ("medibles".equals(tipo)) {
                List<MetaWidget> metas = WidgetsElegidos.metas(c);
                if (!metas.isEmpty()) {
                    LinearLayout grupo = new LinearLayout(c);
                    grupo.setOrientation(LinearLayout.VERTICAL);
                    filas.addView(grupo,-1,-2);
                    metas(grupo,metas);
                    continue;
                }
            }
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
            fila.setOnClickListener(v -> abrir(tipo));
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
