"""Configuración del front: solo variables de entorno."""

import math
import os
from dataclasses import dataclass, field

# Supera el tiempo límite previsto para el servicio desplegado.
DEFAULT_TIMEOUT_SECONDS = 330.0
HEALTH_TIMEOUT_SECONDS = 30.0
THREAD_ID_MAX_CHARS = 64  # mismo límite que el servicio


@dataclass(frozen=True)
class Settings:
    api_url: str
    # Fuera de repr para que la clave no aparezca en trazas.
    api_key: str = field(repr=False)
    timeout: float = DEFAULT_TIMEOUT_SECONDS

    def missing(self) -> list[str]:
        """Nombres de las variables obligatorias sin valor."""
        required = {"FRONT_API_URL": self.api_url, "FRONT_API_KEY": self.api_key}
        return [name for name, value in required.items() if not value]


def _timeout(raw: str | None) -> float:
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return DEFAULT_TIMEOUT_SECONDS
    if not math.isfinite(value) or value <= 0:
        return DEFAULT_TIMEOUT_SECONDS
    return value


def load_settings() -> Settings:
    return Settings(
        api_url=os.getenv("FRONT_API_URL", "").strip().rstrip("/"),
        api_key=os.getenv("FRONT_API_KEY", "").strip(),
        timeout=_timeout(os.getenv("FRONT_TIMEOUT_SECONDS")),
    )
