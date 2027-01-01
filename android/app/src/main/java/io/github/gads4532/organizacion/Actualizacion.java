package io.github.gads4532.organizacion;

import android.content.Context;
import android.content.SharedPreferences;
import android.content.pm.PackageInfo;
import android.content.pm.PackageManager;
import android.content.pm.Signature;
import android.os.Build;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.Arrays;
import java.util.HashSet;

/** Descarga manual desde la publicación estable. El puente web nunca proporciona la URL ni el archivo. */
final class Actualizacion {
    static final String APK = "https://github.com/Gads4532/Habit-tracker/releases/download/android/organizacion-personal.apk";
    private static final int MAX = 40 * 1024 * 1024;
    final File archivo;
    final String version;

    private Actualizacion(File archivo, String version) {
        this.archivo = archivo;
        this.version = version;
    }

    static boolean origenValido(URL url) {
        return "https".equals(url.getProtocol()) && url.getUserInfo() == null
                && (url.getPort() == -1 || url.getPort() == 443)
                && ("github.com".equals(url.getHost()) || "release-assets.githubusercontent.com".equals(url.getHost()));
    }

    @SuppressWarnings("deprecation")
    static long codigo(PackageInfo p) {
        return Build.VERSION.SDK_INT >= 28 ? p.getLongVersionCode() : p.versionCode;
    }

    @SuppressWarnings("deprecation")
    private static Signature[] firmas(PackageInfo p) {
        if (Build.VERSION.SDK_INT < 28) return p.signatures;
        return p.signingInfo == null ? null : p.signingInfo.getApkContentsSigners();
    }

    static boolean comprobar(PackageInfo local, PackageInfo nueva) {
        if (nueva == null || !local.packageName.equals(nueva.packageName)
                || (nueva.splitNames != null && nueva.splitNames.length > 0))
            throw new SecurityException();
        Signature[] a = firmas(local), b = firmas(nueva);
        if (a == null || b == null || a.length == 0 || a.length != b.length ||
                !new HashSet<>(Arrays.asList(a)).equals(new HashSet<>(Arrays.asList(b))))
            throw new SecurityException();
        return codigo(nueva) > codigo(local);
    }

    @SuppressWarnings("deprecation")
    static Actualizacion buscar(Context c) throws IOException, PackageManager.NameNotFoundException {
        PackageManager pm = c.getPackageManager();
        int flags = Build.VERSION.SDK_INT >= 28 ? PackageManager.GET_SIGNING_CERTIFICATES : PackageManager.GET_SIGNATURES;
        PackageInfo local = pm.getPackageInfo(c.getPackageName(), flags);
        SharedPreferences prefs = c.getSharedPreferences("actualizaciones", Context.MODE_PRIVATE);
        URL url = new URL(APK);
        File dir = new File(c.getCacheDir(), "actualizaciones");
        if (!dir.isDirectory() && !dir.mkdirs()) throw new IOException();
        File[] restos = dir.listFiles();
        if (restos != null) for (File f : restos)
            if (f.lastModified() < System.currentTimeMillis() - 86400000L) f.delete();

        for (int salto = 0; salto < 4 && origenValido(url); salto++) {
            HttpURLConnection red = (HttpURLConnection) url.openConnection();
            red.setConnectTimeout(12000);
            red.setReadTimeout(20000);
            red.setUseCaches(false);
            red.setRequestProperty("Cache-Control", "no-cache");
            red.setInstanceFollowRedirects(false);
            File archivo = null;
            boolean entregar = false;
            try {
                int status = red.getResponseCode();
                if (status == 301 || status == 302 || status == 303 || status == 307 || status == 308) {
                    String destino = red.getHeaderField("Location");
                    if (destino == null) throw new IOException();
                    url = new URL(url, destino);
                    continue;
                }
                if (status != 200 || red.getContentLengthLong() > MAX) throw new IOException();
                String etiqueta = red.getHeaderField("ETag");
                if (etiqueta != null && !etiqueta.isEmpty() && etiqueta.equals(prefs.getString("etag", ""))
                        && prefs.getLong("codigo", -1) == codigo(local)) return null;
                archivo = File.createTempFile("app-", ".apk", dir);
                try (InputStream entrada = red.getInputStream(); FileOutputStream salida = new FileOutputStream(archivo)) {
                    byte[] datos = new byte[32768];
                    int total = 0;
                    for (int n; (n = entrada.read(datos)) != -1;) {
                        total += n;
                        if (total > MAX || Thread.currentThread().isInterrupted()) throw new IOException();
                        salida.write(datos, 0, n);
                    }
                    if (total == 0 || (red.getContentLengthLong() > 0 && total != red.getContentLengthLong()))
                        throw new IOException();
                }
                PackageInfo nueva = pm.getPackageArchiveInfo(archivo.getPath(), flags);
                entregar = comprobar(local, nueva);
                prefs.edit().putString("etag", etiqueta).putLong("codigo", codigo(nueva)).apply();
                return entregar ? new Actualizacion(archivo, nueva.versionName) : null;
            } finally {
                red.disconnect();
                if (archivo != null && !entregar) archivo.delete();
            }
        }
        throw new IOException();
    }
}
