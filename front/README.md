# Front del agente del Retiro

App Streamlit que solo habla por HTTP con el servicio del agente (spec 006). No ejecuta el agente ni el RAG y no accede a la base de datos.

## Configuración

El front lee tres variables de entorno. No carga ningún archivo `.env`: hay que definirlas en la terminal o en el panel del proveedor.

| Variable | Obligatoria | Valor por defecto | Para qué |
|---|---|---|---|
| `FRONT_API_URL` | Sí | — | URL base del servicio, con `https://` |
| `FRONT_API_KEY` | Sí | — | Clave del servicio (la misma que su `API_KEY`) |
| `FRONT_TIMEOUT_SECONDS` | No | 330 | Espera máxima de `/ask`, `/approve` y el historial |

**`FRONT_TIMEOUT_SECONDS` debe ser mayor que `ASK_TIMEOUT_SECONDS` del servicio.** Si no, el front deja de esperar mientras el servicio sigue trabajando. Un valor no numérico o menor o igual que 0 se sustituye por 330. `/health` espera siempre 30 segundos.

La clave no se escribe en el repositorio. El front no la muestra en pantalla ni en sus registros.

## Arranque

Desde la raíz del repositorio, en PowerShell:

```powershell
pip install -r front/requirements.txt
$env:FRONT_API_URL = "https://<servicio>.onrender.com"
$env:FRONT_API_KEY = "<clave>"
streamlit run front/streamlit_app.py --client.toolbarMode=minimal --client.showErrorDetails=none
```

Conviene arrancar siempre con las dos opciones `--client...`: ocultan el menú de desarrollo y las trazas de Streamlit.

## Qué se ve

- **Barra lateral**: estado del servicio (con **Reintentar** si no responde), identificador de la conversación, **Conversación nueva**, campo para **Retomar** una conversación anterior e historial.
- **Zona principal**: chat y, cuando hay una propuesta pendiente, comentario opcional con **Aprobar** y **Rechazar**.

Con el servicio dormido, la primera consulta de estado puede tardar hasta 30 segundos; el chat se puede usar mientras tanto.

## Retomar una conversación

Copia el identificador de la barra lateral antes de cerrar o recargar la página. Para volver, pégalo en **Retomar una conversación** y pulsa **Retomar**: se carga su historial y las preguntas siguientes continúan en ella. El identificador debe tener entre 1 y 64 caracteres, sin espacios.

Si hay una propuesta pendiente, **Conversación nueva** y **Retomar** piden confirmación: la propuesta quedaría sin decidir y sin guardarse en el historial.

## Limitaciones

- Recargar la página empieza una conversación nueva; la anterior solo se recupera si se guardó su identificador.
- Al retomar se ve el historial, no el chat anterior ni una propuesta pendiente: el servicio no permite consultarla, y la siguiente pregunta devolvería un 409.
- Tras un 504 o un tiempo agotado la app avisa de que el estado de la conversación no está garantizado y ofrece **Empezar conversación nueva**. El aviso se mantiene hasta cambiar de conversación.
- El servicio limita las peticiones por minuto y todas las personas comparten la clave; cada turno cerrado gasta dos (pregunta e historial).

## Tests

```powershell
python -m pytest tests -k front -q
```

Usan un servicio simulado: sin red ni servicio real.
