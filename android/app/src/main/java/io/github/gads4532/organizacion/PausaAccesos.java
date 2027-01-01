package io.github.gads4532.organizacion;

import android.app.Activity;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.pm.ActivityInfo;
import android.content.pm.PackageManager;
import android.content.pm.ShortcutInfo;
import android.content.pm.ShortcutManager;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.Rect;
import android.graphics.drawable.Drawable;
import android.graphics.drawable.Icon;
import android.net.Uri;
import android.os.Build;

import java.util.HashSet;
import java.util.Set;

/** El único destino del icono fijado es la pantalla previa de Pausa. */
final class PausaAccesos {
    private static final String PAUSA = "io.github.gads4532.organizacion.PAUSA_PREVIA";
    private static final String PREFIJO = "pausa.";

    private PausaAccesos() {}

    static boolean admite(Context c) {
        if (Build.VERSION.SDK_INT < 26) return false;
        ShortcutManager gestor = c.getSystemService(ShortcutManager.class);
        try {
            return gestor != null && gestor.isRequestPinShortcutSupported();
        } catch (IllegalStateException | SecurityException e) {
            return false;
        }
    }

    static Set<String> fijados(Context c) {
        Set<String> paquetes = new HashSet<>();
        if (Build.VERSION.SDK_INT < 26) return paquetes;
        ShortcutManager gestor = c.getSystemService(ShortcutManager.class);
        if (gestor == null) return paquetes;
        try {
            for (ShortcutInfo acceso : gestor.getPinnedShortcuts()) {
                String id = acceso.getId();
                if (acceso.isEnabled() && id.startsWith(PREFIJO)) paquetes.add(id.substring(PREFIJO.length()));
            }
        } catch (IllegalStateException | SecurityException ignored) { }
        return paquetes;
    }

    static boolean fijar(Activity a, String paquete) {
        if (Build.VERSION.SDK_INT < 26 || !admite(a)) return false;
        Intent destino = destino(a, paquete);
        if (destino == null) return false;
        PackageManager pm = a.getPackageManager();
        ShortcutManager gestor = a.getSystemService(ShortcutManager.class);
        try {
            ActivityInfo app = pm.getActivityInfo(destino.getComponent(), 0);
            CharSequence nombre = app.loadLabel(pm);
            if (nombre == null || nombre.length() == 0) nombre = paquete;
            ShortcutInfo acceso = new ShortcutInfo.Builder(a, PREFIJO + paquete)
                    .setActivity(new ComponentName(a, PausaActivity.class))
                    .setShortLabel(nombre)
                    .setLongLabel("Pausa · " + nombre)
                    .setIcon(icono(app.loadIcon(pm)))
                    .setIntent(pausa(a, paquete)).build();
            return gestor.requestPinShortcut(acceso, null);
        } catch (PackageManager.NameNotFoundException | IllegalStateException | IllegalArgumentException | SecurityException e) {
            return false;
        }
    }

    // No se admiten enlaces, actividades arbitrarias ni argumentos de la app de destino.
    static String paquete(Intent acceso) {
        if (acceso == null || !PAUSA.equals(acceso.getAction())) return null;
        Uri dato = acceso.getData();
        if (dato == null || !"package".equals(dato.getScheme()) || dato.getFragment() != null) return null;
        String valor = dato.getEncodedSchemeSpecificPart();
        return valor != null && valor.length() <= 255 && valor.matches("[a-zA-Z0-9_.]+") ? valor : null;
    }

    // En el widget la plantilla fija la acción y la actividad. Cada fila rellena solo la URI.
    static Intent pausa(Context c, String paquete) {
        Intent i = new Intent(c, PausaPreviaActivity.class).setAction(PAUSA)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_SINGLE_TOP
                        | Intent.FLAG_ACTIVITY_EXCLUDE_FROM_RECENTS);
        if (paquete != null) i.setData(Uri.fromParts("package", paquete, null));
        return i;
    }

    static Intent destino(Context c, String paquete) {
        if (paquete == null || paquete.equals(c.getPackageName()) || !PausaConfig.seleccion(c).contains(paquete)) return null;
        return PausaConfig.destino(c, paquete);
    }

    // El pequeño símbolo de pausa distingue el acceso del icono original del teléfono.
    private static Icon icono(Drawable original) {
        Bitmap imagen = Bitmap.createBitmap(192, 192, Bitmap.Config.ARGB_8888);
        Canvas lienzo = new Canvas(imagen);
        Rect limites = original.copyBounds();
        original.setBounds(10, 2, 190, 182);
        original.draw(lienzo);
        original.setBounds(limites);
        // Algunos lanzadores añaden su propia insignia en la esquina inferior derecha.
        lienzo.translate(38, 154);
        Paint p = new Paint(Paint.ANTI_ALIAS_FLAG);
        p.setColor(0xfff3f4ef);
        lienzo.drawCircle(0, 0, 36, p);
        p.setColor(0xff101819);
        lienzo.drawCircle(0, 0, 32, p);
        p.setColor(0xfff3f4ef);
        lienzo.drawRoundRect(-11, -13, -3, 13, 3, 3, p);
        lienzo.drawRoundRect(3, -13, 11, 13, 3, 3, p);
        return Icon.createWithBitmap(imagen);
    }
}
