# Tareas — Spec 007

> Una tarea cada vez: `/sdd-implementar Tn`. Tests primero (en rojo y luego en verde). Marca `[x]` al terminar.
> **Una sola rama y una sola PR para todo el front**: `feature/front-007`, hacia `develop`, revisada por otra persona (constitución §13). Un commit por tarea como mínimo; el primero lleva las enmiendas, el plan y estas tareas.
> Antes de cada commit: `python -m pytest -m "not corpus" -q` en verde y sin secretos en `git diff --staged`.
> **Alcance**: solo el núcleo (38 RF). Los extras (RF-8, 28 a 33 y 38) quedan fuera salvo que se haga T5.
> Entrega: hoy a las 23:59. Las tareas están agrupadas, así que superan los 20-30 minutos habituales.

La API de la spec 006 ya está en `develop` (`api.py`). El front no la importa; solo un test de contrato la usa.

- [x] **T1. Configuración y cliente HTTP** (~60 min). (RF-1, 2, 10, 11, 18, 19, 20, 26, 34, 36, 37, 39, 42, 43, 46)
      Tests primero: `tests/test_front_config.py` (lee `FRONT_API_URL`, `FRONT_API_KEY`, `FRONT_TIMEOUT_SECONDS`; indica cuál falta; 330 por defecto y con valor no numérico, no finito o ≤ 0), `tests/test_front_client.py` con `httpx.MockTransport` (`test_ask_envia_auto_aprobar_false`; `pregunta`, `thread_id` y `api_key` en la query; `/health` sin clave y con 30 s; aprobar y rechazar, con comentario solo si lo hay; historial 404 como lista vacía; `detail` en 401, 409, 422, 429, 500, 503 y 504; error sin `detail` con su código; conexión fallida y tiempo agotado; respuesta 200 que no es JSON; ni los logs ni los mensajes contienen la clave) y `tests/test_front_isolation.py` (`front/` solo importa biblioteca estándar, `streamlit`, `httpx` y `front`).
      Incluye un test de contrato: el cliente habla con `create_app()` mediante un transporte que reenvía al cliente de pruebas, con agente falso y repositorio en memoria.
      Después: `front/__init__.py`, `front/config.py`, `front/client.py` y `front/requirements.txt`. El campo `uncertain` de `Result` queda en `False` hasta T5.
      Hecho cuando: `python -m pytest tests -k front -q` en verde.

- [x] **T2. Estado de la sesión** (~45 min). Depende de: T1. (RF-3, 12, 14, 15, 17, 21, 22, 23, 27, 35)
      Tests primero: `tests/test_front_state.py` (sesión nueva con `thread_id` propio; la respuesta entra en el chat; con plan pendiente no se admite otra pregunta; mientras hay una acción en curso no se admite otra; aprobar añade "Plan aprobado." sin repetir la respuesta; rechazar añade "Plan rechazado." y permite preguntar; el historial se recarga solo al cerrar un turno; un error mantiene la conversación y el plan pendiente; "Conversación nueva" limpia chat e historial y cambia el `thread_id`).
      Después: `front/state.py`, sin importar Streamlit.
      Hecho cuando: `python -m pytest tests -k front -q` en verde.

- [x] **T3. Interfaz Streamlit** (~75 min). Depende de: T2. (RF-3, 4, 5, 6, 7, 9, 13, 14, 15, 16, 17, 21, 22, 24, 25, 26, 39, 40, 41, 44, 45)
      Orden dentro de la tarea: chat y aprobación → historial → estado del servicio.
      Tests primero: `tests/test_front_app.py` con `AppTest` y servidor simulado (sin configuración no se llama a nada; la clave no aparece en pantalla; textos en español; `thread_id` visible; respuesta en el chat; panel con comentario, Aprobar y Rechazar; entradas desactivadas en espera; confirmaciones fijas; historial con `role`, `content`, fecha, etiqueta y comentario; historial vacío con 404; `/health` al abrir con estado de la base de datos; chat activo con `/health` pendiente; mensaje "arrancando" con Reintentar; error inesperado con texto fijo y sin traza).
      Después: `front/streamlit_app.py`.
      Hecho cuando: `python -m pytest -m "not corpus" -q` en verde y `streamlit run front/streamlit_app.py` abre la pantalla sin configuración mostrando qué variable falta.

- [ ] **T4. Cierre y validación** (~45 min). Depende de: T3. (RF-5, 9, 15, 43 a mano; todos los del núcleo)
      `front/README.md` (variables, arranque con `--client.toolbarMode=minimal --client.showErrorDetails=none`, y que `FRONT_TIMEOUT_SECONDS` debe superar `ASK_TIMEOUT_SECONDS`); `AGENTS.md` (mapa y comando de `front/`, excepción de configuración del front).
      Demo manual contra el servicio desplegado, o en local si no está disponible, anotando cuál: estado al abrir; chat usable mientras `/health` tarda; plan pendiente; Aprobar con comentario; Rechazar; historial; conversación nueva; 401 con clave errónea; consola sin la clave.
      Después: `/sdd-validar`.
      Hecho cuando: `validacion.md` recoge cada RF del núcleo con su test o comprobación y su resultado, y declara los extras como no implementados.

- [ ] **T5. Extras (opcional, solo si sobra tiempo)**. Depende de: T4. (RF-8, 28, 29, 30, 31, 32, 33, 38)
      Por este orden, y cada punto completo antes de empezar el siguiente: retomar un `thread_id` y su validación (RF-28, 33) → confirmación al cambiar de conversación (RF-29, 30) → aviso de estado no garantizado tras 504 o tiempo agotado (RF-38) → validación previa de pregunta y comentario (RF-31, 32) → aviso de base de datos caída (RF-8).
      Avance: hechos RF-28, 33, 29, 30 y 38; pendientes RF-31, 32 y 8.
      Tests primero: los de la trazabilidad del plan para esos RF.
      Hecho cuando: `python -m pytest -m "not corpus" -q` en verde y `validacion.md` actualizado.

## Cobertura
| RF del núcleo | Tareas |
|---|---|
| 1, 2 | T1 |
| 3 | T2, T3 |
| 4 a 7, 9 | T3, T4 |
| 10, 11 | T1 |
| 12 | T2 |
| 13, 16 | T3 |
| 14, 15, 17 | T2, T3 |
| 18 a 20 | T1 |
| 21, 22 | T2, T3 |
| 23, 27 | T2 |
| 24, 25 | T3 |
| 26 | T1, T3 |
| 34, 36, 37 | T1 |
| 35 | T2 |
| 39 | T1, T3 |
| 40, 41, 44, 45 | T3 |
| 42, 43, 46 | T1 |

Extras (8, 28 a 33, 38): solo T5.
