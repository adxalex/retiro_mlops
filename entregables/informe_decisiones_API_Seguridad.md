## API y seguridad

### 1. Qué decidimos y por qué

- Utilizar FastAPI para implementar los endpoints del servicio, separando la lógica de la API y los esquemas de validación.
- Proteger las rutas mediante API Key y un middleware de seguridad para impedir accesos no autorizados.
- Incorporar un límite de peticiones por minuto para controlar el uso de la API.
- Implementar timeouts en `/ask` y `/approve` para evitar que las operaciones bloqueen indefinidamente las peticiones, devolviendo HTTP 504 cuando se supera el tiempo establecido.
- Registrar las peticiones incluyendo método, ruta, `thread_id`, duración y código HTTP, evitando exponer información sensible.

### 2. Qué salió mal y cómo se arregló

- Se tuvieron que ajustar las comprobaciones del middleware para garantizar el orden correcto de las validaciones: disponibilidad de configuración, API Key, límite de peticiones y validación de los datos.
- Se trabajó en el control de operaciones que podían prolongarse demasiado, incorporando mecanismos de timeout y pruebas para comprobar su comportamiento.
- Se añadieron y ajustaron tests para verificar los escenarios de aprobación, errores de autenticación, limitación de peticiones y gestión de tiempos de espera.
- **Incompatibilidad en el tipo de datos del plan:** se detectó una discrepancia entre `list[dict]` y `list[str]` en la estructura del plan. Esta diferencia debe tenerse en cuenta para mantener la coherencia entre los componentes que generan y procesan los planes.

### 3. Límites conocidos

- El límite de peticiones se gestiona en memoria, por lo que el contador se reinicia al reiniciar la aplicación y no se comparte entre varios procesos.
- Los timeouts tienen un valor configurable. Una operación que supera el tiempo establecido puede devolver HTTP 504 aunque el procesamiento interno continúe.
- La protección de la API depende de que las variables de configuración necesarias estén correctamente definidas.
- **API Key en la URL:** la autenticación utiliza el parámetro `api_key` en la URL de las peticiones protegidas. Esto puede hacer que la clave quede expuesta en determinados registros o historiales si no se enmascara correctamente.
- **Planes pendientes en memoria:** los planes que esperan la aprobación humana se mantienen en memoria, por lo que no persisten si se reinicia el servicio.
- **Error al guardar la aprobación:** si falla el guardado del resultado de `/approve`, el servicio devuelve un error HTTP 503.

### 4. Evidencias (tests automatizados)

- `tests/test_api_gate.py`: comprobación de la autenticación mediante API Key, respuestas HTTP 401 y gestión de la configuración de seguridad.
- `tests/test_api_limiter.py`: comprobación del límite de peticiones y de la respuesta HTTP 429 cuando se supera.
- `tests/test_api_approve.py`: pruebas del endpoint de aprobación, incluyendo los escenarios de timeout y gestión de errores.
- `tests/test_api_ask.py`: comprobación del comportamiento del endpoint `/ask`, incluyendo el control de tiempos de espera.

En la última ejecución completa comunicada se obtuvieron **760 tests superados, 53 deseleccionados y 18 warnings**.