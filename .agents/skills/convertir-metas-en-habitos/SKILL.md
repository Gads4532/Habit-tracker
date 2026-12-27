---
name: convertir-metas-en-habitos
description: Usa esta guía para implementar o probar metas profundas con fases SMART editables, hábitos diarios y estudio por cantidades personalizadas. Cubre el avance según el cumplimiento y los detalles visibles en la agenda.
---

# Convertir metas en hábitos

## Diseña el plan

1. Localiza dónde se guardan las metas, los hábitos, las sesiones de estudio y los registros diarios. Reutiliza sus identificadores y la fecha local de la agenda.
2. Pide el resultado deseado y la identidad que se quiere cultivar. Convierte cada acción en una práctica fácil de iniciar. Define una señal, un lugar, una versión mínima y una recompensa breve.
3. Divide la meta en fases SMART. Para cada una permite editar el resultado concreto, los hábitos, la cantidad por práctica, los días de cumplimiento por hábito, el motivo y la fecha objetivo. Calcula la primera fecha posible con los días disponibles. Si el plazo resulta corto, muestra la fecha viable y permite ajustar el plan.
4. Permite crear hábitos o vincular los existentes. Conserva los horarios propios de los vinculados. Programa los nuevos solo durante su fase. Al editar una fase, conserva las demás y los registros anteriores.

## Muestra qué hacer hoy

- Separa acción, cantidad y unidad. Acepta unidades personalizadas como «documentos de ejercicios». En Hábitos indica la cantidad diaria. En Estudio distingue el mínimo por sesión y el total previsto. Permite registrar cantidades sin exigir temario ni minutos.
- Genera un título como «Resolver **2 documentos de ejercicios**». Respeta los nombres manuales. Muestra inicio, fin, progreso, meta y fase desde la agenda. En una rutina cerrada destaca la fase activa y al desplegarla muestra la de cada paso.
- Abre la fase desde la actividad. Permite registrar, deshacer y editar sin perder el contexto. Al cambiar una hora, distingue el día elegido de la pauta habitual.

## Calcula el avance

Cuenta una práctica por hábito y fecha cuando alcance su cantidad. Acepta la versión mínima solo si la fase lo permite. Excluye pausas, omisiones, justificaciones y fechas futuras. Conserva lo acumulado al faltar. Propón retomar con la versión mínima e indica si cuenta.

Cierra la fase cuando cada hábito alcance sus días requeridos. Inicia la siguiente al día siguiente del último cumplimiento. La fecha objetivo sirve para revisar el ritmo. Recalcula desde los registros al editar, deshacer, recargar o sincronizar.

## Integra aprendizaje y ejecución

- Convierte cada idea en una práctica con un identificador estable, una señal, pasos observables, una versión mínima y una pregunta de cierre. Mantén la explicación y la fuente en el detalle.
- Usa el mismo catálogo en los editores y en el reloj. Completa campos vacíos, respeta lo escrito y vincula la práctica al identificador real solo al guardar. Al programar una tarea de hoy, comprueba que aparezca una sola vez en la agenda.
- Durante la actividad muestra un paso a la vez. Permite cambiar u ocultar la guía sin reiniciar el reloj. Guarda los pasos por perfil, fecha y actividad y comprueba la recuperación tras recargar.
- Distingue reservar tiempo, cumplir el mínimo, terminar una práctica y alcanzar la cantidad exigida por una meta. En la revisión semanal pide una evidencia, un obstáculo y la siguiente acción con fecha editable.
- Prueba los recorridos de creación, ejecución, revisión y cambio de semana con los guiones `tests/aprendizaje*-ui.py`. Verifica los datos tras cerrar y volver a abrir, en móvil y escritorio.

## Verifica el resultado

Adapta el [ejemplo editable](references/ejemplo.md) y ejecuta los [casos límite](references/pruebas.md) con datos ficticios. Compara los registros con lo visible en móvil y escritorio. Indica qué dispositivos y fechas simulaste.
