"""Lógica de la sesión del front, sin Streamlit ni red."""

import ast
from pathlib import Path

import pytest

from front import state
from front.client import Result
from front.config import Settings


def turn(answer="Respuesta del agente", pending=False):
    return Result(True, data={"respuesta": answer, "pendiente_hitl": pending})


HISTORY = [{"role": "user", "content": "Hola", "created_at": "2026-11-29T10:00:00Z"}]


class FakeClient:
    """Cliente falso: devuelve lo indicado y registra las llamadas."""

    def __init__(self, ask=None, approve=None, history=None):
        self.calls = []
        self.ask_result = ask or turn()
        self.approve_result = approve or turn()
        self.history_result = history or Result(True, data=HISTORY)

    def ask(self, pregunta, thread_id):
        self.calls.append(("ask", pregunta, thread_id))
        return self.ask_result

    def approve(self, thread_id, aprobado, comentario=""):
        self.calls.append(("approve", thread_id, aprobado, comentario))
        return self.approve_result

    def history(self, thread_id):
        self.calls.append(("history", thread_id))
        return self.history_result

    def names(self):
        return [call[0] for call in self.calls]


def contents(session):
    return [message["content"] for message in session.chat]


def pending_session():
    session = state.Session()
    session.start_ask("Organiza una visita")
    session.run(FakeClient(ask=turn("Propuesta de visita", pending=True)))
    return session


@pytest.mark.parametrize(
    "url, key, expected",
    [
        ("", "", "Faltan FRONT_API_URL y FRONT_API_KEY"),
        ("", "clave", "Falta FRONT_API_URL"),
        ("https://x.test", "", "Falta FRONT_API_KEY"),
        ("https://x.test", "clave", None),
    ],
)
def test_mensaje_de_configuracion_incompleta(url, key, expected):
    assert state.missing_config_message(Settings(url, key)) == expected


def test_sesion_nueva_crea_thread_id():
    first, second = state.Session(), state.Session()

    assert first.thread_id and len(first.thread_id) <= 64
    assert " " not in first.thread_id
    assert first.thread_id != second.thread_id
    assert first.chat == [] and first.history == []
    assert first.can_ask and not first.can_decide


def test_la_pregunta_y_la_respuesta_entran_en_el_chat():
    session = state.Session()
    client = FakeClient()

    assert session.start_ask("¿Qué hay en el Retiro?")
    assert contents(session) == ["¿Qué hay en el Retiro?"]
    session.run(client)

    assert client.calls[0] == ("ask", "¿Qué hay en el Retiro?", session.thread_id)
    assert contents(session) == ["¿Qué hay en el Retiro?", "Respuesta del agente"]
    assert [m["role"] for m in session.chat] == ["user", "assistant"]


def test_con_una_peticion_en_curso_no_se_admite_otra():
    session = state.Session()
    session.start_ask("Primera")

    assert session.busy
    assert not session.can_ask
    assert not session.start_ask("Segunda")
    assert not session.new_conversation()
    assert contents(session) == ["Primera"]


def test_no_admite_pregunta_con_plan_pendiente():
    session = pending_session()

    assert session.plan_pending and session.can_decide
    assert not session.can_ask
    assert not session.start_ask("Otra cosa")


def test_solo_se_decide_si_hay_plan_pendiente():
    session = state.Session()
    assert not session.start_decision(True)
    assert not session.busy


def test_aprobar_confirma_sin_repetir_la_respuesta():
    session = pending_session()
    client = FakeClient(approve=turn("Propuesta de visita"))

    assert session.start_decision(True, "Perfecto")
    assert not session.can_decide
    session.run(client)

    assert client.calls[0] == ("approve", session.thread_id, True, "Perfecto")
    assert contents(session)[-1] == "Plan aprobado."
    assert contents(session).count("Propuesta de visita") == 1
    assert not session.plan_pending and session.can_ask


def test_rechazar_confirma_y_permite_preguntar():
    session = pending_session()
    client = FakeClient(approve=turn(""))

    session.start_decision(False)
    session.run(client)

    assert client.calls[0] == ("approve", session.thread_id, False, "")
    assert contents(session)[-1] == "Plan rechazado."
    assert not session.plan_pending and session.can_ask


def test_recarga_historial_al_cerrar_turno():
    session = state.Session()
    client = FakeClient()

    session.start_ask("Hola")
    session.run(client)

    assert client.names() == ["ask", "history"]
    assert client.calls[-1] == ("history", session.thread_id)
    assert session.history == HISTORY


def test_no_recarga_historial_con_plan_pendiente():
    session = state.Session()
    client = FakeClient(ask=turn(pending=True))

    session.start_ask("Organiza una visita")
    session.run(client)

    assert client.names() == ["ask"]


def test_recarga_historial_tras_decidir():
    session = pending_session()
    client = FakeClient()

    session.start_decision(True)
    session.run(client)

    assert client.names() == ["approve", "history"]
    assert session.history == HISTORY


def test_error_mantiene_conversacion():
    session = state.Session()
    session.start_ask("Hola")
    session.run(FakeClient())
    client = FakeClient(ask=Result(False, message="Demasiadas peticiones"))

    session.start_ask("Otra")
    session.run(client)

    assert session.error == "Demasiadas peticiones"
    assert contents(session) == ["Hola", "Respuesta del agente", "Otra"]
    assert session.history == HISTORY
    assert client.names() == ["ask"]
    assert session.can_ask


def test_error_al_decidir_mantiene_el_plan_pendiente():
    session = pending_session()
    client = FakeClient(approve=Result(False, message="No disponible"))

    session.start_decision(True)
    session.run(client)

    assert session.error == "No disponible"
    assert session.plan_pending and session.can_decide
    assert "Plan aprobado." not in contents(session)


def test_el_error_se_borra_al_enviar_de_nuevo():
    session = state.Session()
    session.start_ask("Hola")
    session.run(FakeClient(ask=Result(False, message="Fallo")))

    session.start_ask("Otra vez")

    assert session.error is None


def test_error_del_historial_no_borra_lo_mostrado():
    session = state.Session()
    session.start_ask("Hola")
    session.run(FakeClient())

    session.start_ask("Otra")
    session.run(FakeClient(history=Result(False, message="Repositorio no disponible")))

    assert session.history == HISTORY
    assert session.history_error == "Repositorio no disponible"
    assert session.error is None


def test_un_fallo_del_cliente_no_deja_la_sesion_bloqueada():
    class BrokenClient(FakeClient):
        def ask(self, pregunta, thread_id):
            raise RuntimeError("fallo inesperado")

    session = state.Session()
    session.start_ask("Hola")
    with pytest.raises(RuntimeError):
        session.run(BrokenClient())

    assert not session.busy
    assert contents(session) == ["Hola"]


def test_conversacion_nueva():
    session = pending_session()
    session.history = list(HISTORY)
    session.error = "Fallo"
    session.history_error = "Fallo"
    previous = session.thread_id

    assert session.new_conversation()

    assert session.thread_id != previous
    assert session.chat == [] and session.history == []
    assert session.error is None and session.history_error is None
    assert not session.plan_pending and session.can_ask


def test_state_no_importa_streamlit():
    tree = ast.parse(Path(state.__file__).read_text(encoding="utf-8"))
    names = {
        alias.name
        for node in ast.walk(tree)
        if isinstance(node, (ast.Import, ast.ImportFrom))
        for alias in node.names
    } | {node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)}
    assert not any(str(name).startswith("streamlit") for name in names)
