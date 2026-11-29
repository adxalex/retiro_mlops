"""Interfaz Streamlit del front contra un servicio simulado, sin red."""

import json
from concurrent.futures import Future
from pathlib import Path

import httpx
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from front import client as front_client
from front import state as front_state

APP = str(Path(__file__).resolve().parents[1] / "front" / "streamlit_app.py")
KEY = "clave-secreta"
UNEXPECTED = "Se ha producido un error inesperado en la aplicación"
STARTING = "El servicio está arrancando o no responde"


class FakeService:
    """Servicio simulado; cada ruta se puede reprogramar en el test."""

    def __init__(self):
        self.requests = []
        self.health = (200, {"status": "ok", "storage": "postgres", "db": "ok"})
        self.ask = (200, self.turn("Respuesta del agente"))
        self.approve = (200, self.turn("Propuesta de visita"))
        self.history = (404, {"detail": "Sin mensajes"})
        self.on_ask = None

    @staticmethod
    def turn(answer, pending=False):
        return {
            "respuesta": answer,
            "plan": [],
            "thread_id": "x",
            "done": not pending,
            "pendiente_hitl": pending,
            "error": None,
        }

    def __call__(self, request):
        self.requests.append(request)
        path = request.url.path
        if path == "/ask" and self.on_ask:
            self.on_ask()
        if path.endswith("/messages"):
            status, body = self.history
        else:
            status, body = getattr(self, path.strip("/"))
        return httpx.Response(status, json=body)

    def paths(self):
        return [request.url.path for request in self.requests]


def completed_health(api):
    future = Future()
    future.set_result(api.health())
    return future


@pytest.fixture
def service(monkeypatch):
    server = FakeService()
    monkeypatch.setenv("FRONT_API_URL", "https://servicio.example.com")
    monkeypatch.setenv("FRONT_API_KEY", KEY)
    monkeypatch.delenv("FRONT_TIMEOUT_SECONDS", raising=False)
    monkeypatch.setattr(
        front_client,
        "build_client",
        lambda settings: front_client.ApiClient(
            settings, transport=httpx.MockTransport(server)
        ),
    )
    monkeypatch.setattr(front_client, "start_health_check", completed_health)
    return server


def start():
    app = AppTest.from_file(APP, default_timeout=60)
    return app.run()


def screen(app):
    """Todo el texto visible, para buscar mensajes."""
    elements = []
    for kind in ("title", "subheader", "markdown", "caption", "code",
                 "error", "warning", "info", "success"):
        elements.extend(getattr(app, kind))
    return "\n".join(str(element.value) for element in elements)


def values(elements):
    return [element.value for element in elements]


def ask(app, question="¿Qué hay en el Retiro?"):
    return app.chat_input[0].set_value(question).run()


def propose(app, service):
    service.ask = (200, service.turn("Propuesta de visita", pending=True))
    return ask(app, "Organiza una visita")


def has_button(app, key):
    return any(button.key == key for button in app.button)


# --- Configuración, estado del servicio y textos ---


@pytest.mark.parametrize(
    "variable, expected",
    [("FRONT_API_URL", "Falta FRONT_API_URL"), ("FRONT_API_KEY", "Falta FRONT_API_KEY")],
)
def test_sin_configuracion_no_llama(service, monkeypatch, variable, expected):
    monkeypatch.delenv(variable)
    app = start()

    assert values(app.error) == [expected]
    assert len(app.chat_input) == 0
    assert service.requests == []


def test_health_al_abrir_sin_api_key(service):
    app = start()

    assert service.paths() == ["/health"]
    assert "api_key" not in service.requests[0].url.params
    assert "Servicio activo" in values(app.sidebar.success)


@pytest.mark.parametrize("db", ["ok", "error"])
def test_muestra_estado_de_la_bd(service, db):
    service.health = (200, {"status": "ok", "storage": "postgres", "db": db})
    assert f"Base de datos: {db}" in screen(start())


def test_mensaje_arrancando_y_chat_utilizable(service):
    service.health = (502, {"detail": "arrancando"})
    app = start()

    assert STARTING in values(app.sidebar.error)
    assert has_button(app, "retry_health")
    assert not app.chat_input[0].proto.disabled


def test_reintentar_consulta_de_nuevo(service):
    service.health = (502, {})
    app = start()
    service.health = (200, {"status": "ok", "storage": "postgres", "db": "ok"})

    app.button(key="retry_health").click().run()

    assert service.paths() == ["/health", "/health"]
    assert "Servicio activo" in values(app.sidebar.success)
    assert not has_button(app, "retry_health")


def test_health_no_se_repite_en_cada_interaccion(service):
    app = ask(start())
    assert service.paths().count("/health") == 1
    assert not app.exception


def test_chat_activo_con_health_pendiente(service, monkeypatch):
    monkeypatch.setattr(front_client, "start_health_check", lambda api: Future())
    app = start()

    assert "Comprobando el servicio" in screen(app)
    assert not app.chat_input[0].proto.disabled
    ask(app)
    assert "Respuesta del agente" in screen(app)


def test_textos_en_espanol(service):
    app = propose(start(), service)

    assert values(app.title) == ["Asistente del Parque del Retiro"]
    assert app.chat_input[0].proto.placeholder == "Escribe tu pregunta"
    assert {b.key: b.label for b in app.button} == {
        "new_conversation": "Conversación nueva",
        "approve": "Aprobar",
        "reject": "Rechazar",
    }
    assert app.text_area[0].label == "Comentario (opcional)"


def test_la_clave_no_aparece_en_pantalla(service):
    service.ask = (401, {"detail": f"Clave {KEY} no válida"})
    app = ask(start())

    assert "no válida" in screen(app)
    assert KEY not in screen(app)


# --- Chat ---


def test_muestra_thread_id_y_lo_envia(service):
    app = start()
    thread_id = app.sidebar.code[0].value
    ask(app)

    sent = json.loads(next(r for r in service.requests if r.url.path == "/ask").content)
    assert sent["thread_id"] == thread_id
    assert sent["auto_aprobar"] is False


def test_muestra_la_respuesta(service):
    app = ask(start())

    assert [m.name for m in app.chat_message] == ["user", "assistant"]
    assert "Respuesta del agente" in screen(app)
    assert not app.chat_input[0].proto.disabled


def test_entradas_desactivadas_en_espera(service):
    app = start()
    # Detiene el script a mitad de la petición para ver la pantalla en espera.
    service.on_ask = st.stop

    ask(app)

    assert app.chat_input[0].proto.disabled
    assert app.button(key="new_conversation").disabled
    assert not app.exception


def test_panel_con_plan_pendiente(service):
    app = propose(start(), service)

    assert "Propuesta de visita" in screen(app)
    assert has_button(app, "approve") and has_button(app, "reject")
    assert len(app.text_area) == 1
    assert app.chat_input[0].proto.disabled


def test_plan_aprobado_sin_repetir_respuesta(service):
    app = propose(start(), service)
    app.text_area[0].input("Perfecto")

    app.button(key="approve").click().run()

    sent = json.loads(next(r for r in service.requests if r.url.path == "/approve").content)
    assert sent["aprobado"] is True and sent["comentario"] == "Perfecto"
    assert screen(app).count("Plan aprobado.") == 1
    assert screen(app).count("Propuesta de visita") == 1
    assert not has_button(app, "approve") and len(app.text_area) == 0


def test_plan_rechazado_permite_preguntar(service):
    app = propose(start(), service)
    service.approve = (200, service.turn(""))

    app.button(key="reject").click().run()

    assert "Plan rechazado." in screen(app)
    assert not has_button(app, "reject")
    assert not app.chat_input[0].proto.disabled


def test_error_al_decidir_mantiene_botones_y_comentario(service):
    app = propose(start(), service)
    service.approve = (503, {"detail": "Repositorio no disponible"})
    app.text_area[0].input("Perfecto")

    app.button(key="approve").click().run()

    assert "Repositorio no disponible" in values(app.error)
    assert not app.button(key="approve").disabled
    assert app.text_area[0].value == "Perfecto"
    assert "Propuesta de visita" in screen(app)


def test_conversacion_nueva(service):
    app = ask(start())
    previous = app.sidebar.code[0].value

    app.button(key="new_conversation").click().run()

    assert app.sidebar.code[0].value != previous
    assert len(app.chat_message) == 0


# --- Historial ---


def message(role, content, decision=None, comment=None):
    item = {"role": role, "content": content, "created_at": "2026-11-29T10:15:00Z"}
    if role == "assistant":
        item.update(decision=decision, comentario=comment)
    return item


def test_historial_muestra_role_content_fecha(service):
    service.history = (200, [message("user", "Pregunta guardada"), message("assistant", "Guardada")])
    text = screen(ask(start()))

    assert "Usuario · 2026-11-29T10:15:00Z" in text
    assert "Asistente · 2026-11-29T10:15:00Z" in text
    assert "Pregunta guardada" in text


def test_etiquetas_y_comentario(service):
    service.history = (
        200,
        [
            message("assistant", "Uno", "aprobado", "Me gusta"),
            message("assistant", "Dos", "rechazado", ""),
            message("assistant", "Tres"),
        ],
    )
    text = screen(ask(start()))

    assert "Aprobado" in text and "Rechazado" in text
    assert "Comentario: Me gusta" in text
    assert text.count("Comentario:") == 1


def test_historial_vacio_sin_error(service):
    app = ask(start())

    assert "Esta conversación aún no tiene turnos cerrados." in screen(app)
    assert len(app.error) == 0


def test_error_del_historial_se_muestra(service):
    service.history = (503, {"detail": "Repositorio no disponible"})
    app = ask(start())

    assert "Repositorio no disponible" in values(app.error)
    assert "Respuesta del agente" in screen(app)


# --- Errores ---


def test_error_del_servicio_muestra_detail_y_sigue(service):
    service.ask = (429, {"detail": "Demasiadas peticiones"})
    app = ask(start())

    assert "Demasiadas peticiones" in values(app.error)
    assert not app.chat_input[0].proto.disabled


@pytest.mark.parametrize("target", ["missing_config_message", "Session.run"])
def test_error_inesperado_sin_traza(service, monkeypatch, target):
    def fail(*args, **kwargs):
        raise RuntimeError(f"https://servicio.example.com/ask?api_key={KEY}")

    monkeypatch.setattr(f"front.state.{target}", fail)
    app = start()
    if target == "Session.run":
        ask(app)
        assert not app.chat_input[0].proto.disabled

    assert UNEXPECTED in values(app.error)
    assert len(app.exception) == 0
    assert KEY not in screen(app)
