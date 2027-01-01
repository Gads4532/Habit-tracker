package io.github.gads4532.organizacion;

import android.app.Activity;
import android.content.Intent;
import android.os.Bundle;

/** Abre el panel desde Chrome sin crear otro WebView ni trasladar datos del navegador. */
public final class AbrirAgendaActivity extends Activity {
    static final String ABRIR = "io.github.gads4532.organizacion.ABRIR_AGENDA_TELEFONO";

    @Override protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        Intent enlace = getIntent();
        if (Intent.ACTION_VIEW.equals(enlace.getAction())
                && "organizacionpersonal://agenda/telefono".equals(enlace.getDataString())) {
            startActivity(new Intent(this, MainActivity.class).setAction(ABRIR)
                    .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_SINGLE_TOP | Intent.FLAG_ACTIVITY_CLEAR_TOP));
        }
        finish();
    }
}
