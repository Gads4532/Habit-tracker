# Conectar un asistente local a Patrones

1. En **Patrones → Importar y conectar**, elige una fecha. Por defecto solo se incluye el recuento de hábitos previstos y cumplidos en los siete días que terminan en esa fecha. Puedes añadir el estado de cada hábito del día y el porcentaje de avance de cada meta. Los nombres se sustituyen por números salvo que actives **Incluir los nombres reales**.
2. Revisa **Contenido del archivo** y pulsa **Descargar resumen**. Guárdalo en una carpeta privada de tu computadora. El resumen omite credenciales, notas, respuestas del diario, fotos y mediciones individuales de Health Connect.
3. Instala Node.js 20 o posterior. En un cliente MCP compatible con `stdio`, configura este servidor con ambas rutas locales absolutas. Adapta las rutas del ejemplo.

```json
{
  "mcpServers": {
    "patrones": {
      "command": "node",
      "args": [
        "/ruta/Habit-tracker/herramientas/patrones-mcp.mjs",
        "/ruta/privada/patrones-mcp-2026-09-10.json"
      ]
    }
  }
}
```

Prueba con «¿Cuántos hábitos cumplí en esos siete días?». Las herramientas `resumen_estadisticas`, `resumen_habitos` y `resumen_metas` solo aparecen si incluiste el apartado correspondiente. Funcionan sin parámetros. El servidor lee una vez el JSON de hasta 64 KiB al arrancar. Rechaza copias completas de la aplicación. Para actualizarlo, exporta de nuevo y reinicia el servidor con el archivo nuevo. Para desconectar, detén el proceso y elimina la configuración y las copias descargadas.

El servidor funciona sin red ni credenciales. El asistente que elijas puede enviar respuestas a su proveedor o conservarlas en el chat. Usa un cliente y un modelo locales si quieres mantener los datos en tu equipo.

## Importar hábitos en la app

En **Conectar → Importar hábitos** puedes revisar y elegir qué hábitos importar antes de confirmar. Usa CSV UTF-8 o una lista JSON de hasta 1 MiB, 5000 filas y 100 hábitos. Ejemplos de una misma marca en ambos formatos.

```csv
nombre,fecha,hecho
Leer,2026-09-10,1
```

```json
[{"nombre":"Leer","fecha":"2026-09-10","hecho":true}]
```

Se admiten las columnas `habit,date,done`. Si omites la última columna se entiende que el hábito se cumplió. Solo se incorporan días cumplidos hasta hoy. Los hábitos nuevos son diarios desde la primera fecha importada. Las coincidencias por nombre se incorporan a hábitos de marcado simple en días programados, conservando las marcas previas. Los nombres ambiguos, las rutinas y los hábitos con mediciones especiales se omiten. Se aplica tu configuración habitual de sincronización al confirmar.
