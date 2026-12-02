import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))
import pytest
from myd import registro


@pytest.fixture(autouse=True)
def registro_limpio(tmp_path, monkeypatch):
    monkeypatch.setattr(registro, "RUTA", tmp_path / "registro.json")
    from myd import flujo
    monkeypatch.setattr(flujo, "SALIDA", tmp_path)
