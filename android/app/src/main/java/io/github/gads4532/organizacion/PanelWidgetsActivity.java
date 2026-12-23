package io.github.gads4532.organizacion;

import android.app.Activity;
import android.app.KeyguardManager;
import android.content.Intent;
import android.content.SharedPreferences;
import android.os.Bundle;
import android.view.Gravity;
import android.view.View;
import android.view.WindowManager;
import android.widget.LinearLayout;
import android.widget.TextView;

/** Acceso de inicio independiente del soporte de widgets del launcher. */
public final class PanelWidgetsActivity extends Activity {
    private static final int FONDO = 0xff101819, TINTA = 0xfff3f4ef, ACENTO = 0xffb9e2d0;
    private LinearLayout contenido;
    private TarjetasWidgets tarjetas;
    private SharedPreferences agenda;
    private boolean visible;
    private final Runnable reloj = this::repintar;
    private final SharedPreferences.OnSharedPreferenceChangeListener cambio = (p,k) -> {
        contenido.removeCallbacks(reloj);
        contenido.post(reloj);
    };

    private int dp(int n) { return Math.round(n * getResources().getDisplayMetrics().density); }

    private TextView texto(String s,int tam,int color) {
        TextView t = new TextView(this);
        t.setText(s);
        t.setTextColor(color);
        t.setTextSize(tam);
        t.setGravity(Gravity.CENTER_VERTICAL);
        t.setMinHeight(dp(48));
        return t;
    }

    private TextView accion(String nombre,Runnable hacer) {
        TextView t = texto(nombre,16,ACENTO);
        t.setFocusable(true);
        t.setGravity(Gravity.CENTER);
        t.setPadding(dp(6),0,dp(6),0);
        t.setOnClickListener(v -> hacer.run());
        return t;
    }

    @Override public void onCreate(Bundle estado) {
        super.onCreate(estado);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE);
        agenda = getSharedPreferences(AgendaTelefono.CANAL,MODE_PRIVATE);
        LinearLayout raiz = new LinearLayout(this);
        raiz.setFitsSystemWindows(true);
        raiz.setBackgroundColor(FONDO);
        raiz.setGravity(Gravity.CENTER_HORIZONTAL);
        contenido = new LinearLayout(this);
        contenido.setOrientation(LinearLayout.VERTICAL);
        contenido.setPadding(dp(16),dp(10),dp(16),dp(12));
        int ancho = Math.min(dp(520),getResources().getDisplayMetrics().widthPixels);
        raiz.addView(contenido,ancho,-1);
        LinearLayout titulo = new LinearLayout(this);
        titulo.addView(texto("Mis widgets",25,TINTA),new LinearLayout.LayoutParams(0,-2,1));
        titulo.addView(accion("Cerrar",this::finish));
        contenido.addView(titulo);
        tarjetas = new TarjetasWidgets(this,ancho-dp(32),0,true);
        contenido.addView(tarjetas,new LinearLayout.LayoutParams(-1,0,1));
        contenido.addView(accion("Elegir apartados y actividades",() -> {
            startActivity(new Intent(this,MainActivity.class).setAction(AbrirAgendaActivity.ABRIR)
                    .putExtra("elegirWidgets",true)
                    .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK|Intent.FLAG_ACTIVITY_SINGLE_TOP|Intent.FLAG_ACTIVITY_CLEAR_TOP));
            finish();
        }));
        TextView agregar = accion("+ Widget de otra app",() -> {
            if (WidgetsExternos.sesion(this).isEmpty()) {
                android.widget.Toast.makeText(this,"Abre primero Organización Personal para sincronizar la agenda.",
                        android.widget.Toast.LENGTH_LONG).show();
                return;
            }
            startActivity(new Intent(this,ElegirWidgetActivity.class));
        });
        agregar.setBackgroundColor(0xff203132);
        contenido.addView(agregar);
        setContentView(raiz);
    }

    @Override protected void onResume() {
        super.onResume();
        visible = true;
        AgendaFlotante.vistaRapida(true);
        agenda.registerOnSharedPreferenceChangeListener(cambio);
        repintar();
    }

    private void repintar() {
        if (!visible || isFinishing()) return;
        contenido.removeCallbacks(reloj);
        if (getSystemService(KeyguardManager.class).isKeyguardLocked()) {
            contenido.setVisibility(View.INVISIBLE);
            tarjetas.parar();
            return;
        }
        contenido.setVisibility(View.VISIBLE);
        tarjetas.actualizar();
        contenido.postDelayed(reloj,60000-System.currentTimeMillis()%60000);
    }

    @Override public void onWindowFocusChanged(boolean foco) {
        super.onWindowFocusChanged(foco);
        if (foco && visible && contenido.getVisibility()!=View.VISIBLE) repintar();
    }

    @Override protected void onPause() {
        visible = false;
        agenda.unregisterOnSharedPreferenceChangeListener(cambio);
        contenido.removeCallbacks(reloj);
        tarjetas.parar();
        contenido.setVisibility(View.INVISIBLE);
        AgendaFlotante.vistaRapida(false);
        super.onPause();
    }
}
