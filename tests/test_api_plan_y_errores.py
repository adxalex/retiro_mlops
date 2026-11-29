"""Plan como lista de cadenas y mensajes de error de la API."""

import threading

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

import config

KEY = "test-key"
ASK = f"/ask?api_key={KEY}"
APPROVE = f"/approve?api_key={KEY}"
PLAN = ["Entrar por la Puerta de Alcalá", "Visitar el Palacio de Cristal"]


class PlanAgent:
    """Devuelve el plan como el agente real: una lista de cadenas."""

    def procesar_turno(self, texto, thread_id, imagen=None):
        return {
            "respuesta": "Propuesta de visita",
            "plan": list(PLAN),
            "pendiente_aprobacion": True,
            "done": False,
            "error": None,
        }

    def aprobar_plan(self, thread_id, aprobado, comentario=""):
        # Al rechazar, el agente descarta respuesta y plan.
        return {
            "respuesta": "Propuesta de visita" if aprobado else "",
            "plan": list(PLAN) if aprobado else [],
            "pendiente_aprobacion": False,
            "done": aprobado,
            "error": None,
        }


@pytest.fixture
def make_client(monkeypatch, in_memory_repo):
    monkeypatch.setattr(config, "API_KEY", KEY)

    def _make(agent=None, repo=None):
        from api import create_app

        app = create_app(repo=repo or in_memory_repo, agent=agent or PlanAgent())
        return TestClient(app, raise_server_exceptions=False)

    return _make


def body(**extra):
    return {"pregunta": "Organiza una visita", "thread_id": "hilo-1", **extra}


def test_ask_sin_auto_aprobar_devuelve_plan_de_cadenas(make_client):
    response = make_client().post(ASK, json=body(auto_aprobar=False))

    assert response.status_code == 200, response.json()
    assert response.json()["plan"] == PLAN
    assert response.json()["pendiente_hitl"] is True


def test_ask_por_defecto_con_plan_de_cadenas_no_bloquea_el_hilo(make_client, in_memory_repo):
    client = make_client()

    first = client.post(ASK, json=body())
    second = client.post(ASK, json=body())

    assert first.status_code == 200, first.json()
    assert first.json()["plan"] == PLAN
    assert first.json()["done"] is True
    assert second.status_code == 200, second.json()
    assert [turn.decision for turn in in_memory_repo.turnos] == ["aprobado"] * 2


@pytest.mark.parametrize("approved", [True, False])
def test_approve_con_plan_de_cadenas_libera_el_hilo(make_client, approved):
    client = make_client()
    assert client.post(ASK, json=body(auto_aprobar=False)).status_code == 200

    decision = client.post(APPROVE, json={"thread_id": "hilo-1", "aprobado": approved})
    again = client.post(ASK, json=body(auto_aprobar=False))

    assert decision.status_code == 200, decision.json()
    assert decision.json()["plan"] == (PLAN if approved else [])
    assert again.status_code == 200, again.json()


def test_409_devuelve_el_detalle_de_la_ruta(make_client):
    client = make_client()
    client.post(ASK, json=body(auto_aprobar=False))

    pending = client.post(ASK, json=body(auto_aprobar=False))
    nothing = client.post(APPROVE, json={"thread_id": "otro", "aprobado": True})

    assert pending.status_code == 409
    assert pending.json() == {"detail": "El hilo tiene un plan pendiente de aprobación"}
    assert nothing.status_code == 409
    assert nothing.json() == {"detail": "El hilo no tiene un plan pendiente de aprobación"}


def test_504_devuelve_el_detalle_de_la_ruta(make_client, monkeypatch):
    release = threading.Event()

    class SlowAgent(PlanAgent):
        def procesar_turno(self, texto, thread_id, imagen=None):
            release.wait(5)
            return super().procesar_turno(texto, thread_id, imagen)

    monkeypatch.setattr(config, "ASK_TIMEOUT_SECONDS", 0.05)

    with make_client(agent=SlowAgent()) as client:
        response = client.post(ASK, json=body())
        release.set()

    assert response.status_code == 504
    assert response.json() == {"detail": "Tiempo de espera agotado al procesar la consulta"}


def test_503_devuelve_el_detalle_de_la_ruta(make_client, in_memory_repo_roto):
    response = make_client(repo=in_memory_repo_roto).post(ASK, json=body())

    assert response.status_code == 503
    assert response.json() == {"detail": "Repositorio no disponible"}


def test_historial_vacio_devuelve_su_detalle(make_client):
    response = make_client().get(f"/threads/sin-turnos/messages?api_key={KEY}")

    assert response.status_code == 404
    assert response.json() == {"detail": "No se encontraron mensajes para este hilo"}


@pytest.mark.parametrize(
    "status, detail, expected",
    [
        (404, None, "Recurso no encontrado"),
        (405, None, "Método no permitido"),
        (409, {"no": "es texto"}, "Error en la solicitud"),
        (418, None, "Error en la solicitud"),
    ],
)
def test_sin_detalle_de_texto_usa_el_generico_en_espanol(
    make_client, status, detail, expected
):
    client = make_client()

    def fail():
        raise HTTPException(status_code=status, detail=detail)

    client.app.add_api_route("/fallo", fail)
    response = client.get("/fallo")

    assert response.status_code == status
    assert response.json() == {"detail": expected}
