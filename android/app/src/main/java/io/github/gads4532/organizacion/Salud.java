package io.github.gads4532.organizacion;

import android.app.AlertDialog;
import android.content.Context;
import android.content.pm.PackageManager;
import android.os.Build;
import android.webkit.WebView;

import org.json.JSONObject;

/**
 * Una lectura autorizada por vez. No se guardan importaciones, permisos, cuentas
 * o respuestas en el puente. Tras cambiar de documento la solicitud deja de existir.
 */
final class Salud {
    enum Medida {
        PASOS("pasos","pasos","pasos","READ_STEPS"),
        DISTANCIA("distancia","distancia recorrida","km","READ_DISTANCE"),
        EJERCICIO("ejercicio","tiempo de ejercicio","min","READ_EXERCISE"),
        PESO("peso","último peso registrado","kg","READ_WEIGHT");

        final String clave, nombre, unidad, permiso;
        Medida(String clave, String nombre, String unidad, String permiso) {
            this.clave = clave;
            this.nombre = nombre;
            this.unidad = unidad;
            this.permiso = "android.permission.health." + permiso;
        }
        static Medida de(String clave) {
            for (Medida m : values()) if (m.clave.equals(clave)) return m;
            return null;
        }
    }

    private static final int PRIMER_PERMISO = 0x3000;
    private static final int ULTIMO_PERMISO = 0x3fff;
    private final MainActivity app;
    private Consulta actual;
    private AlertDialog dialogo;
    private int turno = PRIMER_PERMISO;
    private int pidiendo = -1;

    Salud(MainActivity app) { this.app = app; }
    boolean ocupada() { return actual != null; }

    static boolean disponible(Context contexto) {
        return Build.VERSION.SDK_INT >= 34 && SaludAndroid.disponible(contexto);
    }

    static boolean formato(String id, String medida, String fecha) {
        return id != null && id.length() == 36 && id.matches("(?i)[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}")
                && Medida.de(medida) != null && fecha != null && fecha.length() == 10
                && fecha.matches("[0-9]{4}-[0-9]{2}-[0-9]{2}");
    }

    // El puente se expone a los marcos. Solo la página principal conoce el UUID
    // del gesto y puede validar que siguen activos la cuenta y el formulario.
    static final class Consulta {
        final long pagina;
        final String id, fecha, condicion;
        final Medida m;
        Consulta(long pagina, String id, Medida m, String fecha) {
            this.pagina = pagina;
            this.id = id;
            this.m = m;
            this.fecha = fecha;
            String raiz = MainActivity.PATH;
            condicion = "window===window.top && location.origin==='https://" + MainActivity.HOST
                    + "' && ['" + raiz + "','" + raiz + "index.html','" + raiz.substring(0, raiz.length()-1)
                    + "'].includes(location.pathname) && typeof window.opSalud==='function'"
                    + " && window.opSalud.id===" + JSONObject.quote(id)
                    + " && window.opSalud.metrica===" + JSONObject.quote(m.clave)
                    + " && window.opSalud.fecha===" + JSONObject.quote(fecha)
                    + " && window.opSalud.vigente()===true";
        }
    }

    void abrir(long pagina, String id, String medida, String fecha) {
        if (!formato(id,medida,fecha)) return;
        WebView web = app.webSalud(pagina);
        if (web == null) return;
        Consulta c = new Consulta(pagina,id,Medida.de(medida),fecha);
        web.evaluateJavascript(c.condicion, activa -> {
            if (!"true".equals(activa) || app.webSalud(pagina)==null) return;
            if (actual != null || app.otroPermiso()) {
                if (actual == null || !actual.id.equals(id)) enviar(c,"ocupado",null);
                return;
            }
            actual = c;
            if (!disponible(app)) { terminar(c,"no_disponible",null); return; }
            if (!SaludAndroid.fechaValida(fecha)) { terminar(c,"fecha",null); return; }
            // Android concede permisos para todo el perfil del teléfono. Incluso si ya los
            // concedió, cada lectura exige confirmación en una ventana nativa.
            dialogo = new AlertDialog.Builder(app)
                    .setTitle("Leer " + c.m.nombre + " · " + c.fecha)
                    .setMessage("Health Connect compartirá ese dato del perfil de este teléfono con la cuenta abierta en Organización Personal. "
                            + "Comprueba que sea la tuya. Si guardas el registro, se aplicará tu configuración de sincronización.")
                    .setNegativeButton("Cancelar",(d,w)->terminar(c,"cancelado",null))
                    .setOnCancelListener(d->terminar(c,"cancelado",null))
                    .setPositiveButton("Leer dato",(d,w)->validar(c,true))
                    .create();
            dialogo.show();
        });
    }

    private void validar(Consulta c, boolean pedir) {
        if (actual != c) return;
        WebView web = app.webSalud(c.pagina);
        if (web == null) { limpiar(); return; }
        web.evaluateJavascript(c.condicion, activa -> {
            if (actual != c) return;
            if (!"true".equals(activa) || app.webSalud(c.pagina)==null) { limpiar(); return; }
            if (Build.VERSION.SDK_INT < 34 || !disponible(app)) { terminar(c,"no_disponible",null); return; }
            if (app.checkSelfPermission(c.m.permiso) == PackageManager.PERMISSION_GRANTED) {
                SaludAndroid.leer(app,c.m,c.fecha,(estado,valor)->terminar(c,estado,valor));
            } else if (pedir && !app.otroPermiso()) {
                turno = turno >= ULTIMO_PERMISO ? PRIMER_PERMISO : turno+1;
                pidiendo = turno;
                AgendaFlotante.durantePermiso(true);
                try { app.requestPermissions(new String[]{c.m.permiso}, pidiendo); }
                catch (RuntimeException e) { terminar(c,"permiso",null); }
            } else terminar(c,"permiso",null);
        });
    }

    static boolean autorizado(Medida m,String[] nombres,int[] resultados) {
        return nombres.length==1 && resultados.length==1 && m.permiso.equals(nombres[0])
                && resultados[0]==PackageManager.PERMISSION_GRANTED;
    }

    boolean permiso(int codigo,String[] nombres,int[] resultados) {
        if (codigo < PRIMER_PERMISO || codigo > ULTIMO_PERMISO) return false;
        if (actual == null || pidiendo != codigo) return true;
        pidiendo = -1;
        AgendaFlotante.durantePermiso(false);
        if (autorizado(actual.m,nombres,resultados)) validar(actual,false);
        else terminar(actual,resultados.length==0?"cancelado":"permiso",null);
        return true;
    }

    private void terminar(Consulta c,String estado,Double valor) {
        if (actual != c) return;
        limpiar();
        enviar(c,estado,valor);
    }

    private void enviar(Consulta c,String estado,Double valor) {
        WebView web = app.webSalud(c.pagina);
        if (web == null) return;
        String js = "if (" + c.condicion + ") window.opSalud(" + JSONObject.quote(c.id) + ","
                + JSONObject.quote(estado) + "," + (valor==null?"null":valor.toString())
                + "," + JSONObject.quote(c.m.unidad) + ");";
        web.evaluateJavascript(js,null);
    }

    void limpiar() {
        actual=null;
        if (dialogo!=null) dialogo.dismiss();
        dialogo=null;
        if (pidiendo!=-1) AgendaFlotante.durantePermiso(false);
        pidiendo=-1;
    }
}
