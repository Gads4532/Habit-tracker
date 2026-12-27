package io.github.gads4532.organizacion;

import android.app.Activity;
import android.os.Bundle;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

/** Android puede abrir esta explicación antes de conceder permisos. No inicia lecturas. */
public final class SaludPermisosActivity extends Activity {
    @Override protected void onCreate(Bundle estado) {
        super.onCreate(estado);
        ScrollView pagina=new ScrollView(this);
        LinearLayout contenido=new LinearLayout(this);
        contenido.setOrientation(LinearLayout.VERTICAL);
        int margen=Math.round(24*getResources().getDisplayMetrics().density);
        contenido.setPadding(margen,margen*2,margen,margen*2);
        TextView titulo=new TextView(this);
        titulo.setText("Tus datos de Health Connect");
        titulo.setTextSize(24);
        contenido.addView(titulo);
        TextView texto=new TextView(this);
        texto.setPadding(0,margen,0,margen);
        texto.setTextSize(17);
        texto.setText("Organización Personal puede consultar los pasos, la distancia recorrida, el tiempo de ejercicio o el último peso de una fecha para ayudarte a registrar tu progreso.\n\n"
                + "Tú eliges el dato y la fecha. Solo pedimos el permiso de lectura correspondiente y confirmas cada consulta. No escribimos datos en Health Connect ni hacemos consultas en segundo plano.\n\n"
                + "El resultado se muestra en la cuenta abierta en la app. Si guardas el registro, se conservará como parte de tus datos y se sincronizará si usas una cuenta en la nube. Comprueba tu perfil si compartes este teléfono.\n\n"
                + "Puedes retirar el acceso en Health Connect, en Permisos de aplicaciones. Esto no borra los registros que ya hayas guardado en Organización Personal.");
        contenido.addView(texto);
        Button cerrar=new Button(this);
        cerrar.setText("Cerrar");
        cerrar.setOnClickListener(v->finish());
        contenido.addView(cerrar);
        pagina.addView(contenido);
        setContentView(pagina);
    }
}
