"""Configuración del front: solo variables de entorno."""

import pytest

from front import config as front_config

NAMES = ("FRONT_API_URL", "FRONT_API_KEY", "FRONT_TIMEOUT_SECONDS")


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    for name in NAMES:
        monkeypatch.delenv(name, raising=False)


def test_lee_el_entorno(monkeypatch):
    monkeypatch.setenv("FRONT_API_URL", " https://servicio.example.com/ ")
    monkeypatch.setenv("FRONT_API_KEY", " clave-secreta ")
    monkeypatch.setenv("FRONT_TIMEOUT_SECONDS", "12.5")

    settings = front_config.load_settings()

    assert settings.api_url == "https://servicio.example.com"
    assert settings.api_key == "clave-secreta"
    assert settings.timeout == 12.5
    assert settings.missing() == []


def test_indica_que_variables_faltan(monkeypatch):
    assert front_config.load_settings().missing() == [
        "FRONT_API_URL",
        "FRONT_API_KEY",
    ]
    monkeypatch.setenv("FRONT_API_URL", "https://servicio.example.com")
    assert front_config.load_settings().missing() == ["FRONT_API_KEY"]


def test_timeout_por_defecto_330():
    assert front_config.load_settings().timeout == 330


@pytest.mark.parametrize("value", ["", "abc", "0", "-5", "nan", "inf"])
def test_timeout_no_valido_usa_330(monkeypatch, value):
    monkeypatch.setenv("FRONT_TIMEOUT_SECONDS", value)
    assert front_config.load_settings().timeout == 330


def test_la_clave_no_sale_al_representar_los_ajustes(monkeypatch):
    monkeypatch.setenv("FRONT_API_KEY", "clave-secreta")
    assert "clave-secreta" not in repr(front_config.load_settings())
