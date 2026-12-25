---
name: disenar-flujos-moviles
description: Simplifica y verifica flujos táctiles en aplicaciones web. Úsala al reducir pasos, mejorar formularios y arrastres, revisar legibilidad y accesibilidad o medir la respuesta de una interfaz móvil.
---

# Diseñar flujos móviles

## Define el recorrido

1. Elige una tarea concreta, su pantalla inicial y una señal visible de éxito. Incluye la forma de cancelar y el dato que debe conservarse.
2. Recorre la versión actual a 320 y 390 px. Cuenta toques hasta el resultado, desplazamientos, aperturas de paneles y correcciones por separado. Anota qué acción queda fuera de pantalla.
3. Identifica el componente, el estado y la función de guardado que ya resuelven la tarea. Reutilízalos para el acceso rápido y la edición completa. Comprueba que cada acción tenga un solo controlador y que los estados coincidan en todas las vistas.

## Simplifica la interacción

- Muestra el dato principal y su acción junto al elemento. Reserva la apertura de detalles para opciones secundarias. Mantén visibles el día y el alcance de cada cambio.
- Usa controles nativos, etiquetas accesibles y foco visible. Procura áreas táctiles de 44 × 44 px, texto ampliable y estados reconocibles sin depender del color.
- Durante el arrastre, mueve la tarjeta con el dedo, abre el hueco y anticipa el resultado. Conserva destinos vacíos y desplazamiento en los bordes. Al soltar, aplica el cambio una vez. Ofrece mover con un botón y teclado. Al cancelar, recupera el estado inicial.
- Valida junto al campo y conserva lo escrito. Explica cómo corregir el error, evita envíos repetidos y confirma el resultado al guardar. Comprueba que el teclado virtual deje accesible la acción principal.

## Comprueba el resultado

Prueba el flujo con listas vacías y llenas, textos largos, datos inválidos y una recarga. Verifica el retorno del foco, el cierre con Escape, el orden de tabulación, el contraste y el zoom al 200 %. Revisa también escritorio. Comprueba que cada gesto actualice solo los elementos necesarios.

### Medición local

Para una aplicación en un HTML autocontenido, ejecuta desde la raíz con Python 3, Playwright para Python 1.48 o posterior y Chromium disponible.

```sh
python .agents/skills/disenar-flujos-moviles/scripts/medir.py index.html --consulta v=agenda \
  --paso '#as-todas' '#act-vista' --paso '#act-mes' '#ac-mes'
```

Cada `--paso` contiene el selector del control y el de un resultado que aparece tras tocarlo. Elige selectores únicos. Cambia las medidas con `--anchos 320 390 768` y `--alto 812`. La prueba usa contextos vacíos, bloquea conexiones externas y descarta los cambios al cerrar.

El tiempo aproxima la respuesta desde el toque hasta dos fotogramas después de detectar el resultado. Incluye la espera de Playwright. Repite tres veces con el mismo equipo y compara medianas antes y después. Registra los toques ahorrados, los problemas pendientes y las pruebas manuales realizadas. El tamaño táctil y el nombre accesible se revisan solo en los controles del recorrido.
