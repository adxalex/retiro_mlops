"""Cliente HTTP del contrato de la spec 006. No lanza excepciones."""

import logging
import threading
from concurrent.futures import Future
from dataclasses import dataclass
from typing import Any
from urllib.parse import quote

import httpx

from front.config import HEALTH_TIMEOUT_SECONDS, Settings

NO_CONTACT_MESSAGE = "No se pudo contactar con el servicio"
HTTP_ERROR_MESSAGE = "El servicio devolvió un error inesperado (código {code})"
UNEXPECTED_MESSAGE = "Se ha producido un error inesperado en la aplicación"
STARTING_MESSAGE = "El servicio está arrancando o no responde"

# Estas librerías registran la URL, que lleva la clave en la consulta.
NETWORK_LOGGERS = ("httpx", "httpcore")


@dataclass(frozen=True)
class Result:
    ok: bool
    data: Any = None
    message: str | None = None
    uncertain: bool = False


def _silence_network_logs() -> None:
    for name in NETWORK_LOGGERS:
        logging.getLogger(name).setLevel(logging.CRITICAL + 1)


def _is_turn(data: Any) -> bool:
    return isinstance(data, dict) and {"respuesta", "pendiente_hitl"} <= data.keys()


class ApiClient:
    def __init__(self, settings: Settings, transport: httpx.BaseTransport | None = None):
        self._settings = settings
        self._transport = transport
        _silence_network_logs()

    def health(self) -> Result:
        try:
            response = self._send("GET", "/health", HEALTH_TIMEOUT_SECONDS, use_key=False)
            if not response.is_success:
                return Result(False, message=STARTING_MESSAGE)
            data = response.json()
            if not isinstance(data, dict) or "db" not in data:
                return Result(False, message=UNEXPECTED_MESSAGE)
            return Result(True, data=data)
        except httpx.TransportError:
            return Result(False, message=STARTING_MESSAGE)
        except Exception:
            return Result(False, message=UNEXPECTED_MESSAGE)

    def ask(self, pregunta: str, thread_id: str) -> Result:
        body = {"pregunta": pregunta, "thread_id": thread_id, "auto_aprobar": False}
        return self._call("POST", "/ask", _is_turn, body=body, runs_agent=True)

    def approve(self, thread_id: str, aprobado: bool, comentario: str = "") -> Result:
        body = {"thread_id": thread_id, "aprobado": aprobado}
        if comentario.strip():
            body["comentario"] = comentario.strip()
        return self._call("POST", "/approve", _is_turn, body=body, runs_agent=True)

    def history(self, thread_id: str) -> Result:
        path = f"/threads/{quote(thread_id, safe='')}/messages"
        return self._call(
            "GET", path, lambda data: isinstance(data, list), empty_on_404=True
        )

    def _send(self, method, path, timeout, body=None, use_key=True) -> httpx.Response:
        params = {"api_key": self._settings.api_key} if use_key else None
        with httpx.Client(
            base_url=self._settings.api_url,
            transport=self._transport,
            timeout=timeout,
        ) as client:
            return client.request(method, path, params=params, json=body)

    def _call(
        self, method, path, is_valid, body=None, empty_on_404=False, runs_agent=False
    ) -> Result:
        # Con runs_agent, un 504 o un tiempo agotado dejan el estado sin garantía.
        # El texto de las excepciones no se usa: puede incluir la URL.
        try:
            response = self._send(method, path, self._settings.timeout, body=body)
            if empty_on_404 and response.status_code == 404:
                return Result(True, data=[])
            if not response.is_success:
                return Result(
                    False,
                    message=self._error_message(response),
                    uncertain=runs_agent and response.status_code == 504,
                )
            data = response.json()
            if not is_valid(data):
                return Result(False, message=UNEXPECTED_MESSAGE)
            return Result(True, data=data)
        except (httpx.ReadTimeout, httpx.WriteTimeout):
            # La petición pudo llegar: el servicio puede seguir trabajando.
            return Result(False, message=NO_CONTACT_MESSAGE, uncertain=runs_agent)
        except httpx.TransportError:
            return Result(False, message=NO_CONTACT_MESSAGE)
        except Exception:
            return Result(False, message=UNEXPECTED_MESSAGE)

    def _error_message(self, response: httpx.Response) -> str:
        try:
            detail = response.json()["detail"]
        except Exception:
            detail = None
        if not isinstance(detail, str) or not detail.strip():
            return HTTP_ERROR_MESSAGE.format(code=response.status_code)
        key = self._settings.api_key
        if key:
            detail = detail.replace(key, "***").replace(quote(key, safe=""), "***")
        return detail


def build_client(settings: Settings) -> ApiClient:
    return ApiClient(settings)


def start_health_check(api: ApiClient) -> Future:
    """Consulta /health en un hilo aparte para no bloquear la interfaz."""
    future: Future = Future()
    threading.Thread(
        target=lambda: future.set_result(api.health()), daemon=True
    ).start()
    return future
