---
name: conectar-cuentas-sin-interrupciones
description: Usa esta guía para implementar o revisar conexiones OAuth, permisos de avisos y sincronización en apps con varios perfiles. Cubre ventanas inesperadas, sesiones caducadas, cambios de cuenta, pestañas antiguas y entregas de notificaciones.
---

# Conectar cuentas sin interrupciones

## Revisar los puntos de entrada

- Localiza las llamadas que abren ventanas, redirigen al proveedor o solicitan permisos del sistema. Sigue los eventos que llegan hasta ellas, incluidos el arranque, la navegación, los temporizadores y las respuestas de error.
- Identifica dónde se guardan las sesiones, los datos de cada perfil, los cambios pendientes y las suscripciones. Incluye cachés, procesos en segundo plano y puentes nativos.

## Pedir permiso en el momento elegido

1. Reserva la autorización interactiva para una acción explícita como «Conectar calendario», «Renovar permiso» o «Activar avisos». Indica el servicio y el acceso solicitado. Separa esa acción de actualizar datos, abrir una vista o iniciar sesión en la app.
2. Usa en segundo plano únicamente mecanismos que garanticen una renovación sin interfaz. Si el proveedor requiere intervención, conserva el trabajo pendiente y muestra la acción de reconectar en el servicio afectado.
3. Comparte la renovación en curso entre solicitudes del mismo perfil y proveedor. Tras un rechazo por caducidad, limita la renovación silenciosa a un intento y repite solo las operaciones que se puedan ejecutar sin duplicar efectos. Detén los reintentos ante revocación, denegación o cancelación.
4. Vincula cada autorización a la sesión que la inició. Valida la respuesta con el mecanismo del proveedor y descarta las respuestas tardías de sesiones cerradas.

## Aislar datos y operaciones

- Separa el espacio de invitado y cada perfil mediante un identificador estable. Migra datos antiguos automáticamente solo cuando conste su titular. Para importar datos locales pide consentimiento explícito y excluye permisos, conexiones y suscripciones.
- Al entrar, salir o cambiar de cuenta, actualiza una versión compartida de la sesión. Al iniciar una operación captura perfil y versión. Verifica ambos antes de enviar cambios y antes de aplicar respuestas. Comprueba en el servidor que la sesión tiene acceso al recurso.
- Avisa a las demás pestañas. Al recuperar el foco o restaurar una página desde la caché del navegador, vuelve a leer la sesión activa antes de mostrar datos o reanudar la sincronización. Una pestaña antigua debe descartar su estado en memoria si la sesión cambió.
- Al salir, oculta la información anterior, cancela tareas y conserva los cambios pendientes en el espacio de su titular. Si falla el guardado, informa del riesgo y evita atribuir esos cambios al siguiente perfil.
- Vincula los avisos al perfil y al dispositivo. Cancela los locales y desvincula la suscripción al salir. Si el dispositivo está sin red, deja pendiente la baja y descarta entregas del perfil anterior. Al tocar un aviso, comprueba el perfil antes de abrir el destino.

## Verificar

Ejecuta la [guía de pruebas](references/pruebas.md) con perfiles sintéticos. Informa de los flujos comprobados, los fallos observados y los componentes simulados.
