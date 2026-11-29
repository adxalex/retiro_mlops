"""Interfaz Streamlit del agente: solo habla con el servicio por HTTP."""

import sys
from pathlib import Path

# El paquete front se importa desde la raíz, sin usar el config.py del servicio.
ROOT = str(Path(__file__).resolve().parents[1])
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import streamlit as st

from front import client, config, state

DECISION_LABELS = {"aprobado": "Aprobado", "rechazado": "Rechazado"}
ROLE_LABELS = {"user": "Usuario", "assistant": "Asistente"}
HEALTH_POLL_SECONDS = 1.0


def comment_key(session: state.Session) -> str:
    # Cambia tras cada decisión o conversación y se conserva tras un error.
    return f"comment_{session.thread_id}_{len(session.chat)}"


def on_ask() -> None:
    st.session_state.session.start_ask(st.session_state.question)


def on_comment(key: str) -> None:
    st.session_state.drafts[key] = st.session_state[key]


def on_decision(approved: bool) -> None:
    session = st.session_state.session
    key = comment_key(session)
    session.start_decision(approved, st.session_state.drafts.get(key, ""))


def on_new_conversation() -> None:
    st.session_state.session.new_conversation()


def on_resume() -> None:
    st.session_state.session.resume(st.session_state.resume_id)


def on_confirm_change() -> None:
    st.session_state.session.confirm_change()


def on_cancel_change() -> None:
    st.session_state.session.cancel_change()


def on_retry_health(api) -> None:
    st.session_state.health = client.start_health_check(api)


def show_health(api, polling: bool) -> None:
    future = st.session_state.health
    if not future.done():
        st.caption("Comprobando el servicio…")
        return
    if polling:
        # Redibuja la app para dejar de sondear.
        st.rerun()
    result = future.result()
    if not result.ok:
        st.error(result.message)
        st.button(
            "Reintentar",
            key="retry_health",
            on_click=on_retry_health,
            args=(api,),
            disabled=st.session_state.session.busy,
        )
        return
    st.success("Servicio activo")
    db = "ok" if result.data["db"] == "ok" else "error"
    st.caption(f"Base de datos: {db}")


def show_service_status(api) -> None:
    # Sin sondeo durante una petición, para no interrumpirla.
    polling = not st.session_state.health.done() and not st.session_state.session.busy

    @st.fragment(run_every=HEALTH_POLL_SECONDS if polling else None)
    def service_status():
        show_health(api, polling and st.session_state.health.done())

    service_status()


def show_conversation_controls(session: state.Session) -> None:
    st.caption("Identificador (thread_id)")
    st.code(session.thread_id, language=None)
    st.button(
        "Conversación nueva", key="new_conversation",
        on_click=on_new_conversation, disabled=session.busy,
    )
    st.text_input(
        "Retomar una conversación (thread_id)", key="resume_id",
        disabled=session.busy,
    )
    st.button("Retomar", key="resume", on_click=on_resume, disabled=session.busy)
    if session.thread_error:
        st.warning(session.thread_error)
    if session.pending_change:
        st.warning(state.PENDING_CHANGE_WARNING)
        st.button(
            "Cambiar de todos modos", key="confirm_change",
            on_click=on_confirm_change, disabled=session.busy,
        )
        st.button(
            "Cancelar", key="cancel_change",
            on_click=on_cancel_change, disabled=session.busy,
        )


def show_history(session: state.Session) -> None:
    st.subheader("Historial")
    if session.history_error:
        st.error(session.history_error)
    if not session.history:
        if not session.history_error:
            st.caption("Esta conversación aún no tiene turnos cerrados.")
        return
    for item in session.history:
        role = ROLE_LABELS.get(item.get("role"), item.get("role"))
        st.caption(f"{role} · {item.get('created_at')}")
        st.markdown(item.get("content") or "")
        label = DECISION_LABELS.get(item.get("decision"))
        if label:
            st.markdown(f"**{label}**")
        if item.get("comentario"):
            st.markdown(f"Comentario: {item['comentario']}")


def show_chat(session: state.Session) -> None:
    for message in session.chat:
        if message["role"] == "info":
            st.info(message["content"])
        else:
            with st.chat_message(message["role"]):
                st.markdown(message["content"])
    if session.error:
        st.error(session.error)
    if session.state_uncertain:
        st.warning(state.UNCERTAIN_WARNING)
        st.button(
            "Empezar conversación nueva", key="new_after_timeout",
            on_click=on_new_conversation, disabled=session.busy,
        )


def show_decision_panel(session: state.Session) -> None:
    if not session.plan_pending:
        return
    st.subheader("Decide sobre la propuesta")
    key = comment_key(session)
    # Streamlit descarta el valor al desactivar el campo: se repone el borrador.
    st.session_state[key] = st.session_state.drafts.get(key, "")
    st.text_area(
        "Comentario (opcional)", key=key, disabled=session.busy,
        on_change=on_comment, args=(key,),
    )
    approve, reject = st.columns(2)
    approve.button(
        "Aprobar", key="approve", on_click=on_decision, args=(True,),
        disabled=session.busy,
    )
    reject.button(
        "Rechazar", key="reject", on_click=on_decision, args=(False,),
        disabled=session.busy,
    )


def render() -> None:
    st.title("Asistente del Parque del Retiro")

    settings = config.load_settings()
    problem = state.missing_config_message(settings)
    if problem:
        st.error(problem)
        st.stop()

    api = client.build_client(settings)
    if "session" not in st.session_state:
        st.session_state.session = state.Session()
        st.session_state.health = client.start_health_check(api)
        st.session_state.drafts = {}
    session = st.session_state.session

    with st.sidebar:
        st.subheader("Estado del servicio")
        show_service_status(api)
        st.subheader("Conversación")
        show_conversation_controls(session)
        show_history(session)

    show_chat(session)
    show_decision_panel(session)
    st.chat_input(
        "Escribe tu pregunta",
        key="question",
        on_submit=on_ask,
        disabled=not session.can_ask,
    )

    # La petición va al final, con la pantalla ya dibujada y desactivada.
    if session.busy:
        try:
            with st.spinner("Esperando la respuesta del servicio…"):
                session.run(api)
        except Exception:
            # Sin petición en curso para no repetirla en cada redibujado.
            session.action = None
            session.error = client.UNEXPECTED_MESSAGE
        st.rerun()


# Las excepciones pueden incluir la URL con la clave: nunca se muestra la traza.
# st.stop y st.rerun no heredan de Exception, así que no se capturan aquí.
try:
    render()
except Exception:
    st.error(client.UNEXPECTED_MESSAGE)
