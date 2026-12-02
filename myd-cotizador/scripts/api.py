"""Levanta la API (y la interfaz compilada en web/dist si existe) en http://localhost:8010 (MYD_API_PUERTO)"""
import pathlib
import sys

RAIZ = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RAIZ / "src"), str(RAIZ)]

import uvicorn  # noqa: E402

if __name__ == "__main__":
    uvicorn.run("myd.api.main:app", host="127.0.0.1", port=int(__import__("os").getenv("MYD_API_PUERTO", "8010")), reload=False)
