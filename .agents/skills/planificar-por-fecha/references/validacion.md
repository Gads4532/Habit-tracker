# Matriz de validación por fecha

Empieza cada caso con un estado independiente. Fija el reloj y sustituye los canales de avisos por un registro de entregas. Salvo indicación distinta, usa una jornada de calendario con cierre a las 22 h y un hábito diario de 20 minutos a las 8 h.

| Caso | Acción con datos sintéticos | Resultado esperado |
| --- | --- | --- |
| Medianoche local | En UTC−4 abre mañana a las 23 h 59 del 10 de mayo. Confirma dos minutos después. | El plan queda en el 11 de mayo. Al recargar se muestra una sola vez en la jornada actual. |
| Cambio de hora | En la zona de Madrid propone las 2 h 30 del 26 de marzo de 2028. | Se detecta la hora inexistente y se muestra una hora válida para confirmar. La fecha siguiente es el 27 de marzo. |
| Cambio de año | El domingo 31 de diciembre de 2028 prepara los siete días a partir del lunes siguiente. El miércoles ya tiene una tarea. Aplica la base dos veces. | Se ven del 1 al 7 de enero de 2029, con una sola copia de la tarea del miércoles y de cada actividad prevista. |
| Excepción e histórico | Cambia el hábito del martes a las 9 h durante 30 minutos. Complétalo. El miércoles cambia la pauta a las 10 h. | El martes conserva su intervalo y cumplimiento. El jueves hereda las 10 h y los 20 minutos habituales. |
| Día libre | Marca el viernes como libre, confirma y vuelve a abrir el planificador semanal. | Se conserva el día libre. Se omiten el aviso de planificación pendiente y la carga automática de la base ese día. |
| Rutina y huecos | Coloca dos pasos de 10 y 20 minutos a las 8 h junto a una cita fija a las 8 h 15. | La propuesta muestra el conflicto o un hueco válido de 30 minutos. La cita conserva su hora. |
| Dos turnos | Mueve solo la segunda de dos apariciones de un hábito y confirma dos veces. | Quedan dos apariciones. La primera conserva su horario y la segunda refleja el nuevo intervalo. |
| Tarea recurrente | Confirma la tarea de mañana a las 11 h. Completa la de hoy y pasa la medianoche. | La copia generada ocupa la aparición confirmada a las 11 h. Se conserva el registro de hoy. |
| Fallo al guardar | Interrumpe la escritura de un plan nuevo y reintenta desde el borrador. | El fallo conserva la propuesta. El reintento deja un plan confirmado y un juego de avisos. |
| Avisos repetidos | Activa un aviso de inicio. Mueve la actividad a las 9 h, recarga y ejecuta dos veces la comprobación a las 8 h y a las 9 h. | Se registra una única entrega a las 9 h entre todos los canales habilitados. |
| Fin de jornada | Con silencio desde las 22 h, solicita un aviso a las 22 h 15. Abre la app dos veces después del cierre. | Se respeta el silencio. El cierre se registra una sola vez y la apertura siguiente conserva el historial. |
