"""El front es solo un cliente HTTP: no importa el servicio ni el agente."""

import ast
import sys
from pathlib import Path

FRONT = Path(__file__).resolve().parents[1] / "front"
ALLOWED = set(sys.stdlib_module_names) | {"streamlit", "httpx", "front"}


def imported_roots(path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield alias.name.split(".")[0]
        elif isinstance(node, ast.ImportFrom) and node.level == 0:
            yield node.module.split(".")[0]


def test_front_solo_importa_lo_permitido():
    files = sorted(FRONT.rglob("*.py"))
    assert {"config.py", "client.py"} <= {path.name for path in files}

    forbidden = {
        f"{path.name}: {root}"
        for path in files
        for root in imported_roots(path)
        if root not in ALLOWED
    }
    assert forbidden == set()


def test_front_declara_sus_dependencias():
    lines = (FRONT / "requirements.txt").read_text(encoding="utf-8").split()
    assert {line.split(">=")[0] for line in lines} == {"streamlit", "httpx"}
