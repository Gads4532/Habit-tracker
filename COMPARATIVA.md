# Comparar para simplificar

## Qué cambió en 2.70.0

Para quien revisa el plan, el primer dato útil es **qué área necesita atención en esta fase**. Para empezar a trabajar, es **qué toca ahora**. Prioridades muestra ambos y abre las actividades concretas al tocar el resumen. Conservamos las tarjetas individuales, la búsqueda y el acceso a la agenda.

### Medidas de la propia aplicación

| Misma tarea, mismo perfil | 2.69.2 | 2.70.0 |
|---|---:|---:|
| Distancia desde arriba al final del resumen en móvil | 15 828 px · 18,75 pantallas | 2 796 px · 3,31 pantallas |
| Distancia en portátil | 8 451 px · 9,39 pantallas | 1 933 px · 2,15 pantallas |
| Ver las metas de Salud física | 2 toques y escribir el nombre | 1 toque |
| Ver las metas de la fase 2 | 2 toques y escribir la fase | 1 toque |
| Abrir la ficha de un hábito vinculado | 2 toques | 2 toques |
| Abrir una meta conocida desde la portada | 1 toque con la tarjeta a la vista | 2 toques por el área |
| Títulos conservados en la vista individual | 47 de 47 | 47 de 47 |
| Desbordamiento horizontal en ambas ventanas | 0 px | 0 px |

**El coste del cambio** es una pulsación más para abrir una meta concreta por su área. Para revisar varias fichas seguidas, toca **Metas** una vez y usa las tarjetas. El beneficio se concentra en la consulta del conjunto. La distancia al final del resumen se redujo un 82,3 % en móvil y un 77,1 % en portátil. Las 3 metas de Salud física y las 17 de la fase 2 coincidieron exactamente. El desglose de esa fase reunió los 13 hábitos esperados sin duplicados.

**Cómo se midió.** Chromium 156 sin interfaz, en Linux x86_64, ventanas de 390 × 844 y 1280 × 900. Se usaron perfiles temporales sin red a las 15 h de Caracas del 27 de diciembre de 2026 con 47 metas SMART, 141 etapas, 17 áreas, 13 hábitos y 3 fases. La referencia fue `63fd7d4`. La distancia se mide desde el inicio del documento al borde inferior de `#pr-progreso` y se divide entre la altura de la ventana. Las pulsaciones corresponden a rutas ensayadas con destino conocido. La escritura, el desplazamiento y el cierre se cuentan aparte.

Para el coste del redibujado síncrono del panel se hicieron 4 repeticiones de calentamiento y 20 de medición por caso. En el ensayo de la versión final (identificador del HTML `059f6108a10f`), la mediana de JavaScript, estilos y distribución pasó de 47,5 a 14 ms en móvil y de 48 a 18 ms en portátil. El percentil 90 pasó de 57 a 22 ms y de 75 a 24 ms, respectivamente. En la prueba previa al último ajuste de desplazamiento de la pestaña Metas, las medianas de la nueva vista eran de 27,5 y 23 ms. La reducción de distancia coincidió en ambas ejecuciones. Son valores sensibles a la carga del equipo. Quedan fuera la red, la carga inicial, la pintura en pantalla y los tiempos humanos. La fatiga mental percibida requiere observar a personas durante el uso.

Para repetir la prueba con Git, Python, Playwright y Chromium disponibles en el equipo, ejecuta en la raíz del proyecto

```sh
python tests/benchmark-prioridades.py --base 63fd7d4 --repeticiones 20
python tests/prioridades-areas-ui.py
python tests/proyectos-habitos-ui.py
python tests/mision-diaria-ui.py
```

El primer programa admite una revisión anterior compatible. Los otros tres comprueban también 320 px. Las pruebas usan datos de ejemplo y servicios simulados.

## Cinco referencias de producto

Revisión de la documentación oficial del 27 de diciembre de 2026. La última columna recoge criterios para este proyecto, incluidos aspectos que se deben volver a probar en futuras versiones. Las aplicaciones externas se compararon por funciones documentadas. Solo medimos tiempos y pulsaciones en Organización Personal.


| Dimensión | Problema que se quiere evitar | Solución documentada en la referencia | Decisión para esta app |
|---|---|---|---|
| Área y avance | Hay un porcentaje, pero cuesta saber qué hacer para cambiarlo. | [Pattrn AI](https://pattrn.io/es) muestra el avance y el número de hábitos de una meta. Ofrece hitos y, en Pro, reajuste del plazo según el ritmo. | Mostrar nombre e icono por área. En el detalle, distinguir los hábitos que suman automáticamente, los vinculados y los de la misma área. Una meta sin vínculos ofrece añadirlos. |
| Acción de hoy | Una lista de metas largas puede ocultar la siguiente acción. | [Todoist](https://www.todoist.com/es/features) separa Hoy de Próximo y ofrece lista, calendario y panel para un mismo proyecto. | Dar acceso directo a Hoy. Usar los mismos registros en lista y calendario. Mostrar también lo que sigue sin hora y conservar la fecha al cambiar de vista. |
| Tipo y frecuencia | Al añadir algo cuesta distinguir una tarea puntual de un hábito o una repetición. | [Habitica, ficha de HabitRPG](https://play.google.com/store/apps/details?id=com.habitrpg.android.habitica&hl=es) distingue hábitos flexibles, tareas periódicas y tareas de una sola vez. | Mostrar el tipo junto al nombre con texto y una señal visual. Al crear, indicar si se guarda una sola vez o se repetirá y en qué días. |
| Alta y corrección | Los formularios largos y los datos perdidos al volver obligan a repetir trabajo. | [Finch](https://help.finchcare.com/hc/en-us/articles/37779940291213-Creating-and-Completing-Goals) permite elegir área, deja horario y avisos en opciones adicionales y permite completar desde el historial. | Mantener a mano nombre, fecha y hora. Desplegar las opciones avanzadas bajo demanda. Preservar el borrador al retroceder y permitir corregir la fecha original. |
| Recuperación | Una pausa puede parecer un incumplimiento o una actividad realizada. | [Duolingo](https://blog.duolingo.com/es/racha-duolingo-habitos/) documenta un protector que pausa la racha durante un día. | Distinguir pausa, pendiente y realizado. Mantener cada pendiente en su día salvo el estudio acumulable. En una ruta, reagendar la compensación con la misma duración y cantidad, sin darla por hecha. |

## Cómo comparar la siguiente versión

1. **Fijar las condiciones.** Usar el mismo perfil ficticio, fecha local y dispositivo antes y después. Probar una cuenta vacía y otra con 17 áreas, una personalizada, un hábito compartido por dos metas y una actividad sin hora. Repetir a 320, 390 y 1280 píxeles de ancho. Comprobar los gestos de Android en un teléfono cuando el cambio los afecte.
2. **Recorrer los mismos casos.** Abrir un área, encontrar el hábito vinculado y volver. Crear una tarea para mañana, retroceder, editar el intervalo, confirmar y recargar. Revisar una fecha pasada y compensar una sesión pendiente de una ruta. Probar también el acceso por teclado.
3. **Medir por recorrido.** Anotar éxitos sobre intentos, pulsaciones hasta el resultado, retrocesos innecesarios y borradores o registros perdidos. Para tiempos humanos, medir desde la presentación de la tarea hasta el resultado correcto y comunicar la mediana junto al número de intentos. Separar las pruebas automáticas de las realizadas por personas.
4. **Comprobar exactitud.** Contar áreas sin acceso, enlaces incorrectos, duplicados, controles tapados y diferencias entre Agenda y Calendario. Verificar que la compensación conserva minutos y cantidad tras recargar. El objetivo es cero errores en estas comprobaciones.
5. **Decidir y registrar.** Guardar versión, fecha, dispositivo, caso, resultado anterior, resultado nuevo y decisión. Si disminuyen los pasos pero aumenta el error, revisar el cambio. Volver a consultar la fuente relevante si la función de referencia cambia. Registrar «sin medir» cuando falten datos.
