package io.github.gads4532.organizacion;

import android.Manifest;
import android.annotation.SuppressLint;
import android.app.Activity;
import android.app.DownloadManager;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.appwidget.AppWidgetManager;
import android.content.ActivityNotFoundException;
import android.content.ComponentName;
import android.content.ContentValues;
import android.content.Intent;
import android.content.IntentSender;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.content.res.Configuration;
import android.graphics.Color;
import android.graphics.Insets;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Environment;
import android.os.Message;
import android.provider.MediaStore;
import android.provider.Settings;
import android.speech.RecognizerIntent;
import android.util.Base64;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.view.Window;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.webkit.CookieManager;
import android.webkit.JavascriptInterface;
import android.webkit.URLUtil;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;
import android.widget.TextView;
import android.widget.Toast;

import androidx.browser.customtabs.CustomTabColorSchemeParams;
import androidx.browser.customtabs.CustomTabsIntent;
import androidx.core.app.NotificationManagerCompat;

import com.google.android.gms.auth.GoogleAuthUtil;
import com.google.android.gms.auth.api.identity.AuthorizationRequest;
import com.google.android.gms.auth.api.identity.AuthorizationResult;
import com.google.android.gms.auth.api.identity.Identity;
import com.google.android.gms.common.ConnectionResult;
import com.google.android.gms.common.GoogleApiAvailability;
import com.google.android.gms.common.api.ApiException;
import com.google.android.gms.common.api.CommonStatusCodes;
import com.google.android.gms.common.api.Scope;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.File;
import java.io.FileOutputStream;
import java.io.OutputStream;
import java.util.ArrayList;
import java.util.List;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * Organización Personal para Android: una actividad propia con un WebView que carga la app web publicada.
 * Al ser un paquete propio, Android cuenta el tiempo de uso a esta app (Bienestar digital, StayFocused...)
 * y no a Chrome, como pasa con la app instalada desde Chrome.
 * Todo lo que no sea la app (Google, Notion, correo, WhatsApp...) se abre fuera: en la app que lo abra o en una pestaña de Chrome.
 */
public class MainActivity extends Activity {

    static final String HOST = "gads4532.github.io";
    static final String PATH = "/Habit-tracker/";
    // Una dirección por versión de la interfaz evita reutilizar el HTML de la APK anterior.
    static final String HOME = "https://" + HOST + PATH + "?interfaz=2.58.0";
    static final String UA_SUFIJO = " OrgPersonalAndroid/1";
    static final int REQ_ARCHIVO = 41;
    static final int REQ_AVISOS = 42;
    static final int REQ_GOOGLE = 43;
    static final int REQ_DICTADO = 0x4000;
    static final String G_TASKS = "https://www.googleapis.com/auth/tasks";
    static final String G_CAL = "https://www.googleapis.com/auth/calendar.events";

    private WebView web;
    private FrameLayout root;
    private TextView sinRed;
    private ValueCallback<Uri[]> archivoCb;
    private int fondo = Color.WHITE;
    // La página principal es la app (https://gads4532.github.io/Habit-tracker/...): solo entonces el puente programa avisos o guarda archivos.
    private volatile boolean enLaApp = false;
    private boolean cargada = false;
    private boolean continuaEsperada;
    private String sesionSuperposicion;
    private final SharedPreferences.OnSharedPreferenceChangeListener cambioFlotante = (p,k) -> {
        if ("continua".equals(k)) refrescarFlotante();
    };
    private String accionPendiente = null;   // «✓ Hecho» / «+5 min» tocado antes de que la página termine de cargar
    private String googlePendiente = null;   // el reqId de la ventana de permiso de Google abierta (una a la vez)
    private boolean googleRestaurado = false;   // la actividad se recreó con la ventana de Google abierta: la página ya no espera ese reqId
    private String googleRespuesta = null;   // la respuesta de Google que llegó antes de que la página terminara de cargar
    // El identificador y el texto de un dictado nunca se restauran en otra página.
    private volatile long documento;
    private final Salud salud = new Salud(this);
    private String dictadoPendiente;
    private int turnoDictado = REQ_DICTADO;

    // Se inyecta al terminar de cargar cada página de la app: guarda las descargas blob:/data: (la copia de seguridad .json)
    // con el puente OrgAndroid y avisa del color de fondo para pintar igual las barras del sistema.
    private static final String JS_PUENTE = "(function(){if(window.__opAndroid)return;window.__opAndroid=1;"
            + "function bajar(a){try{var h=a.href||'';if(!a.hasAttribute('download')||!/^(blob|data):/.test(h))return false;"
            + "var n=a.getAttribute('download')||'archivo';fetch(h).then(function(r){return r.blob()}).then(function(b){var f=new FileReader();"
            + "f.onload=function(){var s=String(f.result);OrgAndroid.guardar(s.slice(s.indexOf(',')+1),b.type||'application/octet-stream',n)};f.readAsDataURL(b)});return true}catch(e){return false}}"
            + "var C=HTMLAnchorElement.prototype.click;HTMLAnchorElement.prototype.click=function(){if(bajar(this))return;return C.apply(this,arguments)};"
            + "document.addEventListener('click',function(e){var a=e.target&&e.target.closest&&e.target.closest('a[download]');if(a&&bajar(a))e.preventDefault()},true);"
            + "function tema(){try{var c=getComputedStyle(document.body).backgroundColor;if(!c||/rgba\\(0, 0, 0, 0\\)|transparent/.test(c))c=getComputedStyle(document.documentElement).backgroundColor;OrgAndroid.tema(String(c))}catch(e){}}"
            + "tema();new MutationObserver(tema).observe(document.documentElement,{attributes:true,attributeFilter:['data-theme','class','style']});"
            + "try{matchMedia('(prefers-color-scheme: dark)').addEventListener('change',tema)}catch(e){}"
            + "})();";

    @SuppressLint("SetJavaScriptEnabled")
    @Override
    protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        if (saved != null) {
            googlePendiente = saved.getString("googlePendiente");
            googleRestaurado = googlePendiente != null;
            turnoDictado = saved.getInt("turnoDictado", REQ_DICTADO);
        }
        boolean noche = (getResources().getConfiguration().uiMode & Configuration.UI_MODE_NIGHT_MASK) == Configuration.UI_MODE_NIGHT_YES;
        fondo = noche ? Color.parseColor("#0E0E0E") : Color.WHITE;

        root = new FrameLayout(this);
        root.setBackgroundColor(fondo);
        web = new WebView(this);
        web.setBackgroundColor(fondo);
        root.addView(web, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));

        sinRed = new TextView(this);
        sinRed.setText(R.string.sin_red);
        sinRed.setGravity(Gravity.CENTER);
        sinRed.setTextSize(16);
        sinRed.setPadding(48, 48, 48, 48);
        sinRed.setTextColor(noche ? Color.parseColor("#F2F2F2") : Color.parseColor("#111111"));
        sinRed.setBackgroundColor(fondo);
        sinRed.setVisibility(View.GONE);
        sinRed.setOnClickListener(v -> { sinRed.setVisibility(View.GONE); web.reload(); });
        root.addView(sinRed, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        setContentView(root);
        bordeABorde();

        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);          // localStorage (los datos de la app) e IndexedDB
        s.setDatabaseEnabled(true);
        s.setCacheMode(WebSettings.LOAD_DEFAULT);
        s.setSupportMultipleWindows(true);     // window.open y target=_blank llegan a onCreateWindow y se abren fuera
        s.setJavaScriptCanOpenWindowsAutomatically(true);
        s.setAllowFileAccess(false);
        s.setMediaPlaybackRequiresUserGesture(true);
        s.setUserAgentString(s.getUserAgentString() + UA_SUFIJO);   // la app web lo detecta (OrgPersonalAndroid)
        CookieManager.getInstance().setAcceptCookie(true);

        web.addJavascriptInterface(new Puente(), "OrgAndroid");
        web.setWebViewClient(new Cliente());
        web.setWebChromeClient(new Cromo());
        web.setDownloadListener((url, ua, disp, mime, largo) -> descargar(url, ua, disp, mime));

        if (saved == null || web.restoreState(saved) == null) web.loadUrl(HOME);
        if (saved == null && (getIntent().getFlags() & Intent.FLAG_ACTIVITY_LAUNCHED_FROM_HISTORY) == 0) accionDelAviso(getIntent());   // no al volver desde Recientes
    }

    // ---------- La app de borde a borde, con el color de fondo de la app detrás de las barras y el contenido entre ellas.
    @SuppressWarnings("deprecation")
    private void bordeABorde() {
        Window w = getWindow();
        if (Build.VERSION.SDK_INT >= 30) w.setDecorFitsSystemWindows(false);
        else root.setSystemUiVisibility(View.SYSTEM_UI_FLAG_LAYOUT_STABLE | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION);
        root.setOnApplyWindowInsetsListener((v, ins) -> {
            if (Build.VERSION.SDK_INT >= 30) {
                Insets i = ins.getInsets(WindowInsets.Type.systemBars() | WindowInsets.Type.ime() | WindowInsets.Type.displayCutout());
                v.setPadding(i.left, i.top, i.right, i.bottom);
                return WindowInsets.CONSUMED;
            }
            v.setPadding(ins.getSystemWindowInsetLeft(), ins.getSystemWindowInsetTop(), ins.getSystemWindowInsetRight(), ins.getSystemWindowInsetBottom());
            return ins.consumeSystemWindowInsets();
        });
        pintarBarras();
    }

    @SuppressWarnings("deprecation")
    private void pintarBarras() {
        Window w = getWindow();
        boolean claro = Color.luminance(fondo) > 0.5f;
        root.setBackgroundColor(fondo);
        web.setBackgroundColor(fondo);
        if (Build.VERSION.SDK_INT < 35) {
            w.setStatusBarColor(Color.TRANSPARENT);
            // Antes de Android 8 los iconos de la barra de navegación son siempre claros: con fondo claro, la barra va oscura.
            w.setNavigationBarColor(Build.VERSION.SDK_INT < 26 && claro ? Color.BLACK : Color.TRANSPARENT);
        }
        if (Build.VERSION.SDK_INT >= 30) {
            WindowInsetsController c = w.getInsetsController();
            if (c != null) {
                int m = WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS | WindowInsetsController.APPEARANCE_LIGHT_NAVIGATION_BARS;
                c.setSystemBarsAppearance(claro ? m : 0, m);
            }
        } else {
            int f = View.SYSTEM_UI_FLAG_LAYOUT_STABLE | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION;
            if (claro) {
                f |= View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR;
                if (Build.VERSION.SDK_INT >= 26) f |= View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR;
            }
            root.setSystemUiVisibility(f);
        }
    }

    // ---------- Qué se queda dentro: solo https://gads4532.github.io/Habit-tracker/...
    static boolean esDeLaApp(Uri u) {
        if (u == null) return false;
        String p = u.getPath() == null ? "" : u.getPath();
        return "https".equalsIgnoreCase(u.getScheme()) && HOST.equalsIgnoreCase(u.getHost())
                && (p.startsWith(PATH) || p.equals("/Habit-tracker"));
    }

    // Fuera de la app: intent:, mailto:, tel:, whatsapp:... a su app; https a la app que lo abra (Android 11+) o a una pestaña de Chrome.
    void abrirFuera(Uri u) {
        if (u == null) return;
        String esq = u.getScheme() == null ? "" : u.getScheme().toLowerCase();
        try {
            if (esq.equals("intent")) {
                Intent i = Intent.parseUri(u.toString(), Intent.URI_INTENT_SCHEME);
                i.addCategory(Intent.CATEGORY_BROWSABLE);
                i.setComponent(null);
                i.setSelector(null);
                try { startActivity(i); }
                catch (ActivityNotFoundException e) {
                    String alt = i.getStringExtra("browser_fallback_url");
                    if (alt != null && URLUtil.isNetworkUrl(alt)) abrirFuera(Uri.parse(alt)); else aviso(getString(R.string.sin_app));
                }
                return;
            }
            if (esq.equals("http") || esq.equals("https")) {
                if (Build.VERSION.SDK_INT >= 30) {
                    try {
                        Intent i = new Intent(Intent.ACTION_VIEW, u);
                        i.addCategory(Intent.CATEGORY_BROWSABLE);
                        i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_REQUIRE_NON_BROWSER);
                        startActivity(i);
                        return;
                    } catch (ActivityNotFoundException ignored) { }
                }
                pestana(u);
                return;
            }
            if (esq.equals("javascript") || esq.equals("file") || esq.equals("content") || esq.equals("about") || esq.equals("blob") || esq.equals("data")) return;
            Intent i = new Intent(Intent.ACTION_VIEW, u);
            i.addCategory(Intent.CATEGORY_BROWSABLE);
            startActivity(i);
        } catch (ActivityNotFoundException e) {
            aviso(getString(R.string.sin_app));
        } catch (Exception e) {
            aviso(getString(R.string.sin_app));
        }
    }

    void pestana(Uri u) {
        try {
            CustomTabColorSchemeParams col = new CustomTabColorSchemeParams.Builder().setToolbarColor(fondo).setNavigationBarColor(fondo).build();
            CustomTabsIntent t = new CustomTabsIntent.Builder().setDefaultColorSchemeParams(col).setShowTitle(true).build();
            t.launchUrl(this, u);
        } catch (ActivityNotFoundException e) {
            try { startActivity(new Intent(Intent.ACTION_VIEW, u)); } catch (ActivityNotFoundException e2) { aviso(getString(R.string.sin_app)); }
        }
    }

    void aviso(String t) { runOnUiThread(() -> Toast.makeText(this, t, Toast.LENGTH_LONG).show()); }

    private class Cliente extends WebViewClient {
        @Override
        public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) {
            Uri u = r.getUrl();
            if (esDeLaApp(u)) return false;
            if (!r.isForMainFrame()) {
                String esq = u.getScheme() == null ? "" : u.getScheme().toLowerCase();
                if (esq.equals("http") || esq.equals("https") || esq.equals("about") || esq.equals("blob") || esq.equals("data")) return false;
            }
            abrirFuera(u);
            return true;
        }

        @Override
        public void onPageStarted(WebView v, String url, android.graphics.Bitmap f) {
            documento++;
            salud.limpiar();
            dictadoPendiente = null;
            enLaApp = url != null && esDeLaApp(Uri.parse(url));
            cargada = false;
        }

        @Override
        public void doUpdateVisitedHistory(WebView v, String url, boolean recarga) {
            enLaApp = url != null && esDeLaApp(Uri.parse(url));
            if (!enLaApp) { dictadoPendiente = null; salud.limpiar(); }
        }

        @Override
        public void onPageFinished(WebView v, String url) {
            enLaApp = url != null && esDeLaApp(Uri.parse(url));
            if (!enLaApp) return;
            v.evaluateJavascript(JS_PUENTE, null);
            cargada = true;
            if (accionPendiente != null) { v.evaluateJavascript(accionPendiente, null); accionPendiente = null; }
            if (googleRespuesta != null) { v.evaluateJavascript(googleRespuesta, null); googleRespuesta = null; }
        }

        @Override
        public void onReceivedError(WebView v, WebResourceRequest r, WebResourceError e) {
            if (r.isForMainFrame()) sinRed.setVisibility(View.VISIBLE);
        }
    }

    private class Cromo extends WebChromeClient {
        // window.open / target=_blank: una ventana temporal recoge la dirección y se abre fuera (o dentro, si es de la app).
        @Override
        public boolean onCreateWindow(WebView v, boolean dialogo, boolean gesto, Message msg) {
            WebView tmp = new WebView(MainActivity.this);
            tmp.setWebViewClient(new WebViewClient() {
                boolean hecho = false;
                @Override
                public boolean shouldOverrideUrlLoading(WebView w, WebResourceRequest r) { llevar(w, r.getUrl()); return true; }
                @Override
                public void onPageStarted(WebView w, String url, android.graphics.Bitmap f) {
                    if (url != null && !url.equals("about:blank")) llevar(w, Uri.parse(url));
                }
                void llevar(WebView w, Uri u) {
                    if (hecho) return;
                    hecho = true;
                    if (esDeLaApp(u)) web.loadUrl(u.toString()); else abrirFuera(u);
                    w.stopLoading();
                    w.post(w::destroy);
                }
            });
            WebView.WebViewTransport t = (WebView.WebViewTransport) msg.obj;
            t.setWebView(tmp);
            msg.sendToTarget();
            return true;
        }

        @Override
        public boolean onShowFileChooser(WebView v, ValueCallback<Uri[]> cb, FileChooserParams p) {
            if (archivoCb != null) archivoCb.onReceiveValue(null);
            archivoCb = cb;
            try {
                startActivityForResult(p.createIntent(), REQ_ARCHIVO);
            } catch (ActivityNotFoundException e) {
                archivoCb = null;
                aviso(getString(R.string.sin_app));
                return false;
            }
            return true;
        }
    }

    @Override
    protected void onActivityResult(int req, int res, Intent data) {
        if (req == turnoDictado && dictadoPendiente != null) {
            String id = dictadoPendiente;
            dictadoPendiente = null;
            String texto = "";
            if (res == RESULT_OK && data != null) {
                try {
                    List<String> opciones = data.getStringArrayListExtra(RecognizerIntent.EXTRA_RESULTS);
                    if (opciones != null && !opciones.isEmpty() && opciones.get(0) != null)
                        texto = corto(opciones.get(0).trim(), 8000);
                } catch (RuntimeException ignorado) { }
            }
            responderDictado(id, texto, res == RESULT_CANCELED ? "cancelado" : texto.isEmpty() ? "error" : "ok");
            return;
        }
        if (req == REQ_ARCHIVO) {
            if (archivoCb != null) archivoCb.onReceiveValue(WebChromeClient.FileChooserParams.parseResult(res, data));
            archivoCb = null;
            return;
        }
        if (req == REQ_GOOGLE) {
            String id = googlePendiente;
            // Tras recrearse la actividad (modo oscuro, idioma, Android cerró el proceso) la página se volvió a cargar: la respuesta va
            // como «restaurado» y la página la guarda igual si Google dio el permiso.
            if (id == null || googleRestaurado) id = "restaurado";
            googlePendiente = null;
            googleRestaurado = false;
            if (res != RESULT_OK || data == null) { googleError(id, "cancelado", ""); return; }
            try { googleListo(id, Identity.getAuthorizationClient(this).getAuthorizationResultFromIntent(data)); }
            catch (Exception e) { googleFallo(id, e); }
            return;
        }
        super.onActivityResult(req, res, data);
    }

    // El reconocedor del sistema muestra su propia pantalla y devuelve solo el texto.
    // La app no pide permiso de micrófono ni envía el contenido del campo.
    WebView webSalud(long pagina) {
        return pagina == documento && paginaDictado() ? web : null;
    }

    boolean otroPermiso() {
        return solicitandoAvisos || dictadoPendiente != null || googlePendiente != null || archivoCb != null;
    }

    private boolean paginaDictado() {
        if (!enLaApp || !cargada || web == null || isFinishing() || isDestroyed()) return false;
        String url = web.getUrl();
        if (url == null) return false;
        Uri u = Uri.parse(url);
        return esDeLaApp(u) && (u.getPort() == -1 || u.getPort() == 443);
    }

    // El puente se ve también desde iframes. Solo la página principal conoce el UUID
    // activo, que debe seguir coincidiendo al iniciar y al entregar el resultado.
    private static String solicitudDictado(String id) {
        return "window===window.top && location.origin==='https://" + HOST + "'"
                + " && (location.pathname.startsWith('" + PATH + "') || location.pathname==='/Habit-tracker')"
                + " && typeof window.opDictado==='function' && window.opDictado.id===" + JSONObject.quote(id);
    }

    private void abrirDictado(String id, long pagina) {
        if (pagina != documento || !paginaDictado()) return;
        web.evaluateJavascript(solicitudDictado(id), activa -> {
            if (!"true".equals(activa) || pagina != documento || !paginaDictado()) return;
            if (salud.ocupada() || dictadoPendiente != null || googlePendiente != null || archivoCb != null) {
                if (!id.equals(dictadoPendiente)) responderDictado(id, "", "ocupado");
                return;
            }
            Intent i = new Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH)
                    .putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
                    .putExtra(RecognizerIntent.EXTRA_LANGUAGE, "es-VE")
                    .putExtra(RecognizerIntent.EXTRA_PREFER_OFFLINE, true)
                    .putExtra(RecognizerIntent.EXTRA_MAX_RESULTS, 1);
            dictadoPendiente = id;
            // Una respuesta de antes de recargar o recrear la actividad no corresponde al turno siguiente.
            turnoDictado = turnoDictado >= 0x7fff ? REQ_DICTADO : turnoDictado + 1;
            try {
                startActivityForResult(i, turnoDictado);
            } catch (ActivityNotFoundException | SecurityException e) {
                dictadoPendiente = null;
                responderDictado(id, "", "no_disponible");
            } catch (RuntimeException e) {
                dictadoPendiente = null;
                responderDictado(id, "", "error");
            }
        });
    }

    private void responderDictado(String id, String texto, String estado) {
        if (!paginaDictado()) return;
        String js = "if (" + solicitudDictado(id) + ") window.opDictado("
                + JSONObject.quote(id) + "," + JSONObject.quote(texto) + "," + JSONObject.quote(estado) + ");";
        web.evaluateJavascript(js, null);
    }

    // ---------- Descargas http(s): al gestor de descargas del sistema. blob:/data: las guarda el puente (JS_PUENTE).
    void descargar(String url, String ua, String disp, String mime) {
        Uri u = Uri.parse(url);
        String esq = u.getScheme() == null ? "" : u.getScheme().toLowerCase();
        if (esq.equals("data")) {
            int coma = url.indexOf(',');
            if (coma > 0) {
                String cab = url.substring(5, coma);
                boolean b64 = cab.endsWith(";base64");
                String dato = url.substring(coma + 1);
                String m = cab.split(";")[0];
                guardarBytes(b64 ? Base64.decode(dato, Base64.DEFAULT) : Uri.decode(dato).getBytes(), m.isEmpty() ? "application/octet-stream" : m, URLUtil.guessFileName(url, disp, m));
            }
            return;
        }
        if (!esq.equals("http") && !esq.equals("https")) return;   // blob: lo atiende el puente
        try {
            String nombre = URLUtil.guessFileName(url, disp, mime);
            DownloadManager.Request r = new DownloadManager.Request(u);
            r.setMimeType(mime);
            String c = CookieManager.getInstance().getCookie(url);
            if (c != null) r.addRequestHeader("Cookie", c);
            r.addRequestHeader("User-Agent", ua);
            r.setTitle(nombre);
            r.setNotificationVisibility(DownloadManager.Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED);
            if (Build.VERSION.SDK_INT >= 29) r.setDestinationInExternalPublicDir(Environment.DIRECTORY_DOWNLOADS, nombre);
            else r.setDestinationInExternalFilesDir(this, Environment.DIRECTORY_DOWNLOADS, nombre);
            DownloadManager dm = (DownloadManager) getSystemService(DOWNLOAD_SERVICE);
            dm.enqueue(r);
        } catch (Exception e) {
            abrirFuera(u);
        }
    }

    void guardarBytes(byte[] b, String mime, String nombre) {
        try {
            nombre = nombre.replaceAll("[\\\\/:*?\"<>|]", "_");
            if (Build.VERSION.SDK_INT >= 29) {
                ContentValues cv = new ContentValues();
                cv.put(MediaStore.Downloads.DISPLAY_NAME, nombre);
                cv.put(MediaStore.Downloads.MIME_TYPE, mime);
                cv.put(MediaStore.Downloads.RELATIVE_PATH, Environment.DIRECTORY_DOWNLOADS);
                Uri dest = getContentResolver().insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, cv);
                if (dest == null) throw new Exception("sin destino");
                try (OutputStream o = getContentResolver().openOutputStream(dest)) { o.write(b); }
                aviso(getString(R.string.descargado) + ": " + nombre);
            } else {
                File dir = getExternalFilesDir(Environment.DIRECTORY_DOWNLOADS);
                if (dir == null) throw new Exception("sin carpeta");
                File f = new File(dir, nombre);
                try (FileOutputStream o = new FileOutputStream(f)) { o.write(b); }
                aviso(getString(R.string.descargado) + ": " + f.getAbsolutePath());
            }
        } catch (Exception e) {
            aviso(getString(R.string.no_descarga));
        }
    }

    // ---------- El puente que ve la página (window.OrgAndroid): guarda archivos, lee el color de fondo y programa el aviso del
    // temporizador. addJavascriptInterface lo expone a toda página que cargue el WebView: cada método que hace algo comprueba
    // que la página principal sea la app (enLaApp); lo de fuera se abre en otra app o en Chrome y no llega aquí.
    private class Puente {
        @JavascriptInterface
        public boolean saludDisponible() {
            return enLaApp && Salud.disponible(getApplicationContext());
        }

        @JavascriptInterface
        public void leerSalud(String id, String metrica, String fecha) {
            if (!enLaApp || !Salud.formato(id,metrica,fecha)) return;
            long pagina = documento;
            runOnUiThread(() -> salud.abrir(pagina,id,metrica,fecha));
        }

        @JavascriptInterface
        public void dictar(String id) {
            if (!enLaApp || id == null || id.length() != 36
                    || !id.matches("(?i)[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}")) return;
            long pagina = documento;
            runOnUiThread(() -> abrirDictado(id, pagina));
        }

        // La selección y el inicio de las aplicaciones se hacen solo en Android.
        @JavascriptInterface
        public void abrirPausa() {
            if (!enLaApp) return;
            runOnUiThread(() -> {
                if (enLaApp && !isFinishing() && !isDestroyed()) {
                    startActivity(new Intent(MainActivity.this, PausaActivity.class)
                            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_SINGLE_TOP));
                }
            });
        }

        @JavascriptInterface
        public void abrirConcentracion() {
            if (!enLaApp) return;
            runOnUiThread(() -> {
                if (!enLaApp) return;
                Intent bienestar = getPackageManager().getLaunchIntentForPackage("com.google.android.apps.wellbeing");
                if (bienestar != null) {
                    try {
                        startActivity(bienestar);
                        return;
                    } catch (ActivityNotFoundException | SecurityException ignored) {
                        // Algunos fabricantes solo exponen Bienestar digital dentro de Ajustes.
                    }
                }
                try {
                    startActivity(new Intent(Settings.ACTION_SETTINGS));
                } catch (ActivityNotFoundException | SecurityException e) {
                    aviso(getString(R.string.abrir_bienestar_manual));
                }
            });
        }

        @JavascriptInterface
        public void guardar(String base64, String mime, String nombre) {
            if (!enLaApp) return;
            try { guardarBytes(Base64.decode(base64, Base64.DEFAULT), mime == null ? "application/octet-stream" : mime, nombre == null ? "archivo" : nombre); }
            catch (Exception e) { aviso(getString(R.string.no_descarga)); }
        }

        @JavascriptInterface
        public void tema(String css) {
            Matcher m = Pattern.compile("rgba?\\((\\d+),\\s*(\\d+),\\s*(\\d+)").matcher(css == null ? "" : css);
            if (!m.find()) return;
            int c = Color.rgb(Integer.parseInt(m.group(1)), Integer.parseInt(m.group(2)), Integer.parseInt(m.group(3)));
            runOnUiThread(() -> { if (c != fondo) { fondo = c; pintarBarras(); } });
        }

        // El temporizador de la página: un aviso a la hora «cuando» (milisegundos desde 1970). Reemplaza el de la misma clave.
        // Una agenda de siete días comparte una sola alarma. No consume el
        // cupo de recordatorios independientes, sueño ni temporizadores.
        @JavascriptInterface
        public boolean programarAgenda(String json) {
            return enLaApp && AvisosAgenda.guardar(getApplicationContext(), json);
        }

        @JavascriptInterface
        public int avisosAgendaPendientes() {
            return enLaApp ? AvisosAgenda.pendientes(getApplicationContext()) : 0;
        }

        @JavascriptInterface
        public int avisosPersonalesPendientes() {
            return enLaApp ? AvisoReceptor.personalesPendientes(getApplicationContext()) : 0;
        }

        @JavascriptInterface
        public boolean widgetAgendaActivo() {
            if (!enLaApp) return false;
            AppWidgetManager manager = AppWidgetManager.getInstance(getApplicationContext());
            return manager != null && manager.getAppWidgetIds(
                    new ComponentName(getApplicationContext(), AgendaWidget.class)).length > 0;
        }

        @JavascriptInterface
        public void programarAviso(String id, double cuando, String titulo, String texto, boolean sonido) {
            if (!enLaApp || Double.isNaN(cuando) || cuando <= 0) return;
            String clave = corto(id, 300);
            AvisoReceptor.programar(getApplicationContext(), clave, (long) cuando, corto(titulo, 200), corto(texto, 400), sonido);
            // Al sincronizar Agenda y Sueño no abrir diálogos de Android.
            if (AvisoReceptor.appVisible && !clave.startsWith("su|") && !clave.startsWith("agenda|")) {
                runOnUiThread(() -> pedirAvisos(false));
            }
        }

        @JavascriptInterface
        public void cancelarAviso(String id) {
            if (!enLaApp) return;
            AvisoReceptor.cancelar(getApplicationContext(), corto(id, 300));   // vacío: todas las de agenda y temporizadores
        }

        @JavascriptInterface
        public void silencioVacaciones(double inicio, double fin, double vuelta) {
            if (!enLaApp) return;
            AvisoReceptor.silencioVacaciones(getApplicationContext(), (long) inicio, (long) fin, (long) vuelta);
            DesconexionReceptor.actualizar(getApplicationContext());
            AgendaTelefono.actualizar(getApplicationContext());
        }

        // ¿El aviso nativo de esta clave y esta hora ya salió? La página no vuelve a sonar al abrirla.
        @JavascriptInterface
        public boolean avisoDado(String id, double cuando) {
            return enLaApp && !Double.isNaN(cuando) && AvisoReceptor.dado(getApplicationContext(), corto(id, 300), (long) cuando);
        }

        @JavascriptInterface
        public void actualizarApp() {
            if (!enLaApp) return;
            runOnUiThread(() -> {
                if (enLaApp && hasWindowFocus() && !isFinishing() && !isDestroyed())
                    startActivity(new Intent(MainActivity.this, ActualizarActivity.class));
            });
        }

        @JavascriptInterface
        public String versionInstalada() {
            if (!enLaApp) return "";
            try {
                return corto(getPackageManager().getPackageInfo(getPackageName(), 0).versionName, 40);
            } catch (PackageManager.NameNotFoundException e) { return ""; }
        }

        @JavascriptInterface
        public boolean probarNotificacion() {
            return enLaApp && AvisoReceptor.entregar(getApplicationContext(), "agenda|prueba",
                    System.currentTimeMillis(), "Organización Personal", "Tu aviso de prueba funciona.", true);
        }

        @JavascriptInterface
        public boolean avisosPermitidos() {
            return enLaApp && AvisoReceptor.permitidos(getApplicationContext());
        }

        @JavascriptInterface
        public boolean canalSuenoPermitido() {
            return enLaApp && canalPermitido(AvisoReceptor.CANAL_SILENCIO);
        }

        @JavascriptInterface
        public boolean flotanteContinua() {
            return enLaApp && AgendaFlotante.continua(MainActivity.this) && Settings.canDrawOverlays(MainActivity.this);
        }

        @JavascriptInterface
        public boolean canalFlotantePermitido() {
            return avisosPermitidos() && canalPermitido(AgendaFlotante.CANAL);
        }

        @JavascriptInterface
        public void activarAvisosFlotante() {
            activarAvisosPara(AgendaFlotante.CANAL);
        }

        @JavascriptInterface
        public String estadoFlotante() {
            if (!enLaApp || !AgendaFlotante.disponible()) return "";
            return AgendaFlotante.activo() && Settings.canDrawOverlays(MainActivity.this) ? "activo"
                    : Settings.canDrawOverlays(MainActivity.this) ? "apagado" : "permiso";
        }

        @JavascriptInterface
        public void agendaFlotante(boolean mostrar) { ajustarBarra(mostrar,false); }

        @JavascriptInterface
        public void agendaFlotanteContinua(boolean mostrar) { ajustarBarra(mostrar,true); }

        private void ajustarBarra(boolean mostrar, boolean continua) {
            if (!enLaApp || !AgendaFlotante.disponible()) return;
            runOnUiThread(() -> {
                if (!enLaApp || isFinishing() || isDestroyed()) return;
                if (mostrar) confirmarFlotante(continua);
                else {
                    sesionSuperposicion = null;
                    AgendaFlotante.apagar(MainActivity.this);
                    refrescarFlotante();
                }
            });
        }

        @JavascriptInterface
        public boolean widgetsInicioVisibles() {
            return enLaApp && WidgetsInicio.visibles(getApplicationContext());
        }

        @JavascriptInterface
        public void mostrarWidgetsInicio(boolean mostrar) {
            if (!enLaApp) return;
            WidgetsInicio.mostrar(getApplicationContext(),mostrar);
            runOnUiThread(MainActivity.this::refrescarFlotante);
        }

        @JavascriptInterface
        public void desactivarWidgets() {
            if (!enLaApp) return;
            WidgetsInicio.desactivar(getApplicationContext());
            runOnUiThread(() -> {
                sesionSuperposicion = null;
                refrescarFlotante();
            });
        }

        @JavascriptInterface
        public void reactivarWidgets() {
            if (!enLaApp) return;
            int modo = WidgetsInicio.reactivar(getApplicationContext());
            if (modo != WidgetsInicio.SIN_BARRA) ajustarBarra(true,modo == WidgetsInicio.CONTINUA);
            runOnUiThread(MainActivity.this::refrescarFlotante);
        }

        @JavascriptInterface
        public boolean widgetsPatrones() {
            return enLaApp;
        }

        @JavascriptInterface
        public boolean widgetsMetas() {
            return enLaApp;
        }

        @JavascriptInterface
        public String inicioTelefono() {
            return enLaApp ? InicioTelefono.estado(getApplicationContext()) : "{}";
        }

        @JavascriptInterface
        public boolean anadirAcceso(String destino) {
            return enLaApp && InicioTelefono.fijar(MainActivity.this, destino);
        }

        @JavascriptInterface
        public boolean anadirAjusteAgenda() {
            return enLaApp && AgendaTileService.solicitar(MainActivity.this);
        }

        @JavascriptInterface
        public void verAgendaRapida() {
            if (!enLaApp) return;
            runOnUiThread(() -> {
                if (enLaApp && !isFinishing() && !isDestroyed())
                    startActivity(new Intent(MainActivity.this, AgendaRapidaActivity.class)
                            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_EXCLUDE_FROM_RECENTS));
            });
        }

        @JavascriptInterface
        public boolean fijarMisWidgets() { return fijarWidget(MisWidgets.class); }

        @JavascriptInterface
        public void verMisWidgets() {
            if (!enLaApp) return;
            runOnUiThread(() -> {
                if (enLaApp && hasWindowFocus() && !isFinishing() && !isDestroyed())
                    startActivity(new Intent(MainActivity.this,PanelWidgetsActivity.class)
                            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK|Intent.FLAG_ACTIVITY_EXCLUDE_FROM_RECENTS));
            });
        }

        @JavascriptInterface
        public boolean fijarAgenda() {
            return fijarWidget(AgendaWidget.class);
        }

        @JavascriptInterface
        public boolean fijarPausa() {
            return fijarWidget(PausaWidget.class);
        }

        private boolean fijarWidget(Class<?> tipo) {
            if (!enLaApp || Build.VERSION.SDK_INT < 26) return false;
            try {
                AppWidgetManager manager = AppWidgetManager.getInstance(getApplicationContext());
                return manager.isRequestPinAppWidgetSupported() && manager.requestPinAppWidget(
                        new ComponentName(getApplicationContext(), tipo), null, null);
            } catch (RuntimeException e) {
                return false; // El usuario todavía puede elegirlo en el selector de widgets.
            }
        }

        @JavascriptInterface
        public String estadoWhatsApp() {
            return enLaApp ? WhatsAppRegla.estado(getApplicationContext()).json() : "{}";
        }

        @JavascriptInterface
        public void abrirBloqueos() {
            if (!enLaApp) return;
            runOnUiThread(() -> {
                if (enLaApp && hasWindowFocus() && !isFinishing() && !isDestroyed())
                    startActivity(new Intent(MainActivity.this, BloqueosActivity.class));
            });
        }

        @JavascriptInterface
        public void configurarWhatsApp() {
            if (!enLaApp) return;
            runOnUiThread(() -> {
                if (enLaApp && hasWindowFocus() && !isFinishing() && !isDestroyed())
                    startActivity(new Intent(MainActivity.this, WhatsAppPausaActivity.class)
                            .putExtra("configurar", true));
            });
        }

        @JavascriptInterface
        public boolean agendaTelefono(String agenda) {
            if (!enLaApp) return false;
            if ("".equals(agenda)) runOnUiThread(() -> sesionSuperposicion = null);
            return AgendaTelefono.guardar(getApplicationContext(), agenda);
        }

        @JavascriptInterface
        public boolean canalAgendaPermitido() {
            return enLaApp && AgendaTelefono.canalPermitido(getApplicationContext());
        }

        @JavascriptInterface
        public boolean canalActividadPermitido() {
            return enLaApp && canalPermitido(AvisoReceptor.CANAL_AGENDA);
        }

        private boolean canalPermitido(String id) {
            if (Build.VERSION.SDK_INT < 26) return true;
            NotificationManager nm = getSystemService(NotificationManager.class);
            NotificationChannel canal = nm == null ? null : nm.getNotificationChannel(id);
            return canal == null || canal.getImportance() != NotificationManager.IMPORTANCE_NONE;
        }

        @JavascriptInterface
        public void activarAgenda(boolean resumen) {
            activarAvisosPara(resumen ? AgendaTelefono.CANAL : AvisoReceptor.CANAL_AGENDA);
        }

        @JavascriptInterface
        public boolean configurarDesconexion(String plan) {
            return enLaApp && DesconexionReceptor.configurar(getApplicationContext(), plan);
        }

        @JavascriptInterface
        public boolean canalDesconexionPermitido() {
            return enLaApp && DesconexionReceptor.canalPermitido(getApplicationContext());
        }

        @JavascriptInterface
        public void activarDesconexion() {
            activarAvisosPara(DesconexionReceptor.CANAL);
        }

        @JavascriptInterface
        public void activarAvisos() {
            activarAvisosPara(AvisoReceptor.CANAL_SILENCIO);
        }

        // El botón de ajustes nunca pide permisos. La web solo puede elegir estos canales de la app.
        @JavascriptInterface
        public void ajustesNotificaciones(String tipo) {
            if (!enLaApp || tipo == null) return;
            final String canal;
            switch (tipo) {
                case "agenda": canal = AvisoReceptor.CANAL_AGENDA; break;
                case "resumen": canal = AgendaTelefono.CANAL; break;
                case "desconexion": canal = DesconexionReceptor.CANAL; break;
                case "temporizador": canal = AvisoReceptor.CANAL; break;
                case "sueno": canal = AvisoReceptor.CANAL_SILENCIO; break;
                case "todos": canal = null; break;
                default: return;
            }
            runOnUiThread(() -> abrirAjustesNotificaciones(canal));
        }

        private void activarAvisosPara(String canal) {
            if (!enLaApp) return;
            runOnUiThread(() -> {
                if (!enLaApp || isFinishing() || isDestroyed() || pedirAvisos(true)) return;
                if (!avisosPermitidos()) abrirAjustesNotificaciones(null);
                else if (!canalPermitido(canal)) abrirAjustesNotificaciones(canal);
                else actualizarPermisoAvisos();
            });
        }

        private void abrirAjustesNotificaciones(String canal) {
            if (!enLaApp) return;
            if (Build.VERSION.SDK_INT >= 26) {
                // Incluso antes del primer aviso, abrir el canal exacto que eligió la persona.
                AvisoReceptor.prepararCanales(getApplicationContext());
                NotificationManager nm = getSystemService(NotificationManager.class);
                if (canal != null && avisosPermitidos() && nm != null && nm.getNotificationChannel(canal) != null) {
                    Intent detalle = new Intent(Settings.ACTION_CHANNEL_NOTIFICATION_SETTINGS)
                            .putExtra(Settings.EXTRA_APP_PACKAGE, getPackageName())
                            .putExtra(Settings.EXTRA_CHANNEL_ID, canal);
                    try { startActivity(detalle); return; } catch (ActivityNotFoundException | SecurityException ignored) { }
                }
                Intent avisos = new Intent(Settings.ACTION_APP_NOTIFICATION_SETTINGS)
                        .putExtra(Settings.EXTRA_APP_PACKAGE, getPackageName());
                try { startActivity(avisos); return; } catch (ActivityNotFoundException | SecurityException ignored) { }
            }
            Intent ajustes = new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.parse("package:" + getPackageName()));
            try { startActivity(ajustes); }
            catch (ActivityNotFoundException | SecurityException e) { aviso(getString(R.string.sin_app)); }
        }

        @JavascriptInterface
        public boolean avisoExacto() {
            return !enLaApp || AvisoReceptor.exacto(getApplicationContext());
        }

        @JavascriptInterface
        public void permitirExacto() {
            if (!enLaApp) return;
            runOnUiThread(MainActivity.this::abrirAjusteExacto);
        }

        // Google Tasks y Calendar con el permiso de Google del teléfono (servicios de Google Play), sin iniciar sesión en el WebView.
        // La respuesta llega a la página en window.opGToken(reqId, json).
        @JavascriptInterface
        public boolean googleDisponible() { return enLaApp; }

        @JavascriptInterface
        public void googleToken(String reqId, boolean interactivo, boolean cal) {
            if (!enLaApp) return;
            String id = corto(reqId, 100);
            runOnUiThread(() -> pedirGoogle(id, interactivo, cal));
        }

        // Un token que Google rechazó (401) o que se desconectó: Google Play no lo vuelve a dar.
        @JavascriptInterface
        public void googleOlvidar(String token) {
            if (!enLaApp || token == null || token.isEmpty()) return;
            String t = corto(token, 4096);
            new Thread(() -> { try { GoogleAuthUtil.clearToken(getApplicationContext(), t); } catch (Exception ignorado) { } }).start();
        }
    }

    // ---------- Permiso de Google (AuthorizationClient). Errores para la página: no_registrada (la app no está en Google Cloud o la
    // huella no coincide), cancelado, sin_play, necesita_permiso (sin ventana: hace falta un toque), ocupado, error.
    void pedirGoogle(String id, boolean interactivo, boolean cal) {
        try {
            if (GoogleApiAvailability.getInstance().isGooglePlayServicesAvailable(this) != ConnectionResult.SUCCESS) { googleError(id, "sin_play", ""); return; }
            if (interactivo && googlePendiente != null) { googleError(id, "ocupado", ""); return; }
            List<Scope> sc = new ArrayList<>();
            sc.add(new Scope(G_TASKS));
            if (cal) sc.add(new Scope(G_CAL));
            AuthorizationRequest pedido = AuthorizationRequest.builder().setRequestedScopes(sc).build();
            Identity.getAuthorizationClient(this).authorize(pedido)
                    .addOnSuccessListener(this, r -> {
                        if (!r.hasResolution()) { googleListo(id, r); return; }
                        if (!interactivo || r.getPendingIntent() == null) { googleError(id, "necesita_permiso", ""); return; }
                        if (googlePendiente != null) { googleError(id, "ocupado", ""); return; }
                        try {
                            googlePendiente = id;
                            IntentSender is = r.getPendingIntent().getIntentSender();
                            startIntentSenderForResult(is, REQ_GOOGLE, null, 0, 0, 0);
                        } catch (IntentSender.SendIntentException e) {
                            googlePendiente = null;
                            googleError(id, "error", "No se abrió la ventana de Google.");
                        }
                    })
                    .addOnFailureListener(this, e -> googleFallo(id, e));
        } catch (Exception e) {
            googleFallo(id, e);
        }
    }

    void googleListo(String id, AuthorizationResult r) {
        String tok = r == null ? null : r.getAccessToken();
        if (tok == null || tok.isEmpty()) { googleError(id, "error", "Google no dio el permiso."); return; }
        try {
            JSONObject o = new JSONObject();
            o.put("ok", true);
            o.put("token", tok);
            JSONArray a = new JSONArray();
            List<String> g = r.getGrantedScopes();
            if (g != null) for (String x : g) a.put(x);
            o.put("scopes", a);
            googleResponder(id, o);
        } catch (Exception e) {
            googleError(id, "error", "");
        }
    }

    void googleFallo(String id, Exception e) {
        if (e instanceof ApiException) {
            int c = ((ApiException) e).getStatusCode();
            if (c == CommonStatusCodes.DEVELOPER_ERROR) { googleError(id, "no_registrada", ""); return; }
            if (c == CommonStatusCodes.CANCELED) { googleError(id, "cancelado", ""); return; }
            if (c == CommonStatusCodes.API_NOT_CONNECTED || c == CommonStatusCodes.SERVICE_DISABLED || c == CommonStatusCodes.SERVICE_VERSION_UPDATE_REQUIRED) { googleError(id, "sin_play", ""); return; }
            googleError(id, "error", "Código " + c);
            return;
        }
        String m = e == null ? "" : e.getClass().getSimpleName();
        googleError(id, "error", corto(m, 120));
    }

    void googleError(String id, String cod, String msg) {
        try {
            JSONObject o = new JSONObject();
            o.put("ok", false);
            o.put("error", cod);
            o.put("msg", msg == null ? "" : msg);
            googleResponder(id, o);
        } catch (Exception ignorado) { }
    }

    void googleResponder(String id, JSONObject o) {
        String js = "(function(){try{if(typeof window.opGToken==='function')window.opGToken(" + JSONObject.quote(id) + "," + JSONObject.quote(o.toString()) + ")}catch(e){}})()";
        runOnUiThread(() -> {
            if (web == null) return;
            if (cargada && enLaApp) web.evaluateJavascript(js, null); else googleRespuesta = js;   // se entrega en onPageFinished
        });
    }

    static String corto(String t, int n) { if (t == null) return ""; return t.length() > n ? t.substring(0, n) : t; }

    private boolean solicitandoAvisos;

    // Solo el botón de activar puede volver a pedir permiso tras una denegación.
    // true significa que ya hay un diálogo en curso y no hay que abrir Ajustes.
    private boolean pedirAvisos(boolean explicito) {
        if (solicitandoAvisos || salud.ocupada()) return true;
        if (!enLaApp || (!explicito && !AvisoReceptor.appVisible) || isFinishing() || isDestroyed() || Build.VERSION.SDK_INT < 33
                || checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) == PackageManager.PERMISSION_GRANTED) return false;
        SharedPreferences p = getSharedPreferences(AvisoReceptor.PREFS, MODE_PRIVATE);
        if (p.getBoolean("pidio_avisos", false)
                && (!explicito || !shouldShowRequestPermissionRationale(Manifest.permission.POST_NOTIFICATIONS))) return false;
        solicitandoAvisos = true;
        AgendaFlotante.durantePermiso(true);
        p.edit().putBoolean("pidio_avisos", true).apply();
        requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS}, REQ_AVISOS);
        return true;
    }

    // Android 12+: el ajuste «Alarmas y recordatorios» de esta app (para el aviso a la hora exacta).
    void abrirAjusteExacto() {
        if (Build.VERSION.SDK_INT < 31) return;
        try {
            startActivity(new Intent(Settings.ACTION_REQUEST_SCHEDULE_EXACT_ALARM, Uri.parse("package:" + getPackageName())));
        } catch (Exception e) {
            try { startActivity(new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.parse("package:" + getPackageName()))); }
            catch (Exception e2) { aviso(getString(R.string.sin_app)); }
        }
    }

    // «✓ Hecho», «+5 min» o tocar el aviso: la página lo hace (window.opTempAccion). Solo con la firma de esta app (la llevan los
    // avisos que crea AvisoReceptor), así otra app no puede pedirlo abriendo la actividad.
    void accionDelAviso(Intent i) {
        if (i == null) return;
        boolean panel = AbrirAgendaActivity.ABRIR.equals(i.getAction());
        boolean meditar = PausaActivity.MEDITAR.equals(i.getAction());
        String seccion = WidgetsAgenda.ABRIR_PATRONES.equals(i.getAction())
                ? WidgetsAgenda.seccionPatrones(i.getStringExtra("grupoWidget")) : null;
        if (panel || meditar || seccion != null || AgendaTelefono.ABRIR.equals(i.getAction())) {
            // Solo destinos fijos. Nunca se pasa texto de una aplicación externa a la página.
            int dia = i.getIntExtra("diaAgenda", 0);
            String abrir = panel && i.getBooleanExtra("elegirWidgets",false) ? "window.opAbrirMisWidgets?.()"
                    : panel ? "window.opAbrirAgendaTelefono?.()"
                    : meditar ? "window.abrirMeditacion?.()"
                    : seccion != null ? "typeof window.opAbrirPatrones==='function'?window.opAbrirPatrones('"
                            + seccion + "'):location.assign('?v=patrones&pt=" + seccion + "')"
                    : dia >= 1 && dia <= 6 ? "window.opAbrirAgendaDia?.(" + dia + ")"
                    : "window.opAbrirAgendaHoy?.()";
            if (cargada && enLaApp && web != null) web.evaluateJavascript(abrir, null);
            else accionPendiente = abrir;
            return;
        }
        String acc = i.getStringExtra(AvisoReceptor.EXTRA_ACC);
        if (acc == null) return;
        String f = i.getStringExtra(AvisoReceptor.EXTRA_FIRMA), id = i.getStringExtra(AvisoReceptor.EXTRA_ID);
        i.removeExtra(AvisoReceptor.EXTRA_ACC);
        if (f == null || !f.equals(AvisoReceptor.firma(this))) return;
        if (!acc.equals("hecho") && !acc.equals("mas5")) acc = "ver";
        NotificationManagerCompat.from(this).cancel(id == null ? "" : corto(id, 300), AvisoReceptor.ID_AVISO);
        String js = "(function(){try{return typeof window.opTempAccion==='function'?!!window.opTempAccion(" + JSONObject.quote(acc) + ","
                + JSONObject.quote(corto(id, 300)) + "):null}catch(e){return null}})()";
        if (cargada && web != null) web.evaluateJavascript(js, null); else accionPendiente = js;
    }

    // ---------- Atrás: primero lo que la app sabe cerrar (hojas, diálogos, volver a Inicio); si no queda nada, sale.
    @SuppressWarnings("deprecation")
    @Override
    public void onBackPressed() {
        if (sinRed.getVisibility() == View.VISIBLE && !web.canGoBack()) { finish(); return; }
        web.evaluateJavascript("(function(){try{return typeof window.opAtras==='function'?!!window.opAtras():null}catch(e){return null}})()", r -> {
            if ("true".equals(r)) return;
            if (!"false".equals(r) && web.canGoBack()) { web.goBack(); return; }
            finish();
        });
    }

    @Override
    protected void onNewIntent(Intent i) {
        super.onNewIntent(i);
        setIntent(i);
        accionDelAviso(i);
        Uri u = i.getData();
        if (u != null && esDeLaApp(u)) web.loadUrl(u.toString());
    }

    @Override
    protected void onSaveInstanceState(Bundle out) {
        super.onSaveInstanceState(out);
        web.saveState(out);
        out.putInt("turnoDictado", turnoDictado);
        if (googlePendiente != null) out.putString("googlePendiente", googlePendiente);
    }

    @Override
    protected void onResume() {
        super.onResume();
        AvisoReceptor.appVisible = true;   // a la vista, el temporizador suena en la página (la alarma no avisa)
        AgendaFlotante.preferencias(this).registerOnSharedPreferenceChangeListener(cambioFlotante);
        if (AgendaFlotante.continua(this) && !Settings.canDrawOverlays(this)) AgendaFlotante.apagar(this);
        AgendaFlotante.visibilidadApp();
        web.onResume();
        actualizarPermisoAvisos();
        if (sesionSuperposicion != null) {
            String sesion = sesionSuperposicion;
            sesionSuperposicion = null;
            if (!sesion.equals(WidgetsExternos.sesion(this))) return;
            if (Settings.canDrawOverlays(this)) iniciarFlotante(continuaEsperada);
            else aviso("La barra sigue apagada. Puedes usar Ajustes rápidos sin este permiso.");
        }
    }

    private void confirmarFlotante(boolean continua) {
        if (!hasWindowFocus() || !AgendaFlotante.disponible()) return;
        String sesion = WidgetsExternos.sesion(this);
        if (sesion.isEmpty()) { aviso("Abre Agenda para actualizar tus widgets."); return; }
        boolean permiso = Settings.canDrawOverlays(this);
        String mensaje = continua
                ? "Verás tus widgets sobre las apps, incluso al cerrar Organización Personal. Se intentarán recuperar al reiniciar el teléfono. "
                  + "Puedes mover la barra o apagarla con × o desde la notificación."
                : "Verás la agenda o los widgets elegidos sobre otras apps. Toca la barra para ver la agenda, ocultar los títulos o quitarla.";
        new android.app.AlertDialog.Builder(this)
                .setTitle(continua ? "Activar barra 24/7" : "Agenda sobre otras apps")
                .setMessage(mensaje + " Puede mostrar datos personales. No lee otras pantallas."
                        + (permiso ? "" : "\n\nEn Android, selecciona Organización Personal, permite mostrar sobre otras apps y vuelve aquí."))
                .setNegativeButton("Cancelar",null)
                .setPositiveButton(permiso ? "Activar" : "Abrir permiso", (d, cual) -> {
                    if (!enLaApp || isFinishing() || isDestroyed() || !sesion.equals(WidgetsExternos.sesion(this))) return;
                    if (Settings.canDrawOverlays(this)) { iniciarFlotante(continua); return; }
                    continuaEsperada = continua;
                    sesionSuperposicion = sesion;
                    try {
                        startActivity(new Intent(Settings.ACTION_MANAGE_OVERLAY_PERMISSION, Uri.parse("package:" + getPackageName())));
                    } catch (ActivityNotFoundException | SecurityException e) {
                        sesionSuperposicion = null;
                        aviso("En Ajustes de Android, busca Mostrar sobre otras apps.");
                    }
                }).show();
    }

    private void iniciarFlotante(boolean continua) {
        if (!enLaApp || !AgendaFlotante.disponible() || !Settings.canDrawOverlays(this)) return;
        try {
            AgendaFlotante.iniciar(this,continua);
            refrescarFlotante();
        } catch (RuntimeException e) {
            aviso("El teléfono no pudo mostrar la barra. Prueba Ajustes rápidos.");
        }
    }

    private void refrescarFlotante() {
        if (web != null) web.postDelayed(() -> {
            if (enLaApp && !isDestroyed() && !isFinishing()) web.evaluateJavascript("window.opEstadoInicio?.()", null);
        }, 400);
    }

    @Override
    public void onRequestPermissionsResult(int requestCode, String[] permissions, int[] grantResults) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults);
        if (salud.permiso(requestCode,permissions,grantResults)) return;
        if (requestCode != REQ_AVISOS) return;
        solicitandoAvisos = false;
        AgendaFlotante.durantePermiso(false);
        // Si Android interrumpió la petición no contarla como una denegación.
        if (grantResults.length == 0) AvisoReceptor.prefs(this).edit().remove("pidio_avisos").apply();
        actualizarPermisoAvisos();
    }

    private void actualizarPermisoAvisos() {
        AgendaTelefono.actualizar(getApplicationContext());
        DesconexionReceptor.actualizar(getApplicationContext());
        if (web != null && cargada && enLaApp) web.evaluateJavascript("window.opActualizarAvisos?.()", null);
    }

    @Override
    protected void onPause() {
        AvisoReceptor.appVisible = false;
        AgendaFlotante.preferencias(this).unregisterOnSharedPreferenceChangeListener(cambioFlotante);
        AgendaFlotante.visibilidadApp();
        web.onPause();
        CookieManager.getInstance().flush();
        super.onPause();
    }

    @Override
    protected void onDestroy() {
        salud.limpiar();
        if (solicitandoAvisos) AgendaFlotante.durantePermiso(false);
        if (web != null) {
            root.removeView(web);
            web.destroy();
        }
        super.onDestroy();
    }
}
