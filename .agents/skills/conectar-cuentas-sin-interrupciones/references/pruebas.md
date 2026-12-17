# Pruebas de permisos y cambio de perfil

Usa un navegador aislado, dos pestañas del mismo origen y un reloj controlado. Prepara un invitado con una nota, un perfil A con una tarea pendiente y un perfil B vacío. Restablece el escenario antes de cada caso.

Intercepta toda la red y simula el proveedor, la sincronización y los canales de avisos. Registra llamadas de autorización, ventanas, redirecciones, escrituras y entregas por perfil. Conserva los contadores al recargar. Usa clics reales del navegador para reproducir los efectos de la activación del usuario.

| Caso | Acciones | Resultado esperado |
| --- | --- | --- |
| Permiso próximo a vencer | Deja cuatro minutos de vigencia. Navega, edita una tarea, adelanta cinco minutos, vuelve del segundo plano y recarga. | Cero solicitudes interactivas. La edición permanece guardada o pendiente en A. |
| Rechazo simultáneo | Devuelve un error 401 a dos lecturas del mismo servicio. Simula que el proveedor solicita autorización de nuevo. | Hay como máximo un intento de renovación silenciosa. El servicio ofrece reconectar y se detienen los reintentos. |
| Cancelación | Pulsa «Renovar permiso» y cierra la ventana. Navega y adelanta dos intervalos de reintento. Pulsa el botón de nuevo. | Se abre una ventana por acción explícita. Los temporizadores y la navegación mantienen el contador intacto. |
| Datos de invitado | Entra en B y omite la importación. Vuelve al invitado. Repite con la importación aceptada. | B empieza vacío y la nota sigue disponible para el invitado. Al aceptar se importa una sola copia y las conexiones quedan separadas. |
| Pestaña suspendida | Deja A en dos pestañas. Suspende una, cambia a B en la otra y restaura la primera con el botón Atrás. Intenta editar. | La pestaña restaurada comprueba la sesión antes de pintar o escribir. B sigue vacío. |
| Respuesta tardía | Retén una lectura y una autorización de A. Cierra la sesión, entra en B y entrega ambas respuestas. Repite entrando otra vez en A. | La sesión nueva descarta ambas respuestas incluso si coincide el titular. |
| Fallo de escritura | Simula falta de espacio al guardar una edición de A. Cambia a B y recupera la conexión. | Se informa del fallo. Ninguna escritura de A se envía desde B. |
| Permiso del sistema | Abre la app y consulta los ajustes. Pulsa «Activar avisos», deniega el permiso y vuelve a entrar. | El sistema recibe una sola solicitud al pulsar el botón. La app respeta la denegación. |
| Aviso en tránsito | Activa avisos en A y sal sin red. Al recuperar la red retén la respuesta de baja. Entra en B y activa sus avisos. Simula una entrega para A, toca un aviso antiguo y completa la baja. | B queda libre de avisos y contenido de A. La baja pendiente se procesa sin cancelar las suscripciones de B. |

Para comprobar la entrega nativa, repite el último caso en un dispositivo de prueba con un proveedor de pruebas. Si solo se simuló la entrega, deja indicado ese límite.
