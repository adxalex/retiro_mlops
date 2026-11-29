"""Lógica de la sesión del front, independiente de la interfaz."""

from dataclasses import dataclass, field
from typing import Any
from uuid import uuid4

from front.config import Settings

APPROVED_MESSAGE = "Plan aprobado."
REJECTED_MESSAGE = "Plan rechazado."


def missing_config_message(settings: Settings) -> str | None:
    """Aviso con las variables que faltan, o None si están todas."""
    missing = settings.missing()
    if not missing:
        return None
    verb = "Falta" if len(missing) == 1 else "Faltan"
    return f"{verb} {' y '.join(missing)}"


def _new_thread_id() -> str:
    return uuid4().hex


@dataclass
class Session:
    thread_id: str = field(default_factory=_new_thread_id)
    chat: list[dict[str, str]] = field(default_factory=list)
    history: list[dict[str, Any]] = field(default_factory=list)
    plan_pending: bool = False
    # Petición en curso: ("ask", pregunta) o ("approve", aprobado, comentario).
    action: tuple | None = None
    error: str | None = None
    history_error: str | None = None

    @property
    def busy(self) -> bool:
        return self.action is not None

    @property
    def can_ask(self) -> bool:
        return not self.busy and not self.plan_pending

    @property
    def can_decide(self) -> bool:
        return not self.busy and self.plan_pending

    def start_ask(self, question: str) -> bool:
        if not self.can_ask:
            return False
        self.error = None
        self._add("user", question)
        self.action = ("ask", question)
        return True

    def start_decision(self, approved: bool, comment: str = "") -> bool:
        if not self.can_decide:
            return False
        self.error = None
        self.action = ("approve", approved, comment)
        return True

    def run(self, client) -> None:
        """Ejecuta la petición en curso y aplica su resultado."""
        if self.action is None:
            return
        try:
            kind, *args = self.action
            if kind == "ask":
                closed = self._run_ask(client, *args)
            else:
                closed = self._run_decision(client, *args)
            if closed:
                self._load_history(client)
        finally:
            self.action = None

    def new_conversation(self) -> bool:
        if self.busy:
            return False
        self.thread_id = _new_thread_id()
        self.chat = []
        self.history = []
        self.plan_pending = False
        self.error = None
        self.history_error = None
        return True

    def _add(self, role: str, content: str) -> None:
        self.chat.append({"role": role, "content": content})

    def _run_ask(self, client, question: str) -> bool:
        """Devuelve True si el turno queda cerrado."""
        result = client.ask(question, self.thread_id)
        if not result.ok:
            self.error = result.message
            return False
        self._add("assistant", result.data["respuesta"])
        self.plan_pending = bool(result.data["pendiente_hitl"])
        return not self.plan_pending

    def _run_decision(self, client, approved: bool, comment: str) -> bool:
        result = client.approve(self.thread_id, approved, comment)
        if not result.ok:
            self.error = result.message
            return False
        self._add("info", APPROVED_MESSAGE if approved else REJECTED_MESSAGE)
        self.plan_pending = False
        return True

    def _load_history(self, client) -> None:
        result = client.history(self.thread_id)
        if result.ok:
            self.history = result.data
            self.history_error = None
        else:
            self.history_error = result.message
