package io.github.gads4532.organizacion;

import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;

import java.text.SimpleDateFormat;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Date;
import java.util.List;
import java.util.Locale;
import java.util.regex.Pattern;

/** Contenido común para el widget de inicio y la agenda flotante. */
final class WidgetsAgenda {
    static final String[] TIPOS = {"agenda", "habitos", "tareas", "estudio", "metas", "meditacion", "sueno", "pausa",
            "elegidas", "areas", "reto", "medibles", "evitar", "diario", "precision", "historial", "anual"};
    static final String ABRIR_PATRONES = "io.github.gads4532.organizacion.ABRIR_PATRONES";
    private static final Pattern MEDITAR = Pattern.compile("\\b(meditar|meditaci[oó]n|medito|mindfulness)\\b", Pattern.CASE_INSENSITIVE | Pattern.UNICODE_CASE);

    private WidgetsAgenda() {}

    static boolean valido(String tipo) {
        for (String id : TIPOS) if (id.equals(tipo)) return true;
        return false;
    }

    static String nombre(String tipo) {
        if (tipo == null) return "";
        switch (tipo) {
            case "agenda": return "Agenda";
            case "habitos": return "Hábitos";
            case "tareas": return "Tareas";
            case "estudio": return "Estudio";
            case "metas": return "Metas";
            case "meditacion": return "Meditación";
            case "sueno": return "Sueño";
            case "pausa": return "Pausa";
            case "elegidas": return "Mi selección";
            case "areas": return "Áreas de vida";
            case "reto": return "Desafío";
            case "medibles": return "Metas medibles";
            case "evitar": return "Dejar un hábito";
            case "diario": return "Mi día";
            case "precision": return "Precisión de hábito";
            case "historial": return "Historial de hábito";
            case "anual": return "Progreso del año";
            default: return "";
        }
    }

    // «metas» ya identifica las metas de consistencia de Agenda. Las de Patrones
    // tienen su propio acceso. Nunca se reenvían nombres de sección arbitrarios.
    static String seccionPatrones(String tipo) {
        if (tipo == null) return null;
        switch (tipo) {
            case "areas": case "anual": return "areas";
            case "reto": case "precision": case "historial": return "reto";
            case "medibles": return "metas";
            case "evitar": return "evitar";
            case "diario": return "diario";
            default: return null;
        }
    }

    // Antes de incluir el grupo en la copia, el tipo podía ser «Hábito · Rutina · Salud».
    private static String grupoAnterior(AgendaTelefono.Fila f) {
        int corte = f.tipo.indexOf(" · ");
        String clase = corte < 0 ? f.tipo : f.tipo.substring(0, corte);
        switch (clase) {
            case "Hábito": case "Rutina":
                return MEDITAR.matcher(f.titulo).find() ? "meditacion" : "habitos";
            case "Tarea": case "Tarea recurrente": return "tareas";
            case "Estudio": case "Examen": return "estudio";
            case "Meta de consistencia": case "Meta": return "metas";
            case "Meditación": return "meditacion";
            case "Sueño": return "sueno";
            case "Actividad": return f.tipo.endsWith(" · Estudio") ? "estudio" : "";
            default: return "";
        }
    }

    static List<AgendaTelefono.Fila> filas(AgendaTelefono.Dia dia, String tipo) {
        if (dia == null || !valido(tipo) || "pausa".equals(tipo) || seccionPatrones(tipo) != null)
            return Collections.emptyList();
        if ("agenda".equals(tipo)) return dia.filas;
        List<AgendaTelefono.Fila> elegidas = new ArrayList<>();
        for (AgendaTelefono.Fila f : dia.filas) {
            if ("elegidas".equals(tipo)) {
                if (f.elegida) elegidas.add(f);
                continue;
            }
            String grupo = valido(f.grupo) ? f.grupo : grupoAnterior(f);
            if (tipo.equals(grupo) || ("habitos".equals(tipo) && "meditacion".equals(grupo)
                    && (f.tipo.equals("Hábito") || f.tipo.startsWith("Hábito · ")))) {
                elegidas.add(f);
            }
        }
        return elegidas;
    }

    private static String hora12(String hora) {
        int h = Integer.parseInt(hora.substring(0, 2));
        return ((h + 11) % 12 + 1) + hora.substring(2) + (h < 12 ? " AM" : " PM");
    }

    static String horaCama(Context c) {
        SharedPreferences p = c.getSharedPreferences(AgendaTelefono.CANAL, Context.MODE_PRIVATE);
        String hora = p.getString("horaCama", "");
        if (hora.isEmpty()) hora = p.getString("acostarse", "");
        return hora.matches("([01][0-9]|2[0-3]):[0-5][0-9]") ? hora12(hora) : "";
    }

    static List<String> tarjetas(Context c, AgendaTelefono.Dia dia, String tipo) {
        if ("elegidas".equals(tipo)) {
            List<String> resumenes = new ArrayList<>();
            for (AgendaTelefono.Fila f : filas(dia,tipo)) {
                String hora = f.hora.isEmpty() ? "Sin hora" : hora12(f.hora);
                resumenes.add((f.hecha ? "✓ " : "") + hora + " · " + f.titulo);
            }
            if (!resumenes.isEmpty()) return resumenes;
        }
        return Collections.singletonList(resumen(c,dia,tipo));
    }

    static String resumen(Context c, AgendaTelefono.Dia dia, String tipo) {
        if (!valido(tipo)) return "";
        if (seccionPatrones(tipo) != null) return WidgetsElegidos.resumenPatrones(c, tipo);
        if ("pausa".equals(tipo)) return "Elegir aplicaciones";
        if ("sueno".equals(tipo)) {
            String cama = horaCama(c);
            if (!cama.isEmpty()) return "Acostarse · " + cama;
        }
        List<AgendaTelefono.Fila> items = filas(dia, tipo);
        if (items.isEmpty() && "meditacion".equals(tipo)) return "Iniciar meditación";
        if (dia == null) return "Abre Agenda para actualizar";
        if (items.isEmpty()) return "elegidas".equals(tipo) ? "Sin actividades elegidas hoy" : "Sin actividades hoy";

        // La copia viene ordenada por inicio, con las actividades sin hora al final.
        String ahora = new SimpleDateFormat("HH:mm", Locale.US).format(new Date());
        AgendaTelefono.Fila atrasada = null;
        for (AgendaTelefono.Fila f : items) {
            if (f.hecha) continue;
            if (f.activa()) return "Ahora · " + f.titulo;
            if (f.hora.isEmpty()) return "Sin hora · " + f.titulo;
            if (f.hora.compareTo(ahora) >= 0) return hora12(f.hora) + " · " + f.titulo;
            if (atrasada == null) atrasada = f;
        }
        if (atrasada != null) return "Pendiente · " + atrasada.titulo;
        return items.size() == 1 ? "1/1 completada" : items.size() + "/" + items.size() + " completadas";
    }

    static Intent destino(Context c, String tipo) {
        Intent i;
        if (seccionPatrones(tipo) != null) {
            i = new Intent(c, MainActivity.class).setAction(ABRIR_PATRONES).putExtra("grupoWidget", tipo);
        } else if ("meditacion".equals(tipo)) {
            i = new Intent(c, MainActivity.class).setAction(PausaActivity.MEDITAR);
        } else if ("pausa".equals(tipo)) {
            i = new Intent(c, PausaActivity.class).setAction(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER);
        } else {
            i = new Intent(c, AgendaRapidaActivity.class).setAction(Intent.ACTION_MAIN)
                    .addFlags(Intent.FLAG_ACTIVITY_EXCLUDE_FROM_RECENTS)
                    .putExtra("grupoWidget", valido(tipo) ? tipo : "agenda");
        }
        return i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP | Intent.FLAG_ACTIVITY_SINGLE_TOP);
    }
}
