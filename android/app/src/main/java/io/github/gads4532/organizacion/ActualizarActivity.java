package io.github.gads4532.organizacion;

import android.app.Activity;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.graphics.drawable.GradientDrawable;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.provider.Settings;
import android.view.Gravity;
import android.view.View;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

import androidx.core.content.FileProvider;

import static android.view.ViewGroup.LayoutParams.MATCH_PARENT;
import static android.view.ViewGroup.LayoutParams.WRAP_CONTENT;

/** Solo Android puede confirmar la instalación. No se programan comprobaciones en segundo plano. */
public final class ActualizarActivity extends Activity {
    private static final int PERMISO = 18, INSTALAR = 19;
    private static final int FONDO = 0xff101819, MENTA = 0xffb9e2d0;
    private LinearLayout contenido;
    private TextView mensaje;
    private Button accion;
    private Thread descarga;
    private Actualizacion nueva;
    private boolean instalando;

    @Override protected void onCreate(Bundle estado) {
        super.onCreate(estado);
        ScrollView raiz = new ScrollView(this);
        raiz.setFitsSystemWindows(true);
        raiz.setFillViewport(true);
        raiz.setBackgroundColor(FONDO);
        contenido = new LinearLayout(this);
        contenido.setOrientation(LinearLayout.VERTICAL);
        contenido.setGravity(Gravity.CENTER_VERTICAL);
        int margen = Math.max(dp(24), (getResources().getDisplayMetrics().widthPixels - dp(440)) / 2);
        contenido.setPadding(margen,dp(22),margen,dp(24));
        raiz.addView(contenido,MATCH_PARENT,WRAP_CONTENT);
        setContentView(raiz);
        texto("Actualizar app",28,0xfff3f4ef);
        try {
            texto("Versión instalada · " + getPackageManager().getPackageInfo(getPackageName(),0).versionName,16,MENTA);
        } catch (PackageManager.NameNotFoundException ignored) {}
        mensaje = texto("",17,0xffd0dbd9);
        mensaje.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);
        accion = boton(true);
        Button salir = boton(false);
        salir.setText("Volver");
        salir.setOnClickListener(v -> finish());
        consultar("Se comprobará el APK oficial en GitHub. La primera consulta descarga unos 3 MB. Android te pedirá confirmar antes de instalar.");
    }

    private void consultar(String texto) {
        mensaje.setText(texto);
        accion.setText("Buscar actualización");
        accion.setEnabled(true);
        accion.setOnClickListener(v -> buscar());
    }

    private void buscar() {
        accion.setEnabled(false);
        accion.setText("Comprobando…");
        mensaje.setText("Comprobando la versión y la firma de la app…");
        descarga = new Thread(() -> {
            try {
                Actualizacion resultado = Actualizacion.buscar(getApplicationContext());
                runOnUiThread(() -> {
                    if (isFinishing() || isDestroyed()) {
                        if (resultado != null) resultado.archivo.delete();
                        return;
                    }
                    nueva = resultado;
                    if (resultado == null) consultar("Ya tienes la última versión disponible.");
                    else ofrecer("Actualización verificada. Tus datos y ajustes se conservarán.");
                });
            } catch (SecurityException e) {
                runOnUiThread(() -> consultar("No se pudo verificar el APK o su firma. Se canceló la actualización."));
            } catch (Exception e) {
                runOnUiThread(() -> consultar("No se pudo comprobar el APK. Revisa tu conexión y el espacio disponible."));
            }
        }, "actualizacion-manual");
        descarga.start();
    }

    private boolean conPermiso() {
        return Build.VERSION.SDK_INT < 26 || getPackageManager().canRequestPackageInstalls();
    }

    private void ofrecer(String aviso) {
        boolean permiso = conPermiso();
        mensaje.setText("Nueva versión · " + nueva.version + "\n\n" + aviso + (permiso ? "" :
                "\n\nPara continuar, permite que Organización Personal instale apps desde esta fuente y vuelve aquí."));
        accion.setEnabled(true);
        accion.setText(permiso ? "Instalar actualización" : "Abrir permiso de Android");
        accion.setOnClickListener(v -> {
            try {
                accion.setEnabled(false);
                if (!conPermiso()) {
                    startActivityForResult(new Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES,
                            Uri.parse("package:" + getPackageName())), PERMISO);
                } else if (!permiso) {
                    ofrecer("Confirma la instalación en Android.");
                } else if (nueva.archivo.isFile()) {
                    Uri apk = FileProvider.getUriForFile(this, getPackageName()+".actualizaciones", nueva.archivo);
                    Intent intent = new Intent(Intent.ACTION_INSTALL_PACKAGE).setData(apk)
                            .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION).putExtra(Intent.EXTRA_RETURN_RESULT, true);
                    instalando = true;
                    startActivityForResult(intent, INSTALAR);
                } else consultar("El APK ya no está disponible en la caché. Vuelve a buscarlo.");
            } catch (RuntimeException e) {
                instalando = false;
                ofrecer("Android no pudo abrir el instalador o los permisos. Revisa los ajustes del teléfono.");
            }
        });
    }

    @Override protected void onActivityResult(int solicitud, int resultado, Intent datos) {
        super.onActivityResult(solicitud,resultado,datos);
        instalando = false;
        if (nueva == null) return;
        if (solicitud == PERMISO) ofrecer(conPermiso() ? "Ya puedes instalar la actualización." :
                "No se concedió el permiso. Puedes volver sin hacer cambios.");
        if (solicitud == INSTALAR) {
            if (resultado == RESULT_OK) finish();
            else ofrecer("No se completó la instalación. Puedes volver a intentarlo.");
        }
    }

    @Override protected void onDestroy() {
        if (descarga != null) descarga.interrupt();
        if (nueva != null && !instalando) nueva.archivo.delete();
        super.onDestroy();
    }

    private int dp(int n) { return Math.round(n * getResources().getDisplayMetrics().density); }
    private TextView texto(String valor, int tam, int color) {
        TextView t = new TextView(this);
        t.setText(valor);
        t.setTextSize(tam);
        t.setTextColor(color);
        t.setPadding(0,0,0,dp(16));
        contenido.addView(t,MATCH_PARENT,WRAP_CONTENT);
        return t;
    }

    private Button boton(boolean principal) {
        Button b = new Button(this);
        GradientDrawable fondo = new GradientDrawable();
        fondo.setCornerRadius(dp(16));
        fondo.setColor(principal ? MENTA : 0xff203132);
        b.setBackground(fondo);
        b.setAllCaps(false);
        b.setTextSize(17);
        b.setTextColor(principal ? FONDO : MENTA);
        b.setPadding(dp(12),dp(10),dp(12),dp(10));
        b.setMinHeight(dp(52));
        LinearLayout.LayoutParams caja = new LinearLayout.LayoutParams(MATCH_PARENT,WRAP_CONTENT);
        caja.topMargin = dp(10);
        contenido.addView(b,caja);
        return b;
    }
}
