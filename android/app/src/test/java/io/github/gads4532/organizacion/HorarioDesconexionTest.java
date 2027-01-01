package io.github.gads4532.organizacion;

import org.junit.Test;

import java.time.Instant;
import java.util.TimeZone;

import static org.junit.Assert.*;

public class HorarioDesconexionTest {
    private static final TimeZone CARACAS = TimeZone.getTimeZone("America/Caracas");
    private static final TimeZone NY = TimeZone.getTimeZone("America/New_York");

    private static long ms(String iso) {
        return Instant.parse(iso).toEpochMilli();
    }

    private static HorarioDesconexion dia(int i, String inicio, String fin, int antes) {
        String[] inicios = new String[7], fines = new String[7];
        inicios[i] = inicio;
        fines[i] = fin;
        return new HorarioDesconexion(inicios, fines, antes);
    }

    @Test public void madrugadaDelLunesConAvisoElDomingo() {
        HorarioDesconexion h = dia(0, "00:10", "07:30", 30);
        long aviso = ms("2026-12-14T03:40:00Z");
        long ini = ms("2026-12-14T04:10:00Z"), fin = ms("2026-12-14T11:30:00Z");
        assertEquals(aviso, h.estado(aviso - 1, CARACAS).siguiente);
        assertTrue(h.estado(aviso, CARACAS).previo);
        assertEquals(ini, h.estado(ini - 1, CARACAS).siguiente);
        assertFalse(h.estado(ini, CARACAS).previo);
        assertEquals(fin, h.estado(ini, CARACAS).siguiente);
        assertEquals(h.estado(ini, CARACAS).clave(), h.estado(fin - 1, CARACAS).clave());
        assertEquals(0, h.estado(fin, CARACAS).fin);
        assertEquals(ms("2026-12-21T03:40:00Z"), h.estado(fin, CARACAS).siguiente);
    }

    @Test public void finDeSemanaAlarmaRetrasadaYCambioDeZona() {
        HorarioDesconexion h = dia(5, "23:00", "06:00", 15);
        long instante = ms("2026-12-13T03:05:00Z");
        HorarioDesconexion.Estado e = h.estado(instante, CARACAS);
        assertFalse(e.previo);
        assertEquals(ms("2026-12-13T03:00:00Z"), e.inicio);
        assertEquals(ms("2026-12-13T10:00:00Z"), e.fin);
        assertEquals(e.fin, e.siguiente);
        assertEquals(e.clave(), h.estado(ms("2026-12-13T09:00:00Z"), CARACAS).clave());
        assertEquals(ms("2026-12-13T03:45:00Z"), h.estado(instante, NY).siguiente);
    }

    @Test public void personalizadaSinAnticipoYFranjasSolapadas() {
        String[] inicios = {"22:00", "05:10", null, null, null, null, null};
        String[] fines = {"05:30", "08:00", null, null, null, null, null};
        HorarioDesconexion h = new HorarioDesconexion(inicios, fines, 15);
        long a = ms("2026-12-15T02:00:00Z"), b = ms("2026-12-15T09:10:00Z");
        assertEquals(a, h.estado(b - 1, CARACAS).inicio);
        assertFalse(h.estado(b - 1, CARACAS).previo);
        assertEquals(b, h.estado(b, CARACAS).inicio);
        assertEquals(ms("2026-12-15T12:00:00Z"), h.estado(b, CARACAS).fin);
        h = new HorarioDesconexion(inicios, fines, 0);
        assertEquals(0, h.estado(a - 1, CARACAS).fin);
        assertEquals(a, h.estado(a - 1, CARACAS).siguiente);
    }

    @Test public void cambiosDeHora() {
        HorarioDesconexion h = dia(6, "03:15", "06:30", 30);
        long antes = ms("2026-03-08T06:45:00Z"); // 1:45 AM EST
        assertEquals(antes, h.estado(antes - 1, NY).siguiente);
        assertEquals(ms("2026-03-08T07:15:00Z"), h.estado(antes, NY).inicio); // 3:15 AM EDT
        h = dia(6, "02:30", "03:00", 0);
        assertEquals(ms("2026-03-15T06:30:00Z"), h.estado(antes, NY).siguiente);
        h = dia(6, "01:30", "03:00", 0);
        long primera = ms("2026-11-01T05:30:00Z");
        assertEquals(primera, h.estado(primera + 3_600_000, NY).inicio);
    }

    @Test public void rechazaHorariosInvalidos() {
        assertThrows(IllegalArgumentException.class, () -> dia(4, "22:00", "22:00", 15));
        assertThrows(IllegalArgumentException.class, () -> dia(5, "24:00", "06:00", 0));
        assertThrows(IllegalArgumentException.class, () -> dia(6, "12:60", "13:00", 10));
        assertThrows(IllegalArgumentException.class, () -> dia(1, "12:00", "13:00", -1));
        assertThrows(IllegalArgumentException.class, () -> dia(1, "12:00", null, 30));
        assertThrows(IllegalArgumentException.class, () -> new HorarioDesconexion(new String[7], new String[7], 10));
    }
}
