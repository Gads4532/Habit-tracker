package io.github.gads4532.organizacion;

import java.util.TimeZone;

/** La fecha de referencia de cada franja es el día local en el que empieza. */
final class HorarioDesconexion {
    private static final long MINUTO = 60_000L;
    private static final long DIA = 1_440 * MINUTO;
    private final int[] inicios = new int[7], fines = new int[7];
    private final int antes;

    HorarioDesconexion(String[] inicio, String[] fin, int antes) {
        if (inicio.length != 7 || fin.length != 7 ||
                !(antes == 0 || antes == 5 || antes == 10 || antes == 15 || antes == 30 || antes == 60)) {
            throw new IllegalArgumentException();
        }
        this.antes = antes;
        boolean hayHorario = false;
        for (int i = 0; i < 7; i++) {
            if (inicio[i] == null && fin[i] == null) {
                inicios[i] = -1;
                continue;
            }
            inicios[i] = minutos(inicio[i]);
            fines[i] = minutos(fin[i]);
            if (inicios[i] == fines[i]) throw new IllegalArgumentException();
            hayHorario = true;
        }
        if (!hayHorario) throw new IllegalArgumentException();
    }

    private static int minutos(String hora) {
        if (hora == null || !hora.matches("([01][0-9]|2[0-3]):[0-5][0-9]")) throw new IllegalArgumentException();
        return Integer.parseInt(hora.substring(0, 2)) * 60 + Integer.parseInt(hora.substring(3));
    }

    static final class Estado {
        long inicio, fin;
        boolean previo;
        long siguiente = Long.MAX_VALUE;

        String clave() {
            return (previo ? "previo:" : "activo:") + inicio + ":" + fin;
        }
    }

    // Mismo ajuste que aMs() en plan-avisos.mjs, incluida la hora que se salta en primavera.
    private static long instante(long local, TimeZone zona) {
        long inicial = local - zona.getOffset(local);
        long corregido = local - zona.getOffset(inicial);
        if (corregido < inicial && local - zona.getOffset(corregido) == inicial) return inicial;
        return corregido;
    }

    Estado estado(long ahora, TimeZone zona) {
        Estado estado = new Estado();
        long hoy = (ahora + zona.getOffset(ahora)) / DIA;
        // Ayer puede seguir activo. Buscar dos semanas cubre incluso una franja
        // semanal que desaparece durante el cambio de hora de esta semana.
        for (long dia = hoy - 1; dia <= hoy + 14; dia++) {
            int i = (int) ((dia + 3) % 7); // El 1/1/1970 fue jueves. Lunes = 0.
            if (inicios[i] < 0) continue;
            long ini = instante(dia * DIA + inicios[i] * MINUTO, zona);
            long fin = instante(dia * DIA + fines[i] * MINUTO + (fines[i] < inicios[i] ? DIA : 0), zona);
            if (fin <= ini || fin <= ahora) continue;
            long aviso = ini - antes * MINUTO;
            if (ahora < aviso) {
                estado.siguiente = Math.min(estado.siguiente, aviso);
                continue;
            }
            boolean previo = ahora < ini;
            estado.siguiente = Math.min(estado.siguiente, previo ? ini : fin);
            // Si el aviso se retrasa, solo interesa la fase vigente. Un aviso
            // anticipado nunca sustituye a la desconexión que está en curso.
            if (estado.fin != 0 && previo) continue;
            estado.inicio = ini;
            estado.fin = fin;
            estado.previo = previo;
        }
        return estado;
    }
}
