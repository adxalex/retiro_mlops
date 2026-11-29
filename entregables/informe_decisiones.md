# Informe de decisiones: PostgreSQL, Docker y Render

**Proyecto:** `retiro_mlops`  
**Fecha:** 29-11-2026

## 1. Decisiones

- **PostgreSQL:** almacena conversaciones y turnos. La conexión se configura mediante `DATABASE_URL`.
- **Docker:** empaqueta la API y sus dependencias. Las credenciales se inyectan mediante variables de entorno.
- **Render:** ejecuta la API como servicio Docker. Se mantiene un único worker porque parte del estado de LangGraph permanece en memoria.
- **ChromaDB en Render Free:** el índice se descarga desde GitHub al arrancar y se verifica mediante SHA-256 antes de extraerlo, ya que el servicio no dispone de disco persistente.

## 2. Problemas y soluciones

| Problema | Solución / estado |
|---|---|
| URL de PostgreSQL incompatible | Normalización a `postgresql+psycopg://` y timeout de conexión. Cubierto por tests. |
| HTTP 404 al descargar `chroma.zip` | Se corrigió `INDEX_URL` con la URL real del adjunto de GitHub. El usuario confirmó que volvió a funcionar. |
| HTTP 504 en `/ask` | Se aumentó `ASK_TIMEOUT_SECONDS` a 300 y volvió a funcionar. |

## 3. Límites conocidos

- El filesystem de Render Free es efímero: Chroma puede tener que descargarse de nuevo tras un reinicio.
- Los cambios hechos en la copia local de Chroma no son persistentes.
- El historial de PostgreSQL persiste, pero el checkpoint de LangGraph sigue en memoria.
- `create_all()` crea tablas, pero no sustituye migraciones de esquema.
- El timeout de 180 segundos amplía la espera; no identifica por sí mismo operaciones lentas.

## 4. Evidencias

Tests disponibles en el repositorio:
- `tests/test_db_url.py`: normalización de URL y configuración del motor.
- `tests/test_db_repository.py`: guardado, listado, orden y comprobación de conexión.
- `tests/test_docker_config.py`: configuración Docker, puerto, worker y ausencia de secretos.
- `tests/test_api_ask.py::test_ask_timeout_devuelve_504_y_no_guarda_turno`: comportamiento ante timeout.

Pruebas manuales comunicadas:
- La descarga de Chroma funcionó tras corregir la URL.
- La API volvió a responder tras configurar el timeout en 300 segundos.

Para completar la evidencia, adjuntar capturas o logs sanitizados de un despliegue correcto en Render, `/health`, persistencia de un turno en PostgreSQL y una consulta RAG. No incluir API Keys ni cadenas de conexión.