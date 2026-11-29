# Validación — Spec 006: Servicio HTTP del agente

> Fecha: 29/11/2026  
> Rama validada: `develop`  
> Resultado de `python -m pytest -m "not corpus" -q`: **760 passed, 53 deselected, 18 warnings in 60.30 s**

## 1. Validación automatizada

| RF | Cómo se comprueba | Test o comprobación | Resultado |
|---|---|---|---|
| RF-1 | Rutas HTTP expuestas | `tests/test_api_app.py` y `tests/test_api_gate.py` | Pendiente de confirmar ejecución |
| RF-2 | `/health` responde aunque PostgreSQL no esté disponible | `tests/test_api_app.py` | Pendiente de confirmar ejecución |
| RF-3 | Estado de la conexión a la base de datos | `tests/test_api_app.py` | Pendiente de confirmar ejecución |
| RF-4 | Respuesta HTTP de las rutas y documentación Swagger | `tests/test_api_app.py`, prueba manual en `/docs` | Pendiente de prueba manual |
| RF-5 | Autenticación de las rutas protegidas | `tests/test_api_gate.py` | Pendiente de confirmar ejecución |
| RF-6 | API_KEY no configurada | `tests/test_api_gate.py` | Pendiente de confirmar ejecución |
| RF-7 | Clave ausente o incorrecta | `tests/test_api_gate.py` | Pendiente de confirmar ejecución |
| RF-8 | Límite de peticiones por minuto | `tests/test_api_limiter.py` | Pendiente de confirmar ejecución |
| RF-9 | Respuesta 429 al superar el límite | `tests/test_api_limiter.py`, `tests/test_api_gate.py` | Pendiente de confirmar ejecución |
| RF-10 | Orden de comprobación de seguridad | `tests/test_api_gate.py` | Pendiente de confirmar ejecución |
| RF-11 | Timeout del agente en `/ask` y `/approve` | `tests/test_api_ask.py` y nuevo test de timeout en `tests/test_api_approve.py` | Pendiente de implementar y ejecutar el test de `/approve` |
| RF-12 | Errores de base de datos al guardar o leer el historial | `tests/test_api_gate.py`, `tests/test_api_integration.py` | Pendiente de confirmar ejecución |
| RF-13 | Respuesta correcta de `/ask` | `tests/test_api_ask.py` | Pendiente de confirmar ejecución |
| RF-14 | Respuestas de error con formato JSON | `tests/test_api_app.py` | Pendiente de confirmar ejecución |
| RF-15 | Validación de los campos de entrada | `tests/test_api_schemas.py`, `tests/test_api_ask.py` | Pendiente de confirmar ejecución |
| RF-16 | Campo `error` con valor `null` en respuestas correctas | `tests/test_api_schemas.py`, `tests/test_api_ask.py` y `tests/test_api_approve.py` | Pendiente de confirmar ejecución |
| RF-17 | Generación automática de `thread_id` | `tests/test_api_ask.py` | Pendiente de confirmar ejecución |
| RF-18 | Longitud máxima de pregunta | `tests/test_api_schemas.py`, `tests/test_api_ask.py` | Pendiente de confirmar ejecución |
| RF-19 | Validación de `thread_id` | `tests/test_api_schemas.py`, `tests/test_api_ask.py`, `tests/test_api_approve.py` y `tests/test_api_historial.py` | Pendiente de confirmar ejecución |
| RF-20 | Registro de un plan pendiente | `tests/test_api_ask.py` | Pendiente de confirmar ejecución |
| RF-21 | Bloqueo de nuevas preguntas con un plan pendiente | `tests/test_api_ask.py` | Pendiente de confirmar ejecución |
| RF-22 | Bloqueo de peticiones simultáneas por hilo | `tests/test_api_ask.py`, `tests/test_api_approve.py` | Pendiente de confirmar ejecución |
| RF-23 | Autoaprobación por defecto | `tests/test_api_ask.py` | Pendiente de confirmar ejecución |
| RF-24 | Cierre del plan autoaprobado | `tests/test_api_ask.py` | Pendiente de confirmar ejecución |
| RF-25 | Autoaprobación sin plan | `tests/test_api_ask.py` | Pendiente de confirmar ejecución |
| RF-26 | Aprobación de un plan pendiente | `tests/test_api_approve.py` | Pendiente de confirmar ejecución |
| RF-27 | Rechazo de un plan pendiente | `tests/test_api_approve.py` | Pendiente de confirmar ejecución |
| RF-28 | Aprobación de un hilo sin plan pendiente | `tests/test_api_approve.py` | Pendiente de confirmar ejecución |
| RF-29 | Validación del comentario | `tests/test_api_schemas.py`, `tests/test_api_approve.py` | Pendiente de confirmar ejecución |
| RF-30 | Persistencia del comentario de aprobación o rechazo | `tests/test_api_approve.py` | Pendiente de confirmar ejecución |
| RF-31 | Modelo y repositorio de turnos | `tests/test_models.py`, `tests/test_db_repository.py`, `tests/test_repository_contract.py` | Pendiente de confirmar ejecución |
| RF-32 | Persistencia de decisiones y respuestas | `tests/test_api_approve.py`, `tests/test_db_repository.py` | Pendiente de confirmar ejecución |
| RF-33 | Gestión del estado del agente | `tests/test_api_ask.py`, `tests/test_api_approve.py` | Pendiente de confirmar ejecución |
| RF-34 | Formato de los mensajes del historial | `tests/test_api_historial.py`, `tests/test_api_schemas.py` | Pendiente de confirmar ejecución |
| RF-35 | Orden cronológico del historial | `tests/test_api_historial.py`, `tests/test_db_repository.py` | Pendiente de confirmar ejecución |
| RF-36 | Hilo sin turnos cerrados | `tests/test_api_historial.py` | Pendiente de confirmar ejecución |
| RF-37 | Persistencia del historial en la base de datos | `tests/test_api_integration.py`, `tests/test_db_repository.py` | Pendiente de confirmar ejecución |
| RF-38 | Registro de peticiones | `tests/test_api_logs.py` | Pendiente de confirmar ejecución |
| RF-39 | Ocultación de API_KEY en los logs | `tests/test_api_logs.py` | Pendiente de confirmar ejecución |
| RF-40 | Configuración CORS | `tests/test_api_gate.py` | Pendiente de confirmar ejecución |

## 2. Validación manual

| Comprobación | Procedimiento | Resultado |
|---|---|---|
| Swagger | Acceder a `/docs` y comprobar que las tres rutas protegidas solicitan `api_key` | Pendiente |
| Flujo HITL | Ejecutar `/ask` con `auto_aprobar=false`, aprobar el plan mediante `/approve` y consultar el historial | Pendiente |
| Rechazo HITL | Ejecutar `/ask` con `auto_aprobar=false` y rechazar el plan mediante `/approve` | Pendiente |
| Autenticación | Enviar una petición protegida con una clave incorrecta y comprobar el 401 | Pendiente |
| Límite de peticiones | Superar el límite configurado y comprobar el 429 | Pendiente |
| Logs | Comprobar que se registra una petición con método, ruta, `thread_id`, duración y código HTTP, sin mostrar la API key | Pendiente |
| Persistencia | Guardar un turno, reiniciar el servicio y comprobar que el historial sigue disponible | Pendiente |
| Base de datos no disponible | Simular o provocar una caída de PostgreSQL y comprobar el 503 en las operaciones de historial | Pendiente |
| Timeout | Comprobar que `/ask` y `/approve` responden 504 cuando el agente supera el tiempo configurado | Pendiente |

## 3. Limitaciones conocidas

- Después de un timeout, la ejecución del agente puede continuar en segundo plano porque los hilos de Python no se pueden cancelar de forma segura. El estado interno del hilo no queda garantizado; el cliente debe iniciar una conversación con otro `thread_id`.
- En `/approve`, si el agente ha aplicado la decisión pero falla el guardado en PostgreSQL, el cliente recibe un 503 y el turno no queda registrado en el historial. Es una limitación documentada en RF-12.
- El timeout se aplica a la ejecución del agente, no al tiempo total de la petición HTTP ni a las operaciones de persistencia.

## 4. Criterios de finalización

- [ ] Tests automatizados ejecutados correctamente.
- [ ] `/ask` y `/approve` comprobados con aprobación y rechazo.
- [ ] Timeout de `/ask` y `/approve` comprobado.
- [ ] Respuesta 401 comprobada.
- [ ] Respuesta 429 comprobada.
- [ ] Logs comprobados sin exposición de secretos.
- [ ] Persistencia del historial comprobada después de reiniciar el servicio.
- [ ] Comportamiento ante caída de PostgreSQL comprobado.
- [ ] Capturas de evidencia incorporadas al informe.

## 5. Evidencias

Las capturas de Swagger, logs y respuestas HTTP se incorporarán al directorio de evidencias del entregable.

## 6. Veredicto

**Parcial —** La implementación dispone de pruebas automatizadas para los distintos componentes de la API. La validación final queda condicionada a ejecutar la suite completa, incorporar la prueba de timeout de `/approve` y completar las comprobaciones manuales y evidencias indicadas.