"""Cliente HTTP del front contra un servidor simulado y contra la API en proceso."""

import json
import logging

import httpx
import pytest
from fastapi.testclient import TestClient

from front.client import ApiClient
from front.config import Settings

KEY = "clave-secreta"
NO_CONTACT = "No se pudo contactar con el servicio"
UNEXPECTED = "Se ha producido un error inesperado en la aplicación"
STARTING = "El servicio está arrancando o no responde"

ASK_BODY = {
    "respuesta": "Hola",
    "plan": [],
    "thread_id": "hilo-1",
    "done": True,
    "pendiente_hitl": False,
    "error": None,
}


def unexpected_error(message, request):
    """Fallo ajeno a HTTP cuyo texto incluye la URL."""
    return RuntimeError(message)


class Server:
    """Servidor simulado: guarda las peticiones y responde lo indicado."""

    def __init__(self, status=200, body=ASK_BODY, text=None, error=None):
        self.requests = []
        self.status = status
        self.body = body
        self.text = text
        self.error = error

    def __call__(self, request):
        self.requests.append(request)
        if self.error is not None:
            # Como httpx real, el texto del error puede contener la URL.
            raise self.error(f"fallo en {request.url}", request=request)
        if self.text is not None:
            return httpx.Response(self.status, text=self.text)
        return httpx.Response(self.status, json=self.body)

    def sent(self):
        return json.loads(self.requests[-1].content)


def make_client(server, timeout=330.0):
    settings = Settings("https://servicio.example.com", KEY, timeout)
    return ApiClient(settings, transport=httpx.MockTransport(server))


def test_ask_envia_auto_aprobar_false():
    server = Server()
    make_client(server).ask("Hola", "hilo-1")
    assert server.sent()["auto_aprobar"] is False


def test_ask_envia_pregunta_thread_y_clave():
    server = Server()
    result = make_client(server, timeout=44).ask("Hola", "hilo-1")

    request = server.requests[-1]
    assert (request.method, request.url.path) == ("POST", "/ask")
    assert request.url.params["api_key"] == KEY
    assert server.sent()["pregunta"] == "Hola"
    assert server.sent()["thread_id"] == "hilo-1"
    assert request.extensions["timeout"]["read"] == 44
    assert result.ok and result.data["respuesta"] == "Hola"
    assert result.message is None and result.uncertain is False


def test_health_sin_clave_y_con_30_segundos():
    server = Server(body={"status": "ok", "storage": "postgres", "db": "ok"})
    result = make_client(server).health()

    request = server.requests[-1]
    assert (request.method, request.url.path) == ("GET", "/health")
    assert "api_key" not in request.url.params
    assert request.extensions["timeout"]["read"] == 30
    assert result.ok and result.data["db"] == "ok"


@pytest.mark.parametrize(
    "server",
    [
        Server(error=httpx.ConnectError),
        Server(error=httpx.ReadTimeout),
        Server(status=502, text="<html>arrancando</html>"),
        Server(status=503, body={"detail": "No disponible"}),
    ],
)
def test_health_fallido_muestra_arrancando(server):
    result = make_client(server).health()
    assert not result.ok
    assert result.message == STARTING


@pytest.mark.parametrize("approved", [True, False])
def test_aprobar_y_rechazar(approved):
    server = Server()
    make_client(server).approve("hilo-1", approved, "")

    request = server.requests[-1]
    assert (request.method, request.url.path) == ("POST", "/approve")
    assert request.url.params["api_key"] == KEY
    assert server.sent() == {"thread_id": "hilo-1", "aprobado": approved}


def test_envia_comentario_si_lo_hay():
    server = Server()
    make_client(server).approve("hilo-1", True, "Perfecto")
    assert server.sent()["comentario"] == "Perfecto"


def test_historial_devuelve_la_lista():
    messages = [{"role": "user", "content": "Hola", "created_at": "2026-11-29T10:00:00Z"}]
    server = Server(body=messages)
    result = make_client(server).history("hilo-1")

    request = server.requests[-1]
    assert (request.method, request.url.path) == ("GET", "/threads/hilo-1/messages")
    assert request.url.params["api_key"] == KEY
    assert result.ok and result.data == messages


def test_historial_404_es_vacio():
    server = Server(status=404, body={"detail": "No hay mensajes"})
    result = make_client(server).history("hilo-1")
    assert result.ok and result.data == [] and result.message is None


@pytest.mark.parametrize("status", [401, 409, 422, 429, 500, 503, 504])
def test_error_muestra_detail(status):
    server = Server(status=status, body={"detail": f"Mensaje {status}"})
    result = make_client(server).ask("Hola", "hilo-1")
    assert not result.ok
    assert result.message == f"Mensaje {status}"


@pytest.mark.parametrize(
    "server",
    [
        Server(status=502, text="<html>Bad gateway</html>"),
        Server(status=502, body={"otro": "campo"}),
        Server(status=502, body={"detail": [{"msg": "lista"}]}),
        Server(status=502, body=["lista"]),
    ],
)
def test_error_sin_detail_muestra_codigo(server):
    result = make_client(server).ask("Hola", "hilo-1")
    assert result.message == "El servicio devolvió un error inesperado (código 502)"


@pytest.mark.parametrize(
    "error",
    [httpx.ConnectError, httpx.ConnectTimeout, httpx.ReadTimeout, httpx.RemoteProtocolError],
)
def test_sin_respuesta_o_sin_conexion(error):
    result = make_client(Server(error=error)).ask("Hola", "hilo-1")
    assert not result.ok
    assert result.message == NO_CONTACT


@pytest.mark.parametrize(
    "server",
    [
        Server(text="<html>no es JSON</html>"),
        Server(body=["no", "es", "un", "turno"]),
        Server(body={"otra": "forma"}),
        Server(error=unexpected_error),
    ],
)
def test_respuesta_o_fallo_inesperado(server):
    result = make_client(server).ask("Hola", "hilo-1")
    assert not result.ok
    assert result.message == UNEXPECTED


def test_ningun_log_contiene_la_clave(caplog):
    caplog.set_level(logging.DEBUG)
    make_client(Server()).ask("Hola", "hilo-1")
    make_client(Server(status=401, body={"detail": "No"})).history("hilo-1")
    make_client(Server(error=httpx.ConnectError)).approve("hilo-1", True, "")
    assert KEY not in caplog.text


@pytest.mark.parametrize(
    "server",
    [
        Server(status=401, body={"detail": f"Clave {KEY} incorrecta"}),
        Server(error=httpx.ConnectError),
        Server(error=httpx.ReadTimeout),
        Server(text=f"respuesta rara con {KEY}"),
    ],
)
def test_mensajes_no_contienen_la_clave(server):
    result = make_client(server).ask("Hola", "hilo-1")
    assert KEY not in result.message
    assert KEY not in repr(result)


# --- Estado no garantizado tras un 504 o un tiempo agotado ---


def send_turn(client, route):
    if route == "ask":
        return client.ask("Hola", "hilo-1")
    return client.approve("hilo-1", True, "")


@pytest.mark.parametrize("route", ["ask", "approve"])
@pytest.mark.parametrize(
    "server",
    [
        Server(status=504, body={"detail": "Tiempo agotado"}),
        Server(status=504, text="<html>gateway</html>"),
        Server(error=httpx.ReadTimeout),
        Server(error=httpx.WriteTimeout),
    ],
)
def test_504_y_tiempo_agotado_dejan_el_estado_incierto(server, route):
    result = send_turn(make_client(server), route)
    assert not result.ok and result.message
    assert result.uncertain is True


@pytest.mark.parametrize("route", ["ask", "approve"])
@pytest.mark.parametrize(
    "server",
    [
        Server(error=httpx.ConnectError),
        Server(error=httpx.ConnectTimeout),
        Server(status=500, body={"detail": "Error"}),
        Server(status=503, body={"detail": "No disponible"}),
        Server(status=409, body={"detail": "Plan pendiente"}),
    ],
)
def test_otros_fallos_no_dejan_el_estado_incierto(server, route):
    assert send_turn(make_client(server), route).uncertain is False


@pytest.mark.parametrize(
    "server",
    [Server(status=504, body={"detail": "Lento"}), Server(error=httpx.ReadTimeout)],
)
def test_el_historial_nunca_deja_el_estado_incierto(server):
    assert make_client(server).history("hilo-1").uncertain is False


# --- Contrato: el cliente frente a la API de la spec 006, en proceso ---


def forward_to(api):
    """Transporte que reenvía cada petición al cliente de pruebas de la API."""

    def handler(request):
        response = api.request(
            request.method,
            request.url.raw_path.decode(),
            content=request.content,
            headers={"content-type": "application/json"},
        )
        return httpx.Response(
            response.status_code,
            content=response.content,
            headers={"content-type": response.headers["content-type"]},
        )

    return httpx.MockTransport(handler)


def api_front(api, key="test-key"):
    return ApiClient(Settings("http://testserver", key, 330.0), transport=forward_to(api))


def test_contrato_turno_sin_plan_e_historial(api_client):
    client = api_front(api_client)

    assert client.health().data["db"] == "ok"
    assert client.history("hilo-nuevo").data == []

    answer = client.ask("¿Qué hay en el Retiro?", "hilo-1")
    assert answer.ok, answer.message
    assert answer.data["pendiente_hitl"] is False

    messages = client.history("hilo-1").data
    assert [m["role"] for m in messages] == ["user", "assistant"]


def test_contrato_errores_con_detail(api_client):
    denied = api_front(api_client, key="otra-clave").ask("Hola", "hilo-1")
    assert not denied.ok and denied.message
    assert "código" not in denied.message

    no_pending = api_front(api_client).approve("hilo-1", True, "")
    assert not no_pending.ok and no_pending.message
    assert "código" not in no_pending.message


def test_contrato_plan_pendiente(in_memory_repo, monkeypatch):
    import config
    from api import create_app

    class PlanAgent:
        def procesar_turno(self, texto, thread_id, imagen=None):
            return {
                "respuesta": "Propuesta",
                "plan": ["Paso uno", "Paso dos"],
                "pendiente_aprobacion": True,
                "done": False,
                "error": None,
            }

    monkeypatch.setattr(config, "API_KEY", "test-key")
    app = create_app(repo=in_memory_repo, agent=PlanAgent())

    with TestClient(app, raise_server_exceptions=False) as api:
        result = api_front(api).ask("Organiza una visita", "hilo-plan")

    assert result.ok, result.message
    assert result.data["pendiente_hitl"] is True
