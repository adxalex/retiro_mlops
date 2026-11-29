from __future__ import annotations

import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def read_project_file(relative_path: str) -> str:
    """Lee un archivo del proyecto y falla con un mensaje claro si falta."""
    path = ROOT / relative_path
    assert path.is_file(), f"No existe el archivo requerido: {relative_path}"
    return path.read_text(encoding="utf-8")


def dockerfile_instructions() -> list[str]:
    """Devuelve instrucciones Docker sin continuaciones de línea."""
    content = read_project_file("Dockerfile")
    lines: list[str] = []
    current = ""

    for raw_line in content.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.endswith("\\"):
            current += line[:-1].strip() + " "
            continue
        lines.append((current + line).strip())
        current = ""

    if current:
        lines.append(current.strip())
    return lines


def instruction(name: str) -> list[str]:
    prefix = name.upper() + " "
    return [line for line in dockerfile_instructions() if line.upper().startswith(prefix)]


def test_imagen_usa_python_310_slim():
    assert instruction("FROM") == ["FROM python:3.10-slim"]


def test_dependencias_se_instalan_desde_requirements():
    assert any(line == "COPY requirements.txt ." for line in instruction("COPY"))
    assert any(
        "pip install --no-cache-dir -r requirements.txt" in line
        for line in instruction("RUN")
    )


def test_dependencias_necesarias_para_api_y_postgres_estan_declaradas():
    requirements = read_project_file("requirements.txt").lower()
    for dependency in ("fastapi", "uvicorn", "sqlmodel", "psycopg"):
        assert re.search(rf"(?m)^\s*{re.escape(dependency)}(?:\[|[<>=!~;\s]|$)", requirements), (
            f"Falta declarar la dependencia {dependency} en requirements.txt"
        )


def test_dockerfile_copia_los_modulos_necesarios_para_importar_api():
    """api.py importa config, schemas, security y el paquete src."""
    copy_instructions = instruction("COPY")
    copied_sources = {line.split()[1] for line in copy_instructions if len(line.split()) >= 3}

    required_sources = {"config.py", "schemas.py", "security.py", "api.py", "src/", "data/"}
    missing = required_sources - copied_sources
    assert not missing, (
        "El Dockerfile no copia todos los archivos/directorios necesarios: "
        + ", ".join(sorted(missing))
    )

    for source in required_sources:
        assert (ROOT / source).exists(), f"El origen de COPY no existe: {source}"


def test_dockerfile_arranca_la_app_con_factory():
    commands = instruction("CMD")
    assert len(commands) == 1, "Debe existir exactamente una instrucción CMD"

    # El CMD del proyecto usa la forma JSON de Docker.
    raw_command = commands[0][4:].strip()
    command = json.loads(raw_command)
    command_text = " ".join(command)

    assert "uvicorn" in command_text
    assert "api:create_app" in command_text
    assert "--factory" in command_text


def test_servidor_escucha_en_todas_las_interfaces():
    command = " ".join(instruction("CMD"))
    assert "--host 0.0.0.0" in command or "--host=0.0.0.0" in command


def test_puerto_usa_variable_port_y_default_documentado():
    command = " ".join(instruction("CMD"))
    env_lines = instruction("ENV")

    assert re.search(r"\$\{PORT(?::-?[^}]+)?\}", command), (
        "Uvicorn debe tomar el puerto de la variable PORT"
    )
    assert any(re.search(r"(?:^|\s)PORT=8000(?:\s|$)", line) for line in env_lines), (
        "El puerto predeterminado del contenedor debe ser 8000, como indica README.md"
    )
    assert "EXPOSE 8000" in instruction("EXPOSE")


def test_uvicorn_usa_un_worker_y_desactiva_access_log():
    command = " ".join(instruction("CMD"))
    assert "--workers 1" in command or "--workers=1" in command
    assert "--no-access-log" in command


def test_dockerignore_excluye_entornos_secretos_y_datos_locales():
    dockerignore = read_project_file(".dockerignore")
    patterns = {line.strip() for line in dockerignore.splitlines() if line.strip()}

    for pattern in (".git", ".venv/", "venv/", "__pycache__/", "chroma/"):
        assert pattern in patterns, f".dockerignore debe excluir {pattern}"

    assert ".env" in patterns
    assert ".env.*" in patterns
    assert "!.env.example" in patterns


def test_dockerfile_no_inyecta_secretos_en_la_imagen():
    dockerfile = "\n".join(dockerfile_instructions()).lower()
    forbidden = ("api_key=", "gemini_api_key=", "database_url=")
    for value in forbidden:
        assert value not in dockerfile, f"No deben fijarse secretos en Dockerfile: {value}"


def test_readme_documenta_comandos_docker_y_variables_de_entorno():
    readme = read_project_file("README.md")
    for expected in (
        "docker build -t retiro-api .",
        "docker run",
        "DATABASE_URL",
        "API_KEY",
        "PORT",
        "Render",
    ):
        assert expected.lower() in readme.lower(), (
            f"Falta documentar en README.md: {expected}"
        )
