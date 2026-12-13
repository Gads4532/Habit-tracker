---
name: optimizar-rendimiento-web
description: Mide el arranque de una aplicación web, localiza trabajo costoso y verifica optimizaciones de código. Úsala ante una carga lenta, JavaScript voluminoso, demasiados nodos, tareas largas o regresiones de rendimiento.
---

# Optimizar el rendimiento web

## Medir

Define la vista y el problema visible. Registra una línea base antes de editar. Para un HTML autónomo en UTF-8, usa Python 3 con Playwright para Python 1.48 o posterior y Chromium.

```sh
python .agents/skills/optimizar-rendimiento-web/scripts/medir_carga.py index.html --consulta v=agenda --muestras 3
```

Omite `--consulta` para abrir la raíz. Cada muestra emplea un contexto móvil nuevo de 390 × 812 px en el mismo navegador. Se bloquean las conexiones externas y los trabajadores de servicio. Usa un documento local autocontenido, con datos ficticios si hacen falta.

- El peso del HTML incluye el JavaScript. El peso de JS reúne los scripts integrados clásicos y módulos. Gzip de nivel 6 estima su tamaño comprimido. Evita sumar ambas cifras.
- DOM listo y carga corresponden al final de los eventos `DOMContentLoaded` y `load` desde el inicio de la navegación. Para saber cuándo se puede usar la vista, comprueba también la acción principal.
- Se cuentan nodos del documento y de árboles de sombra abiertos, incluidas las partes de texto. El informe indica cuántas tareas largas observó Chromium y la duración de la mayor. El umbral es de 50 ms. La ventana llega hasta 500 ms después de la carga y se ajusta con `--ventana` en milisegundos.

## Optimizar

1. Reproduce el problema y revisa una traza de rendimiento para identificar la función costosa. Distingue análisis de código, cálculo, creación de nodos, cambios de estilo y diseño.
2. Prueba un cambio acotado según la evidencia. Puedes posponer la inicialización de vistas ocultas, reutilizar un cálculo, actualizar solo las filas afectadas o agrupar lecturas y escrituras de diseño.
3. Repite con la misma máquina, navegador, vista y ventana. Compara medianas y dispersión. Si la diferencia cabe en la variación de las muestras, indica que el resultado es incierto.
4. Comprueba el primer uso y la navegación posterior para detectar trabajo trasladado a otra interacción. Si está disponible, usa `disenar-flujos-moviles` para medir toques y respuesta. Revisa foco, estado guardado y errores.

Informa qué cambió, qué se midió y qué queda pendiente. Estas mediciones locales excluyen la latencia de red y la sincronización con cuentas reales.
