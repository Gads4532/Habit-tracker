# Casos límite

Reinicia el ejemplo en cada caso. Fija el reloj de la agenda y usa almacenamiento de prueba. Verifica los datos guardados después de recargar.

| Caso | Acción | Resultado esperado |
| --- | --- | --- |
| Varios hábitos | Exige 2 días por hábito. Uno termina el 5 y otro el 7. | La fase siguiente comienza el 8. |
| Corrección | Deshaz el cumplimiento del 7 tras empezar la fase 2. Vuelve a registrarlo. | Se reabre la fase 1. Al restaurar el día reaparece el avance válido de la fase 2. |
| Pausa | Pausa el 5 y reanuda el 7. Registra una práctica el 6 desde otro dispositivo. | El 6 queda fuera del cálculo. El registro del 4 se conserva. |
| Sincronización | Combina dos copias con la misma práctica completa del 4. | Se cuenta un día y se conserva un solo hábito en Agenda. |
| Edición | Cambia la cantidad, unidad y fecha de la fase 2. Cancela y después repite guardando. | Cancelar conserva el plan. Guardar actualiza solo la fase elegida y su vista diaria. |
| Rutina | Vincula pasos de una misma rutina a fases distintas. Cambia la hora de uno para el martes. | La rutina cerrada muestra la fase activa. Cada paso muestra su fase y conserva el horario de las otras fechas. |
| Cantidades | Prueba cero, un valor negativo y una unidad larga. Registra una sesión parcial. | Se rechazan objetivos inválidos. La unidad sigue legible y el progreso parcial se conserva. |
| Cambio de año | Completa la fase el 31 de diciembre antes de medianoche local. | La siguiente aparece el 1 de enero, una sola vez. |
