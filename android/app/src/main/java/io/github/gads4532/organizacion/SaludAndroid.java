package io.github.gads4532.organizacion;

import android.annotation.TargetApi;
import android.content.Context;
import android.health.connect.AggregateRecordsRequest;
import android.health.connect.AggregateRecordsResponse;
import android.health.connect.HealthConnectException;
import android.health.connect.HealthConnectManager;
import android.health.connect.ReadRecordsRequestUsingFilters;
import android.health.connect.ReadRecordsResponse;
import android.health.connect.TimeInstantRangeFilter;
import android.health.connect.datatypes.AggregationType;
import android.health.connect.datatypes.DistanceRecord;
import android.health.connect.datatypes.ExerciseSessionRecord;
import android.health.connect.datatypes.StepsRecord;
import android.health.connect.datatypes.WeightRecord;
import android.os.OutcomeReceiver;

import java.time.DateTimeException;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.util.concurrent.Executor;
import java.util.function.ToDoubleFunction;

// No cargar clases de Health Connect en Android anterior a 14.
@TargetApi(34)
final class SaludAndroid {
    interface Respuesta { void devolver(String estado,Double valor); }
    static boolean disponible(Context contexto) {
        try { return contexto.getSystemService(HealthConnectManager.class) != null; }
        catch (RuntimeException | LinkageError e) { return false; }
    }
    static boolean fechaValida(String fecha) { return fechaValida(fecha,LocalDate.now()); }
    static boolean fechaValida(String fecha,LocalDate hoy) {
        try {
            LocalDate d=LocalDate.parse(fecha);
            return !d.isAfter(hoy) && !d.isBefore(hoy.minusDays(29));
        } catch (DateTimeException e) { return false; }
    }
    static void leer(Context contexto,Salud.Medida medida,String fecha,Respuesta fin) {
        if (!fechaValida(fecha)) { fin.devolver("fecha",null); return; }
        try {
            HealthConnectManager hc=contexto.getSystemService(HealthConnectManager.class);
            if (hc==null) { fin.devolver("no_disponible",null); return; }
            ZoneId zona=ZoneId.systemDefault();
            LocalDate dia=LocalDate.parse(fecha);
            Instant inicio=dia.atStartOfDay(zona).toInstant();
            Instant limite=dia.plusDays(1).atStartOfDay(zona).toInstant();
            Instant ahora=Instant.now().plusMillis(1);
            TimeInstantRangeFilter filtro=new TimeInstantRangeFilter.Builder()
                    .setStartTime(inicio).setEndTime(limite.isAfter(ahora)?ahora:limite).build();
            Executor hilo=contexto.getMainExecutor();
            switch (medida) {
                case PASOS:
                    total(hc,hilo,filtro,StepsRecord.STEPS_COUNT_TOTAL,Long::doubleValue,fin);
                    break;
                case DISTANCIA:
                    total(hc,hilo,filtro,DistanceRecord.DISTANCE_TOTAL,x->x.getInMeters()/1000d,fin);
                    break;
                case EJERCICIO:
                    total(hc,hilo,filtro,ExerciseSessionRecord.EXERCISE_DURATION_TOTAL,x->x/60000d,fin);
                    break;
                case PESO:
                    // Una sola medición, la última de la fecha elegida, sin datos de origen.
                    ReadRecordsRequestUsingFilters<WeightRecord> solicitud =
                            new ReadRecordsRequestUsingFilters.Builder<>(WeightRecord.class)
                                    .setTimeRangeFilter(filtro).setAscending(false).setPageSize(1).build();
                    hc.readRecords(solicitud,hilo,new Resultado<ReadRecordsResponse<WeightRecord>>(fin){
                        @Override protected Double dato(ReadRecordsResponse<WeightRecord> datos) {
                            if (datos.getRecords().isEmpty()) return null;
                            return datos.getRecords().get(0).getWeight().getInGrams()/1000d;
                        }
                    });
            }
        } catch (SecurityException e) { fin.devolver("permiso",null); }
        catch (RuntimeException e) { fin.devolver("error",null); }
    }
    // El agregado de Health Connect respeta el orden de prioridad de las fuentes.
    private static <T> void total(HealthConnectManager hc,Executor hilo,TimeInstantRangeFilter filtro,
                                  AggregationType<T> tipo,ToDoubleFunction<T> convertir,Respuesta fin) {
        AggregateRecordsRequest<T> solicitud=new AggregateRecordsRequest.Builder<T>(filtro)
                .addAggregationType(tipo).build();
        hc.aggregate(solicitud,hilo,new Resultado<AggregateRecordsResponse<T>>(fin){
            @Override protected Double dato(AggregateRecordsResponse<T> datos) {
                T valor=datos.get(tipo);
                return valor==null ? null : convertir.applyAsDouble(valor);
            }
        });
    }

    private abstract static class Resultado<T> implements OutcomeReceiver<T,HealthConnectException> {
        final Respuesta fin;
        Resultado(Respuesta fin) { this.fin=fin; }
        protected abstract Double dato(T datos);
        @Override public final void onResult(T datos) {
            Double n;
            try { n=dato(datos); }
            catch (RuntimeException e) { fin.devolver("error",null);return; }
            if(n==null) fin.devolver("sin_datos",null);
            else if (!Double.isFinite(n) || n<0) fin.devolver("error",null);
            else fin.devolver("ok",Math.round(n*1000d)/1000d);
        }
        @Override public final void onError(HealthConnectException e) {
            fin.devolver(e.getErrorCode()==HealthConnectException.ERROR_SECURITY?"permiso":"error",null);
        }
    }
}
