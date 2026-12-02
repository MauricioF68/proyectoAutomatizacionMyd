import pathlib
import sys

import pytest

RAIZ = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RAIZ / "src"), str(RAIZ)]

from myd import config  # noqa: E402


@pytest.fixture(autouse=True)
def salida_aislada(tmp_path, monkeypatch):
    """Cada prueba usa su propia base y su propio checkpointer (datos ficticios, invariante 7)."""
    monkeypatch.setattr(config, "SALIDA", tmp_path)
    monkeypatch.setattr(config, "MODELO", "local")
    yield tmp_path


@pytest.fixture
def cargar():
    import json
    P = RAIZ / "data" / "pruebas"
    return lambda n: json.loads((P / n).read_text(encoding="utf-8"))
