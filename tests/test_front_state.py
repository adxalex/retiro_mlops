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

    # Con plan pendiente hace falta confirmar.
    session.new_conversation()
    assert session.confirm_change()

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


# --- Retomar una conversación y confirmar el cambio ---


def test_retomar_thread_carga_historial():
    session = state.Session()
    session.start_ask("Hola")
    session.run(FakeClient())
    client = FakeClient()

    assert session.resume("hilo-anterior")
    assert session.thread_id == "hilo-anterior"
    assert session.chat == [] and session.history == []
    assert session.busy
    session.run(client)

    assert client.calls == [("history", "hilo-anterior")]
    assert session.history == HISTORY
    assert session.can_ask


def test_retomar_thread_desconocido_queda_como_actual():
    session = state.Session()
    client = FakeClient(history=Result(True, data=[]))

    session.resume("no-existe")
    session.run(client)
    session.start_ask("Hola")
    session.run(client)

    assert session.thread_id == "no-existe"
    assert ("ask", "Hola", "no-existe") in client.calls


def test_retomar_el_thread_actual_no_borra_el_chat_ni_el_plan():
    session = pending_session()
    chat = list(session.chat)

    assert session.resume(session.thread_id)
    session.run(FakeClient())

    assert session.chat == chat
    assert session.plan_pending and session.pending_change is None
    assert session.history == HISTORY


@pytest.mark.parametrize(
    "value", ["", "   ", "con espacio", "tab\there", " borde", "a" * 65]
)
def test_thread_id_no_valido_no_llama(value):
    session = state.Session()
    previous = session.thread_id

    assert not session.resume(value)

    assert session.thread_error == state.INVALID_THREAD_ID_MESSAGE
    assert session.thread_id == previous
    assert not session.busy


def test_thread_id_de_64_caracteres_es_valido():
    session = state.Session()
    assert session.resume("a" * 64)
    assert session.thread_error is None


def test_el_aviso_de_thread_no_valido_se_borra_al_corregirlo():
    session = state.Session()
    session.resume("con espacio")

    session.resume("correcto")

    assert session.thread_error is None


def test_con_una_peticion_en_curso_no_se_retoma():
    session = state.Session()
    session.start_ask("Primera")
    previous = session.thread_id

    assert not session.resume("otro")
    assert session.thread_id == previous


@pytest.mark.parametrize("target", [None, "hilo-anterior"])
def test_pide_confirmacion_con_plan_pendiente(target):
    session = pending_session()
    previous = session.thread_id

    changed = session.new_conversation() if target is None else session.resume(target)

    assert not changed
    assert session.pending_change is not None
    assert session.thread_id == previous and session.plan_pending
    assert not session.busy

    assert session.confirm_change()

    assert session.pending_change is None
    assert session.thread_id != previous
    assert not session.plan_pending and session.chat == []
    if target:
        assert session.thread_id == target
        session.run(FakeClient())
        assert session.history == HISTORY


def test_cancelar_mantiene_conversacion():
    session = pending_session()
    previous, chat = session.thread_id, list(session.chat)
    session.resume("hilo-anterior")

    session.cancel_change()

    assert session.pending_change is None
    assert session.thread_id == previous and session.chat == chat
    assert session.plan_pending and session.can_decide
    assert not session.confirm_change()


TIMED_OUT = Result(False, message="Tiempo agotado", uncertain=True)


def timed_out_session():
    session = state.Session()
    session.start_ask("Hola")
    session.run(FakeClient(ask=TIMED_OUT))
    return session


def test_504_y_timeout_proponen_conversacion_nueva():
    session = timed_out_session()

    assert session.state_uncertain
    assert session.error == "Tiempo agotado"
    assert contents(session) == ["Hola"]


def test_estado_incierto_tambien_al_decidir_y_mantiene_los_botones():
    session = pending_session()

    session.start_decision(True)
    session.run(FakeClient(approve=TIMED_OUT))

    assert session.state_uncertain
    assert session.plan_pending and session.can_decide


def test_un_error_normal_no_deja_el_estado_incierto():
    session = state.Session()
    session.start_ask("Hola")
    session.run(FakeClient(ask=Result(False, message="No disponible")))

    assert not session.state_uncertain


def test_el_aviso_se_mantiene_hasta_cambiar_de_conversacion():
    session = timed_out_session()
    session.start_ask("Reintento")
    session.run(FakeClient())
    assert session.state_uncertain

    session.new_conversation()

    assert not session.state_uncertain


def test_retomar_otra_conversacion_quita_el_aviso():
    session = timed_out_session()
    session.resume("hilo-anterior")
    assert not session.state_uncertain


def test_decidir_el_plan_anula_la_confirmacion_pendiente():
    session = pending_session()
    session.new_conversation()

    session.start_decision(True)

    assert session.pending_change is None
