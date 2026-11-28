"""Contrato compartido por los repositorios en memoria y SQLModel."""

import pytest
from sqlalchemy.pool import StaticPool
from sqlmodel import SQLModel, create_engine

from conftest import InMemoryTurnRepository
from src.db import TurnRepository


@pytest.fixture(params=["memory", "sqlite"], ids=["in-memory", "sqlite"])
def repository(request):
    """Construye cada implementación con un estado aislado por prueba."""
    if request.param == "memory":
        return InMemoryTurnRepository()

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    SQLModel.metadata.create_all(engine)
    repo = TurnRepository(engine)
    request.addfinalizer(engine.dispose)
    return repo


def test_save_y_list_cumplen_el_contrato(repository):
    """Ambas implementaciones guardan los campos y listan cronológicamente."""
    thread_id = "thread-contract"

    repository.save(
        thread_id,
        "Primera pregunta",
        "Primera respuesta",
        None,
        None,
    )
    repository.save(
        thread_id,
        "Segunda pregunta",
        "Segunda respuesta",
        "rechazado",
        "No cumple los criterios.",
    )

    turns = repository.list(thread_id)

    assert len(turns) == 2
    assert [turn.question for turn in turns] == [
        "Primera pregunta",
        "Segunda pregunta",
    ]
    assert [turn.answer for turn in turns] == [
        "Primera respuesta",
        "Segunda respuesta",
    ]

    first, rejected = turns
    for turn in turns:
        assert turn.thread_id == thread_id
        assert turn.created_at.tzinfo is not None
        assert turn.created_at.utcoffset() is not None
        assert turn.created_at.utcoffset().total_seconds() == 0

    assert first.decision is None
    assert first.comment is None
    assert rejected.decision == "rechazado"
    assert rejected.comment == "No cumple los criterios."


def test_list_de_un_hilo_sin_turnos_devuelve_lista_vacia(repository):
    assert repository.list("thread-sin-turnos") == []
