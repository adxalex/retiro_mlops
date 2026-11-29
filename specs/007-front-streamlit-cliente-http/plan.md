# Plan técnico — Spec 007

> Basado en `spec.md` (estado: Aprobada), ya con las enmiendas de la primera sección. Plan aprobado. El contrato es la spec 006.

## Enmiendas aprobadas con el plan
Aprobadas y aplicadas. Se conserva el texto como registro del cambio.

### E1. Spec 007: timeout por defecto de 330 s
El servicio se desplegará en Render con `ASK_TIMEOUT_SECONDS` de unos 300 s, así que el defecto de 70 s ya no lo supera.

- **RF-42**: "SI el tiempo de espera configurado no es un número o es menor o igual que 0, ENTONCES EL FRONT usa **330** segundos."
- **Requisito no funcional "Tiempo de espera"**: "el front espera la respuesta de `POST /ask`, `POST /approve` y `GET /threads/{thread_id}/messages` el tiempo configurado, **330** segundos por defecto, sin mínimo forzado. El valor por defecto supera los 300 segundos con los que se prevé desplegar el servicio, y la documentación del front indica que debe superar `ASK_TIMEOUT_SECONDS` del servidor. `GET /health` usa un tiempo de espera propio y fijo de 30 segundos (RF-39)."
- **Caso límite** del valor inválido: "se usan **330** segundos (RF-42)."

### E2. Spec 007: `/health` con respuesta de error
Un servicio de Render que está arrancando puede contestar con un 502 o 503 en lugar de no contestar. Con el texto actual no aparecería el botón Reintentar.

- **RF-39**: "SI `GET /health` no responde en 30 segundos, no se puede establecer la conexión **o responde con un código de error**, ENTONCES EL FRONT muestra el mensaje "El servicio está arrancando o no responde"."

### E3. Spec 006: RF-11 coherente con el tiempo configurable
- **RF-11**: "SI el agente tarda más **del tiempo configurado (60 segundos por defecto)** en atender una petición, ENTONCES EL SISTEMA responde 504 sin guardar nada en el historial."

### E4. Constitución §10
> 10. **Configuración y secretos.** Los valores configurables y las variables de entorno (`DATABASE_URL`, `API_KEY`, límites) se leen en `config.py`. Excepción: el front se despliega aparte y no importa nada del servicio, así que lee `FRONT_API_URL`, `FRONT_API_KEY` y `FRONT_TIMEOUT_SECONDS` en `front/config.py`, solo con `os.getenv`. Las claves viven solo en el entorno local (`.env` o variables de la terminal) y en el panel de Render, nunca en el repo, la imagen ni los logs.

### E5. Constitución §11
Se añade al final del principio: "El front tiene su propio `front/requirements.txt`, con `streamlit` y `httpx` (el mismo cliente que usan los tests)."

## Archivos afectados
| Archivo | Crear / Modificar | Qué cambia | RF |
|---|---|---|---|
| `front/__init__.py` | Crear | Convierte `front` en paquete | RF-1 |
| `front/config.py` | Crear | `load_settings()` con `os.getenv`; tiempo por defecto y constantes (330, 30, 2000, 500, 64) | RF-2, 3, 42 |
| `front/client.py` | Crear | Cliente HTTP del contrato 006, traducción de fallos a mensajes y silenciado de logs de red | RF-1, 4, 10, 11, 18 a 20, 34, 36, 37, 43, 44, 46 |
| `front/state.py` | Crear | Lógica de la sesión sin Streamlit: conversación, envío, plan pendiente, historial, cambio de conversación y validación | RF-12, 14 a 18, 21 a 33, 35, 38 |
| `front/streamlit_app.py` | Crear | Interfaz: estado del servicio, chat, panel de decisión, historial y barra lateral | RF-5 a 9, 13, 15, 16, 24, 25, 39 a 41, 45 |
| `front/requirements.txt` | Crear | `streamlit>=1.37`, `httpx` | RF-1 |
| `front/README.md` | Crear | Variables, arranque y regla del tiempo de espera | criterios de finalización |
| `tests/test_front_config.py`, `test_front_client.py`, `test_front_state.py`, `test_front_app.py`, `test_front_isolation.py` | Crear | Tests por RF | todos |
| `docs/constitution.md` | Modificar | E4 y E5 | — |
| `specs/007-.../spec.md`, `specs/006-.../spec.md` | Modificar | E1, E2 y E3 | RF-39, 42 |
| `AGENTS.md` | Modificar | Quita el `[COMPLETAR]` de `front/` y añade el comando de arranque | — |

No se tocan `app.py`, `app_agent.py`, `config.py` raíz, `src/` ni los `requirements` raíz (`streamlit` y `httpx` ya están para los tests).

## Contrato
El front no cambia ninguna función ni comando existente.

**Arranque** (desde la raíz; PowerShell):
```text
$env:FRONT_API_URL = "https://<servicio>.onrender.com"
$env:FRONT_API_KEY = "<clave>"
$env:FRONT_TIMEOUT_SECONDS = "330"      # opcional
pip install -r front/requirements.txt
streamlit run front/streamlit_app.py --client.toolbarMode=minimal --client.showErrorDetails=none
```

**Configuración**
| Variable | Defecto | Valor no válido |
|---|---|---|
| `FRONT_API_URL` | vacío | vacío → mensaje "Falta FRONT_API_URL" (RF-3) |
| `FRONT_API_KEY` | vacío | vacío → mensaje "Falta FRONT_API_KEY" (RF-3) |
| `FRONT_TIMEOUT_SECONDS` | 330 | no numérico, no finito o ≤ 0 → 330 |

**Interfaz del cliente** (`front/client.py`)
```text
ApiClient(settings, transport=None)
  health()                                   -> Result
  ask(pregunta, thread_id)                   -> Result     # añade auto_aprobar=false
  approve(thread_id, aprobado, comentario)   -> Result
  history(thread_id)                         -> Result     # 404 -> ok con lista vacía

Result(ok, data, message, uncertain)         # nunca lanza excepciones
```

**Ejemplo de entrada y salida**
```text
ask("Organiza una visita", "6f1c…")
  petición: POST /ask?api_key=***  {"pregunta": "Organiza una visita",
            "thread_id": "6f1c…", "auto_aprobar": false}
  200 con pendiente_hitl=true  -> Result(ok=True, data={...}, message=None, uncertain=False)
  504 {"detail": "…"}          -> Result(ok=False, message="…", uncertain=True)
  ReadTimeout                  -> Result(ok=False, message="No se pudo contactar con el servicio", uncertain=True)
  ConnectError                 -> Result(ok=False, message="No se pudo contactar con el servicio", uncertain=False)
  502 con HTML                 -> Result(ok=False, message="El servicio devolvió un error inesperado (código 502)")
  200 que no es JSON           -> Result(ok=False, message="Se ha producido un error inesperado en la aplicación")
```

## Lógica clave
```text
arranque:
  ajustes = load_settings()
  si falta URL o clave: mostrar cuál falta y parar (sin llamar a nada)
  sesión nueva: thread_id = uuid4().hex ; lanzar health en un hilo aparte

estado del servicio (fragmento que se refresca cada 1 s mientras no hay resultado):
  pendiente -> "Comprobando el servicio…"          # el chat ya está dibujado y activo
  ok        -> activo + base de datos ok/error (aviso si error)
  fallo     -> "El servicio está arrancando o no responde" + Reintentar

envío (dos pasos, para impedir peticiones dobles):
  1. la persona envía -> validar -> guardar acción pendiente -> rerun
  2. con acción pendiente: dibujar entradas desactivadas ->
       with spinner: sesion.resultado = cliente.llamada(...)   # se guarda dentro del bloque
       aplicar resultado -> si turno cerrado: recargar historial -> rerun

aplicar resultado de /ask:
  error  -> mostrar mensaje; si uncertain: aviso de estado no garantizado + proponer conversación nueva
  ok     -> añadir respuesta al chat ; pendiente = data.pendiente_hitl

aplicar resultado de /approve:
  ok     -> añadir "Plan aprobado." o "Plan rechazado." ; pendiente = False
  error  -> mostrar mensaje; los botones se mantienen; mismo trato de uncertain

cambio de conversación (nueva o retomar):
  si hay plan pendiente: pedir confirmación; cancelar no cambia nada
  nueva   -> thread_id nuevo, chat e historial vacíos
  retomar -> validar thread_id, adoptarlo, chat vacío, cargar historial

cliente, cualquier llamada:
  desactivar los loggers "httpx" y "httpcore"
  capturar excepciones de httpx y de JSON dentro del cliente; no re-lanzar ni registrar
  antes de devolver un mensaje: sustituir la api_key por *** si apareciera

interfaz: todo el script dentro de "try/except Exception" con el texto fijo
```

## Decisiones técnicas
| Decisión | Alternativa descartada | Por qué |
|---|---|---|
| `/health` en un hilo aparte y un fragmento que sondea el resultado | Llamada directa al principio o al final del script | Una llamada directa bloquea el script hasta 30 s. El hilo cumple RF-6 y RF-9 sin pedir un clic. |
| Lógica en `client.py` y `state.py`, interfaz fina | Todo en `streamlit_app.py` | Permite probar casi todos los RF sin interfaz, como ya hace `src/ui_agente.py`. |
| `Result` en lugar de excepciones | Dejar subir las excepciones de httpx | Algunas incluyen la URL con la clave (RF-43, RF-46). |
| Desactivar los loggers `httpx` y `httpcore` | Un filtro que enmascare | `httpx` registra la URL completa en cada petición; apagarlo no depende de acertar con un patrón. |
| Envío en dos pasos con entradas desactivadas | Llamar en el mismo ciclo del clic | Sin desactivar, un segundo clic interrumpe el script y puede perderse la respuesta (RF-15). |
| `from front import config` y raíz añadida a `sys.path` en la app | `import config` | Chocaría con el `config.py` raíz, que el front no debe usar. |
| Configuración mediante una función `load_settings()` | Constantes de módulo | Se prueba sin recargar módulos. |
| `ConnectTimeout` se trata como fallo de conexión | Tratarlo como tiempo agotado | La petición no llegó, así que el estado de la conversación no cambió (RF-37, RF-38). |
| Un solo valor de timeout de httpx | Medir el tiempo total | El servicio responde de una vez; el tiempo de lectura equivale en la práctica al total. |
| `AppTest` de Streamlit con `httpx.MockTransport` | Navegador automatizado | No añade dependencias y no usa red. |
| `thread_id` con `uuid4().hex` (32 caracteres) | UUID con guiones | Los dos cumplen el límite de 64; el formato corto se copia mejor. |

## Estrategia de tests
**Dobles**: `httpx.MockTransport` con un manejador que guarda cada petición y devuelve respuestas guionizadas o lanza `ConnectError` y `ReadTimeout`; un ejecutor síncrono (o que nunca termina) en lugar del hilo de `/health`; `monkeypatch` del entorno. Ningún test usa red ni el servicio real.

**Test obligatorio**: `test_front_client.py::test_ask_envia_auto_aprobar_false`.

**Aislamiento**: `test_front_isolation.py` analiza los `import` de `front/` y exige que solo aparezcan la biblioteca estándar, `streamlit`, `httpx` y `front`.

**Contrato**: cuando la 006 esté fusionada, un test opcional pasa el `TestClient` de la API al cliente del front para detectar diferencias con el servidor simulado.

**Solo a mano**:
- Textos que pone Streamlit por su cuenta (RF-5): revisar la pantalla.
- Chat usable mientras `/health` tarda (RF-9): arrancar contra un servicio dormido y escribir antes de que aparezca el estado.
- Indicador de espera visible (RF-15).
- Consola de `streamlit run` sin la clave (RF-43).
- Demo completa contra el servicio desplegado (criterios de finalización).

## Orden de implementación (para las tareas)
1. **Núcleo**: configuración y aislamiento → cliente HTTP → estado de sesión (chat y aprobación) → historial → errores → interfaz → estado del servicio → README.
2. **Extras, al final**: RF-8, RF-38, RF-28, RF-29 y RF-30, RF-31 a RF-33.

## Riesgos
- **Dependencia de la 006**: la API aún no existe. El front se construye contra el servidor simulado y la demo manual espera a la 006 desplegada.
- **Interrupciones de Streamlit**: una interacción durante una petición larga puede descartar la respuesta. Se mitiga con las entradas desactivadas y guardando el resultado en la misma instrucción.
- **Refresco del fragmento de `/health`** durante un envío: se detiene en cuanto hay resultado, pero conviene comprobarlo a mano con un arranque en frío.
- **Esperas de hasta 330 s** con un spinner, y proxies intermedios que corten antes: se vería como fallo de conexión.
- **En local**, con el servicio a 60 s, un servicio colgado tarda 330 s en avisar si no se baja `FRONT_TIMEOUT_SECONDS`.
- **Límite de 30 peticiones por minuto compartido**: cada turno gasta dos (pregunta e historial) y todas las personas usan la misma clave.
- **Textos en inglés propios de Streamlit** que no se pueden traducir desde la app.
- **Las opciones de arranque** (`toolbarMode`, `showErrorDetails`) se pierden si se arranca sin ellas; la protección principal es el `try` de la interfaz.
- **La `api_key` viaja en la URL** (contrato 006): puede quedar en registros de proxies que el front no controla.

## Trazabilidad
| RF | Parte del plan | Test (`tests/…`) |
|---|---|---|
| RF-1 | aislamiento | `test_front_isolation.py::test_front_solo_importa_lo_permitido` |
| RF-2 | `load_settings` | `test_front_config.py::test_lee_el_entorno` |
| RF-3 | arranque | `test_front_app.py::test_sin_configuracion_no_llama` |
| RF-4 | cliente, interfaz | `test_front_app.py::test_la_clave_no_aparece_en_pantalla` |
| RF-5 | interfaz | `test_front_app.py::test_textos_en_espanol` + manual |
| RF-6 | estado del servicio | `test_front_app.py::test_health_al_abrir_sin_api_key` |
| RF-7 | estado del servicio | `test_front_app.py::test_muestra_estado_de_la_bd` |
| RF-8 (extra) | estado del servicio | `test_front_app.py::test_aviso_bd_caida` |
| RF-9 | hilo y fragmento | `test_front_app.py::test_chat_activo_con_health_pendiente` + manual |
| RF-10 | cliente `ask` | `test_front_client.py::test_ask_envia_pregunta_thread_y_clave` |
| RF-11 | cliente `ask` | `test_front_client.py::test_ask_envia_auto_aprobar_false` |
| RF-12 | sesión nueva | `test_front_state.py::test_sesion_nueva_crea_thread_id` |
| RF-13 | interfaz | `test_front_app.py::test_muestra_thread_id` |
| RF-14 | aplicar `/ask` | `test_front_app.py::test_muestra_la_respuesta` |
| RF-15 | envío en dos pasos | `test_front_app.py::test_entradas_desactivadas_en_espera` + manual |
| RF-16 | panel de decisión | `test_front_app.py::test_panel_con_plan_pendiente` |
| RF-17 | panel de decisión | `test_front_state.py::test_no_admite_pregunta_con_plan_pendiente` |
| RF-18 | cliente `approve` | `test_front_client.py::test_aprobar_envia_true` |
| RF-19 | cliente `approve` | `test_front_client.py::test_rechazar_envia_false` |
| RF-20 | cliente `approve` | `test_front_client.py::test_envia_comentario_si_lo_hay` |
| RF-21 | aplicar `/approve` | `test_front_app.py::test_plan_aprobado_sin_repetir_respuesta` |
| RF-22 | aplicar `/approve` | `test_front_app.py::test_plan_rechazado_permite_preguntar` |
| RF-23 | recarga de historial | `test_front_state.py::test_recarga_historial_al_cerrar_turno` |
| RF-24 | panel de historial | `test_front_app.py::test_historial_muestra_role_content_fecha` |
| RF-25 | panel de historial | `test_front_app.py::test_etiquetas_aprobado_rechazado` |
| RF-26 | cliente `history` | `test_front_client.py::test_historial_404_es_vacio` |
| RF-27 | cambio de conversación | `test_front_state.py::test_conversacion_nueva` |
| RF-28 (extra) | retomar | `test_front_state.py::test_retomar_thread_carga_historial` |
| RF-29 (extra) | confirmación | `test_front_state.py::test_pide_confirmacion_con_plan_pendiente` |
| RF-30 (extra) | confirmación | `test_front_state.py::test_cancelar_mantiene_conversacion` |
| RF-31 (extra) | validación | `test_front_state.py::test_pregunta_no_valida_no_llama` |
| RF-32 (extra) | validación | `test_front_state.py::test_comentario_largo_no_llama` |
| RF-33 (extra) | validación | `test_front_state.py::test_thread_id_no_valido_no_llama` |
| RF-34 | traducción de fallos | `test_front_client.py::test_error_muestra_detail` (401, 409, 422, 429, 500, 503, 504) |
| RF-35 | aplicar resultado | `test_front_state.py::test_error_mantiene_conversacion` |
| RF-36 | traducción de fallos | `test_front_client.py::test_error_sin_detail_muestra_codigo` |
| RF-37 | traducción de fallos | `test_front_client.py::test_sin_respuesta_o_sin_conexion` |
| RF-38 (extra) | `uncertain` | `test_front_state.py::test_504_y_timeout_proponen_conversacion_nueva` |
| RF-39 | estado del servicio | `test_front_client.py::test_health_usa_30_segundos`, `test_front_app.py::test_mensaje_arrancando` |
| RF-40 | estado del servicio | `test_front_app.py::test_boton_reintentar` |
| RF-41 | estado del servicio | `test_front_app.py::test_reintentar_consulta_de_nuevo` |
| RF-42 | `load_settings` | `test_front_config.py::test_timeout_no_valido_usa_330` |
| RF-43 | loggers de red | `test_front_client.py::test_ningun_log_contiene_la_clave` + manual |
| RF-44 | captura general | `test_front_app.py::test_error_inesperado_sin_traza` |
| RF-45 | panel de historial | `test_front_app.py::test_muestra_comentario` |
| RF-46 | `Result.message` | `test_front_client.py::test_mensajes_solo_detail_o_fijos` |
