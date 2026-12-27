# Guía de Patrones

[Entrar en Patrones](https://gads4532.github.io/Habit-tracker/?v=patrones) · [Actualizar Android](https://github.com/Gads4532/Habit-tracker/releases/download/android/organizacion-personal.apk)

Patrones utiliza los registros de Organización Personal. No necesitas una cuenta de Pattrn. Esta guía enlaza la documentación de referencia y explica qué se implementó en esta app.

## Organizar y medir

| Referencia | Dónde está y cómo funciona |
| --- | --- |
| [Primeros pasos](https://pattrn.io/es/docs/quick-start) | **Crear rutina** pregunta por el área, la dificultad, la hora y el tiempo disponible. Los tres planes de 60 días proponen 4, 6 u 8 hábitos y 1 o 2 metas. Omite duplicados. Puedes ajustar cada paso y excluir los que quieras antes de guardar. El plazo aplica a las metas. La rutina se mantiene y el desafío cuenta días de cumplimiento. |
| [Hábitos](https://pattrn.io/es/docs/habits) | **Mis hábitos** permite filtrar, agrupar por horario o sección, ordenar a mano o por nombre, sumar una unidad por toque, añadir una descripción y revisar racha, precisión y calendario. El reinicio de estadísticas en esta vista conserva los datos y se puede revertir. El editor habitual ofrece sugerencias, días concretos, objetivo semanal e intervalo de 2 a 30 días. |
| Hábitos que quieres evitar | **Dejar un hábito** mantiene un historial de días sin recaída y recaídas, detonantes y alternativas. Registrar un día anterior no genera un pendiente nuevo en la Agenda. |
| [Metas](https://pattrn.io/es/docs/goals) y [vínculos](https://pattrn.io/es/docs/linking) | **Metas** integra plantillas, valor inicial y final, unidades, plazos, previsión, ajustes, hitos, archivo y fotos locales. Vincula hábitos desde la meta o su editor. Puedes sumar automáticamente cantidades compatibles. La corrección manual fija el total hasta ese día. Las metas profundas y las de consistencia siguen disponibles. |
| [Estadísticas](https://pattrn.io/es/docs/insights) | **Desafío** ofrece cuatro dificultades, calendario, rendimiento por hábito y por día de semana e historial. **Mi día** ofrece preguntas editables, valoración, dictado compatible y copia voluntaria a Journaling. **Compartir progreso** crea una imagen con tu resumen y una foto opcional. |
| Áreas propias | **Mis áreas personales** separa propósito, acciones propuestas y registros efectivos. En **Traer o enviar mi plan** puedes leer una tabla de Notion con el nombre numerado en la primera columna, propósito y acción, o párrafos numerados con el nombre seguido de punto y propósito. Revisa las diferencias antes de guardar. La integración necesita acceso a esa página. Los cambios se envían bajo petición y se añaden al final, sin modificar la tabla. |
| [Asistente](https://pattrn.io/es/docs/pattrn-ai) | **Guía** calcula el balance semanal, sugiere un paso y permite recordar preferencias. Se puede preparar una consulta para el Asistente existente. Los cambios de Patrones y su resumen requieren aprobación. La guía local funciona sin clave. La conversación con el proveedor configurado puede generar cargos. |
| [Conexión de IA](https://pattrn.io/es/docs/connect-ai-apps) | **Importar y conectar** revisa hábitos CSV y JSON antes de añadirlos. Ofrece un [servidor MCP local de solo lectura](herramientas/README.md) basado en un resumen exportado. No da acceso permanente a tu cuenta ni se conecta a Pattrn Cloud. |
| [Comunidad](https://pattrn.io/es/docs/community) y [amistades](https://pattrn.io/es/docs/friends-and-leaderboard) | **Mi círculo** incluye intercambios mediante código o archivo y un espacio en línea por invitación. Permite compartir plantillas, retos, eventos, encuestas, sugerencias y mensajes, responder, reaccionar y bloquear. La clasificación es voluntaria. Las fotos se comparten por archivo. El modo en línea muestra las 80 publicaciones más recientes y los votos agregados. Pulsa Actualizar para ver novedades. La traducción requiere un navegador compatible. |

## Conectar el plan con Propósito

1. En [Traer o enviar mi plan](https://gads4532.github.io/Habit-tracker/?v=patrones&pt=vinculo), selecciona las áreas que quieres guardar. También puedes crearlas a mano.
2. En **Mis áreas personales → Vincular con Propósito** revisa las parejas de áreas y guarda. La app sugiere nombres coincidentes. Si el plan contiene las 17 áreas ordenadas también propone esa numeración para las fichas vacías. Cada área se puede vincular una sola vez. Las fichas originales se recuperan con **Sin vincular**.
3. En **Ver propósito y plazos** consulta el rumbo y crea cada meta con su fecha. Puedes elegir hoy, una o dos semanas, uno, dos o tres meses, cada trimestre hasta tres años, cinco años o una fecha concreta. Las fechas mensuales se ajustan al último día del mes cuando es necesario. Para un objetivo de hoy se admite una sola etapa.
4. Si necesitas compartir la revisión con Notion, vuelve a **Traer o enviar mi plan** y selecciona las áreas. Se envían el nombre, el propósito y las acciones que elijas. Las metas SMART y sus avances quedan en la aplicación.

## Interpretar los seis indicadores

La escala de color va de coral por debajo de 40 a ámbar entre 40 y 74 y verde desde 75. Un guion indica que aún no hay datos. El indicador central usa la media de las áreas disponibles. No se asignan puntos por abrir la aplicación.

Es una fórmula propia y orientativa. Para Cuerpo, Intelecto, Carrera y Vida, el cumplimiento medio diario de hábitos pesa un 70 % y el avance medio de metas un 30 %. Cuando solo hay uno disponible se usa ese dato. Disciplina combina cumplimiento y regularidad. Enfoque mide la proporción de días con todo lo evaluado hecho. La precisión de cada jornada es su porcentaje de hábitos completados y la constancia se calcula descontando de 100 la variación media absoluta entre jornadas evaluadas.

## Fuera de la app

1. Actualiza la APK desde **Ajustes** y ábrela para actualizar la copia del teléfono.
2. En **Patrones → Widgets del teléfono**, selecciona los apartados para el panel. Puedes añadir Áreas de vida, Desafío, Metas medibles, Dejar un hábito, Mi día, Precisión de hábito, Historial de hábito y Progreso del año. Elige un hábito a 7, 14 o 30 días. En **Metas medibles** puedes mantener el resumen anónimo o activar **Mostrar títulos y progreso fuera de la app**. Elige metas individuales o **Todas las metas**, incluidas las futuras, archivadas y las que crees después. El widget del inicio se desplaza y la barra y el panel muestran seis tarjetas por página. Toca una tarjeta para abrir Prioridades. Quien vea el teléfono podrá leer los títulos elegidos y su progreso. Los motivos quedan dentro de la app. Desactiva la opción para volver al resumen anónimo.
3. En [minimalist phone](https://faq.minimalistphone.com/en/article/can-i-create-app-shortcuts-with-minimalist-phone-4whqhm/) elige el acceso del apartado o el del panel y confirma en Android. Para ver los datos sobre otras apps elige **Activar barra 24/7** y permite la superposición. Puedes apagarla o desactivar todos los widgets sin perder la selección. Los accesos abren las vistas. Solo los lanzadores compatibles pueden colocar un widget nativo directamente en inicio.
4. Si el día cambió y los datos están desactualizados, abre la app. El teléfono no muestra cifras de ayer como si fueran de hoy. Android puede detener la barra y la oculta al bloquear la pantalla.
5. Con **Health Connect** en Android 14 o superior puedes pedir una lectura de pasos, distancia, minutos de ejercicio o peso en una meta compatible. Revisa y confirma el total. La app no realiza lecturas continuas en segundo plano.

Estas son adaptaciones para la web y Android. No incluyen los servicios privados de Pattrn, suscripciones, un muro público, sincronización entre chats ni aplicaciones nativas para Apple Watch o Mac. Las funciones exclusivas de [Siri y los widgets de Apple](https://pattrn.io/es/docs/widgets-and-siri) requieren sus propias plataformas.
