
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import create_engine

import config
import src.db as db
from src.db import TurnRepository


class IntegrationFakeAgent:
    """Agente falso que genera un plan pendiente de aprobación."""

    def procesar_turno(self, texto, thread_id, imagen=None):
        return {
            "thread_id": thread_id,
            "respuesta": "Plan preparado para el Retiro",
            "plan": [{"accion": "visitar", "lugar": "Palacio de Cristal"}],
            "pendiente_aprobacion": True,
            "done": False,
            "traza": [],
            "error": None,
        }

    def aprobar_plan(self, thread_id, aprobado, comentario=""):
        return {
            "thread_id": thread_id,
            "respuesta": "Plan aprobado",
            "plan": [{"accion": "visitar", "lugar": "Palacio de Cristal"}],
            "pendiente_aprobacion": False,
            "done": True,
            "traza": [],
            "error": None,
        }


def test_api_usa_repositorio_real_y_persiste_historial(
    monkeypatch,
):
    # Configuración aislada para la prueba.
    monkeypatch.setattr(config, "API_KEY", "test-key")
    monkeypatch.setattr(
        config,
        "DATABASE_URL",
        "sqlite://",
    )

    # Un único motor compartido por las dos aplicaciones.
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    # La fábrica real se sustituye por otra que crea repositorios
    # reales conectados al mismo motor.
    monkeypatch.setattr(
        db,
        "make_repository",
        lambda url=None: TurnRepository(engine),
    )

    from api import create_app

    agent = IntegrationFakeAgent()
    thread_id = "hilo-integracion-m16"

    # Primera aplicación: no se pasa repo.
    app1 = create_app(agent=agent)

    assert isinstance(app1.state.repo, TurnRepository)

    with TestClient(app1) as client:
        response_ask = client.post(
            "/ask",
            params={"api_key": "test-key"},
            json={
                "pregunta": "Organiza una visita al Retiro",
                "thread_id": thread_id,
                "auto_aprobar": False,
            },
        )

        assert response_ask.status_code == 200
        assert response_ask.json()["pendiente_hitl"] is True

        response_approve = client.post(
            "/approve",
            params={"api_key": "test-key"},
            json={
                "thread_id": thread_id,
                "aprobado": True,
                "comentario": "Aprobado para la visita",
            },
        )

        assert response_approve.status_code == 200

        response_messages = client.get(
            f"/threads/{thread_id}/messages",
            params={"api_key": "test-key"},
        )

        assert response_messages.status_code == 200

        messages = response_messages.json()
        assert len(messages) == 2
        assert messages[0]["role"] == "user"
        assert messages[1]["role"] == "assistant"

    # Segunda aplicación: tampoco se pasa repo.
    app2 = create_app(agent=agent)

    assert isinstance(app2.state.repo, TurnRepository)

    with TestClient(app2) as client:
        response_messages_2 = client.get(
            f"/threads/{thread_id}/messages",
            params={"api_key": "test-key"},
        )

        assert response_messages_2.status_code == 200

        messages_2 = response_messages_2.json()
        assert len(messages_2) == 2
        assert messages_2 == messages

    engine.dispose()
