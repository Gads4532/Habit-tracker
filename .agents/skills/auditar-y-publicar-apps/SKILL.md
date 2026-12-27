---
name: auditar-y-publicar-apps
description: Usa esta guía para auditar una aplicación web, medir regresiones y verificar que una entrega autorizada llega al enlace habitual. Incluye caché de PWA, servicios asociados, pruebas de actualización y una comprobación de archivos por SHA-256.
---

# Auditar y publicar aplicaciones

## Reproducir y priorizar

1. Identifica el repositorio, la revisión, el entorno y la dirección que usa la persona. Compara los archivos servidos con la versión instalada y la de trabajo. Reproduce el fallo en la versión afectada con datos ficticios. Guarda una prueba que falle antes del arreglo.
2. Anota por fallo los pasos mínimos, el resultado esperado, la evidencia y el impacto. Atiende primero cruces entre cuentas, pérdidas de datos, bloqueos y acciones externas inesperadas. Después revisa navegación, claridad y velocidad.
3. Sigue cada acción desde el control hasta el guardado y la lectura tras recargar. Busca validaciones divergentes, manejadores duplicados y respuestas tardías. Corrige la causa y comparte el comportamiento entre vistas.

## Comparar recorridos con otras aplicaciones

- Al mejorar una función, consulta las fuentes oficiales de las aplicaciones relevantes y revisa cómo resuelven la misma necesidad. Registra el enlace, la decisión, sus costes y qué queda sin medir. Distingue la documentación pública de una prueba de uso.
- Repite el recorrido en la versión anterior y en la nueva con las mismas condiciones. Comprueba el resultado guardado, pulsaciones, escritura, desplazamiento y facilidad para recuperar un error. Mantén visibles los costes de los cambios aunque mejore la media.
- En Organización Personal sigue [la comparativa](../../../COMPARATIVA.md). Para Prioridades ejecuta `python tests/benchmark-prioridades.py --base REVISION_ANTERIOR --repeticiones 20`. Actualiza los resultados si cambia el recorrido. Complementa con las pruebas de áreas, proyectos y misiones en móvil y escritorio.

## Verificar los cambios

- Ejecuta las comprobaciones del proyecto y las pruebas añadidas. Revisa errores del navegador, solicitudes repetidas y fallos de guardado. Usa servicios simulados para evitar correos, pagos, avisos o cambios en cuentas reales.
- Prueba los recorridos principales en móvil y escritorio. Incluye una cuenta nueva, una existente, dos pestañas con versiones distintas, cierre de sesión, permisos caducados y recuperación tras perder la red.
- Mide antes y después en el mismo equipo con los mismos datos. Compara mediana de tres recorridos, toques, tiempo hasta ver el cambio, peticiones, tamaño transferido y escrituras. Revisa si un gesto sencillo reconstruye la pantalla completa. Optimiza el trabajo que explican las medidas y repite la prueba.
- En una PWA, instala la versión previa en un perfil temporal, añade datos sintéticos, actualiza y vuelve a abrir sin red. Comprueba que se mantienen los datos, las preferencias y las cachés de otras apps del mismo origen.

## Entregar y observar

1. Comprueba el alcance autorizado. Cuando se pida una auditoría, entrega los resultados y correcciones solicitados. Para publicar, usa el destino y el procedimiento autorizados. Reutiliza la autorización vigente.
2. Revisa el diff, los archivos generados, los secretos y los cambios de terceros. Verifica qué se distribuye aparte, como funciones, migraciones y clientes nativos. Mantén compatibilidad con clientes anteriores. Identifica la revisión estable y un procedimiento de recuperación que preserve los datos.
3. Publica la revisión probada. Comprueba el estado final de cada despliegue. Compara el contenido del enlace habitual con los archivos finales y repite la prueba que reproducía el problema. Si falla, identifica si el origen es la compilación, el despliegue o la caché. Evita repetir escrituras o borrar datos locales.
4. Informa de la versión realmente disponible, los pasos para actualizar, las pruebas ejecutadas, los fallos pendientes y los servicios simulados. Si es necesaria una reversión, conserva los registros y usa el procedimiento autorizado.

## Comprobar archivos estáticos

El script usa Python 3.9 o posterior y su biblioteca estándar. Indica el directorio final de publicación y las rutas relativas de archivos públicos que deban coincidir byte por byte. Adapta el ejemplo a la salida de compilación del proyecto.

```sh
python .agents/skills/auditar-y-publicar-apps/scripts/comprobar_publicacion.py \
  https://ejemplo.org/app/ --raiz dist --archivo index.html --archivo sw.js
```

Por defecto comprueba solo `index.html`. Usa `--sin-cache` para repetir con una URL única. El script consulta únicamente los archivos indicados, sin iniciar sesión ni seguir redirecciones. Devuelve 0 si coinciden, 1 si hay diferencias y 2 ante errores de lectura, red o parámetros. En páginas dinámicas o transformadas por el servidor, comprueba los recursos estáticos y verifica la versión de la interfaz por separado.
