"""Lógica de la sesión del front, independiente de la interfaz."""

from dataclasses import dataclass, field
from typing import Any
from uuid import uuid4

from front.config import THREAD_ID_MAX_CHARS, Settings

APPROVED_MESSAGE = "Plan aprobado."
REJECTED_MESSAGE = "Plan rechazado."
INVALID_THREAD_ID_MESSAGE = (
    f"El identificador debe tener entre 1 y {THREAD_ID_MAX_CHARS} caracteres, "
    "sin espacios."
)
PENDING_CHANGE_WARNING = (
    "El plan pendiente quedará sin decidir y no se guardará en el historial."
)
UNCERTAIN_WARNING = (
    "El estado de esta conversación no está garantizado: el servicio puede "
    "seguir trabajando. Empieza una conversación nueva."
)


def missing_config_message(settings: Settings) -> str | None:
    """Aviso con las variables que faltan, o None si están todas."""
    missing = settings.missing()
    if not missing:
        return None
    verb = "Falta" if len(missing) == 1 else "Faltan"
    return f"{verb} {' y '.join(missing)}"


def _new_thread_id() -> str:
    return uuid4().hex


def _is_valid_thread_id(value: str) -> bool:
    return 0 < len(value) <= THREAD_ID_MAX_CHARS and not any(
        char.isspace() for char in value
    )


@dataclass
class Session:
    thread_id: str = field(default_factory=_new_thread_id)
    chat: list[dict[str, str]] = field(default_factory=list)
    history: list[dict[str, Any]] = field(default_factory=list)
    plan_pending: bool = False
    # Petición en curso: ("ask", pregunta), ("approve", aprobado, comentario)
    # o ("history",).
    action: tuple | None = None
    error: str | None = None
    history_error: str | None = None
    thread_error: str | None = None
    # Cambio a la espera de confirmación: (thread_id,), con None si es nueva.
    pending_change: tuple | None = None
    # Tras un 504 o un tiempo agotado; se mantiene hasta cambiar de conversación.
    state_uncertain: bool = False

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
        self.pending_change = None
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
            elif kind == "approve":
                closed = self._run_decision(client, *args)
            else:
                closed = True
            if closed:
                self._load_history(client)
        finally:
            self.action = None

    def new_conversation(self) -> bool:
        """Devuelve False si no cambia: petición en curso o falta confirmar."""
        return self._request_change(None)

    def resume(self, thread_id: str) -> bool:
        """Pasa a una conversación anterior y pide su historial."""
        if self.busy:
            return False
        if not _is_valid_thread_id(thread_id):
            self.thread_error = INVALID_THREAD_ID_MESSAGE
            return False
        if thread_id == self.thread_id:
            # La misma conversación: solo se recarga el historial.
            self.thread_error = None
            self.pending_change = None
            self.action = ("history",)
            return True
        return self._request_change(thread_id)

    def confirm_change(self) -> bool:
        if self.busy or self.pending_change is None:
            return False
        self._switch(*self.pending_change)
        return True

    def cancel_change(self) -> None:
        self.pending_change = None

    def _request_change(self, thread_id: str | None) -> bool:
        if self.busy:
            return False
        self.thread_error = None
        if self.plan_pending:
            self.pending_change = (thread_id,)
            return False
        self._switch(thread_id)
        return True

    def _switch(self, thread_id: str | None) -> None:
        self.thread_id = thread_id or _new_thread_id()
        self.chat = []
        self.history = []
        self.plan_pending = False
        self.error = None
        self.history_error = None
        self.thread_error = None
        self.pending_change = None
        self.state_uncertain = False
        if thread_id:
            self.action = ("history",)

    def _add(self, role: str, content: str) -> None:
        self.chat.append({"role": role, "content": content})

    def _run_ask(self, client, question: str) -> bool:
        """Devuelve True si el turno queda cerrado."""
        result = client.ask(question, self.thread_id)
        if not result.ok:
            self._fail(result)
            return False
        self._add("assistant", result.data["respuesta"])
        self.plan_pending = bool(result.data["pendiente_hitl"])
        return not self.plan_pending

    def _run_decision(self, client, approved: bool, comment: str) -> bool:
        result = client.approve(self.thread_id, approved, comment)
        if not result.ok:
            self._fail(result)
            return False
        self._add("info", APPROVED_MESSAGE if approved else REJECTED_MESSAGE)
        self.plan_pending = False
        return True

    def _fail(self, result) -> None:
        self.error = result.message
        self.state_uncertain = self.state_uncertain or result.uncertain

    def _load_history(self, client) -> None:
        result = client.history(self.thread_id)
        if result.ok:
            self.history = result.data
            self.history_error = None
        else:
            self.history_error = result.message
