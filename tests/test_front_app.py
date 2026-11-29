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
        "resume": "Retomar",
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
    assert app.button(key="resume").disabled
    assert app.text_input(key="resume_id").disabled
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


# --- Retomar una conversación y confirmar el cambio ---

SAVED = [{"role": "user", "content": "Pregunta antigua", "created_at": "2026-11-29T09:00:00Z"}]


def resume(app, thread_id):
    app.text_input(key="resume_id").input(thread_id)
    return app.button(key="resume").click().run()


def history_paths(service):
    return [path for path in service.paths() if path.endswith("/messages")]


def test_retomar_tras_recargar_carga_el_historial(service):
    service.history = (200, SAVED)
    # Una sesión nueva equivale a recargar la página.
    app = resume(start(), "hilo-anterior")

    assert app.sidebar.code[0].value == "hilo-anterior"
    assert history_paths(service) == ["/threads/hilo-anterior/messages"]
    assert "Pregunta antigua" in screen(app)
    assert not app.chat_input[0].proto.disabled
    assert len(app.error) == 0

    ask(app)
    sent = json.loads(next(r for r in service.requests if r.url.path == "/ask").content)
    assert sent["thread_id"] == "hilo-anterior"


def test_retomar_thread_sin_turnos_muestra_historial_vacio(service):
    app = resume(start(), "sin-turnos")

    assert app.sidebar.code[0].value == "sin-turnos"
    assert "aún no tiene turnos cerrados" in screen(app)
    assert len(app.error) == 0


@pytest.mark.parametrize("value", ["", "con espacio", "a" * 65])
def test_thread_id_no_valido_avisa_y_no_llama(service, value):
    app = start()
    previous = app.sidebar.code[0].value

    resume(app, value)

    assert values(app.warning) == [front_state.INVALID_THREAD_ID_MESSAGE]
    assert app.sidebar.code[0].value == previous
    assert history_paths(service) == []


@pytest.mark.parametrize("target", ["new", "resume"])
@pytest.mark.parametrize("answer", ["confirm_change", "cancel_change"])
def test_confirmacion_al_cambiar_con_plan_pendiente(service, target, answer):
    app = propose(start(), service)
    previous = app.sidebar.code[0].value

    if target == "new":
        app.button(key="new_conversation").click().run()
    else:
        resume(app, "hilo-anterior")

    assert front_state.PENDING_CHANGE_WARNING in values(app.warning)
    assert app.sidebar.code[0].value == previous
    assert history_paths(service) == []

    app.button(key=answer).click().run()

    assert not has_button(app, "confirm_change")
    if answer == "cancel_change":
        assert app.sidebar.code[0].value == previous
        assert has_button(app, "approve")
    else:
        assert app.sidebar.code[0].value != previous
        assert not has_button(app, "approve")
        assert len(app.chat_message) == 0
        assert len(history_paths(service)) == (target == "resume")
    assert "/approve" not in service.paths()


# --- Estado no garantizado tras un 504 o un tiempo agotado ---


def time_out():
    raise httpx.ReadTimeout("sin respuesta")


@pytest.mark.parametrize(
    "failure, message",
    [
        ("504", "Tiempo de espera agotado al procesar la consulta"),
        ("timeout", "No se pudo contactar con el servicio"),
    ],
)
def test_aviso_claro_ante_504_y_tiempo_agotado(service, failure, message):
    if failure == "504":
        service.ask = (504, {"detail": message})
    else:
        service.on_ask = time_out
    app = start()
    previous = app.sidebar.code[0].value

    ask(app)

    assert message in values(app.error)
    assert front_state.UNCERTAIN_WARNING in values(app.warning)

    app.button(key="new_after_timeout").click().run()

    assert app.sidebar.code[0].value != previous
    assert front_state.UNCERTAIN_WARNING not in values(app.warning)
    assert not has_button(app, "new_after_timeout")
    assert len(app.error) == 0


def test_504_al_decidir_avisa_y_pide_confirmacion_para_cambiar(service):
    app = propose(start(), service)
    service.approve = (504, {"detail": "Tiempo agotado"})

    app.button(key="approve").click().run()

    assert front_state.UNCERTAIN_WARNING in values(app.warning)
    assert has_button(app, "approve")

    app.button(key="new_after_timeout").click().run()

    assert front_state.PENDING_CHANGE_WARNING in values(app.warning)


def test_otro_error_no_muestra_el_aviso_de_estado(service):
    service.ask = (503, {"detail": "Repositorio no disponible"})
    app = ask(start())

    assert front_state.UNCERTAIN_WARNING not in values(app.warning)
    assert not has_button(app, "new_after_timeout")


def test_sin_plan_pendiente_no_pide_confirmacion(service):
    app = ask(start())
    app.button(key="new_conversation").click().run()
    assert not has_button(app, "confirm_change")
