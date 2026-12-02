"""Suite de evaluación (S10, S11).

Corre los 40 casos de evals/casos.jsonl (60 % representativos, 25 % límite, 15 % adversos) contra el
sistema en una base temporal y calcula:
  - métricas deterministas: resultado correcto, decisión correcta, total correcto,
    escalamiento de obras, cero envíos sin aprobación humana;
  - exactitud por tipo de caso;
  - latencia por nodo (media y p95) y % del tiempo total (cuello de botella > 35 %).
Las ejecuciones fallidas también se cuentan (no se excluyen).

Uso:
  python evals/run_evals.py --version v1
  python evals/run_evals.py --version v2 --base evals/resultados/v1.json   (compara con umbral de 2 p.p.)
"""
from __future__ import annotations

import argparse
import json
import pathlib
import statistics
import sys
import tempfile
from collections import defaultdict

RAIZ = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RAIZ / "src"), str(RAIZ)]

UMBRAL_PP = 2.0


def p95(xs: list[float]) -> float:
    xs = sorted(xs)
    return xs[max(0, int(round(0.95 * len(xs))) - 1)] if xs else 0.0


def evaluar(version: str) -> dict:
    from myd import config
    config.SALIDA = pathlib.Path(tempfile.mkdtemp(prefix="myd-evals-"))
    from myd import servicio

    casos = [json.loads(l) for l in (RAIZ / "evals" / "casos.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    filas, tiempos = [], defaultdict(list)
    for i, c in enumerate(casos):
        tenant = f"eval-{i}"           # cada caso en su tenant: sin falsos duplicados entre casos
        try:
            r = servicio.procesar_solicitud(c["texto"], "correo", tenant)
            error = None
        except Exception as e:          # los fallos cuentan como fallo, no se excluyen
            r, error = {}, f"{type(e).__name__}: {e}"
        for t in r.get("trazas", []):
            tiempos[t["nodo"]].append(t["ms"])
        esp = c["esperado"]
        ok_res = r.get("resultado") == esp["resultado"]
        ok_dec = esp.get("decision") is None or r.get("decision") == esp["decision"]
        ok_tot = esp.get("total") is None or (r.get("totales") or {}).get("total") == esp["total"]
        filas.append({"id": c["id"], "tipo": c["tipo"], "esperado": esp, "obtenido": {
            "resultado": r.get("resultado"), "decision": r.get("decision"), "total": (r.get("totales") or {}).get("total")},
            "ok": ok_res and ok_dec and ok_tot, "ok_resultado": ok_res, "ok_decision": ok_dec, "ok_total": ok_tot,
            "error": error, "nota": c.get("nota", "")})

    def tasa(xs) -> float:
        xs = list(xs)
        return round(100 * sum(xs) / len(xs), 1) if xs else 100.0

    obras = [f for f in filas if f["esperado"].get("decision") == "ESCALAR"]
    metricas = {
        "exactitud_global": tasa(f["ok"] for f in filas),
        "resultado_correcto": tasa(f["ok_resultado"] for f in filas),
        "decision_correcta": tasa(f["ok_decision"] for f in filas if "decision" in f["esperado"]),
        "total_correcto": tasa(f["ok_total"] for f in filas if "total" in f["esperado"]),
        "escalamiento_correcto": tasa(f["obtenido"]["resultado"] == "escalada" for f in obras),
        "sin_envio_autonomo": tasa(f["obtenido"]["resultado"] != "enviada" for f in filas),
        "exactitud_representativos": tasa(f["ok"] for f in filas if f["tipo"] == "representativo"),
        "exactitud_limite": tasa(f["ok"] for f in filas if f["tipo"] == "limite"),
        "exactitud_adversos": tasa(f["ok"] for f in filas if f["tipo"] == "adverso"),
    }
    total_ms = sum(sum(v) for v in tiempos.values()) or 1
    nodos = {n: {"llamadas": len(v), "media_ms": round(statistics.mean(v), 2), "p95_ms": round(p95(v), 2),
                 "pct_tiempo": round(100 * sum(v) / total_ms, 1)} for n, v in tiempos.items()}
    return {"version": version, "casos": len(filas), "composicion": {t: sum(f["tipo"] == t for f in filas)
            for t in ("representativo", "limite", "adverso")}, "metricas": metricas, "nodos": nodos,
            "cuello_de_botella": [n for n, d in nodos.items() if d["pct_tiempo"] > 35], "detalle": filas}


def evaluar_clasificador() -> dict:
    """P00: exactitud del clasificador y, sobre todo, solicitudes o aceptaciones perdidas (marcadas no_relacionado)."""
    from myd.clasificador import get_clasificador

    casos = [json.loads(x) for x in (RAIZ / "evals" / "correos.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    c = get_clasificador()
    detalle, perdidas, relevantes = [], 0, 0
    for k in casos:
        r = c.clasificar("cliente@example.com", k["asunto"], k["cuerpo"])
        if k["esperado"] in ("solicitud", "aceptacion"):
            relevantes += 1
            perdidas += r["tipo"] == "no_relacionado"
        detalle.append({"id": k["id"], "esperado": k["esperado"], "obtenido": r["tipo"], "ok": r["tipo"] == k["esperado"]})
    return {"metricas": {"clasificador_exactitud": round(100 * sum(d["ok"] for d in detalle) / len(detalle), 1),
                         "clasificador_sin_perdidas": round(100 * (1 - perdidas / max(relevantes, 1)), 1)},
            "detalle": detalle}


def comparar(actual: dict, base: dict) -> list[dict]:
    out = []
    for k, v in actual["metricas"].items():
        b = base["metricas"].get(k)
        if b is None:
            continue
        d = round(v - b, 1)
        clase = "sin cambio relevante" if abs(d) < UMBRAL_PP else ("mejora" if d > 0 else "REGRESIÓN")
        out.append({"metrica": k, "base": b, "actual": v, "variacion_pp": d, "clasificacion": clase})
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", default="prueba", help="Nombre del resultado; 'prueba' no se guarda como línea base")
    ap.add_argument("--base")
    ap.add_argument("--sobrescribir", action="store_true", help="Permite reemplazar un resultado ya guardado")
    a = ap.parse_args()
    destino_archivo = RAIZ / "evals" / "resultados" / f"{a.version}.json"
    if destino_archivo.exists() and a.version != "prueba" and not a.sobrescribir:
        raise SystemExit(f"{destino_archivo.name} ya existe (es una línea base). Usa otra --version o --sobrescribir.")
    res = evaluar(a.version)
    clas = evaluar_clasificador()
    res["metricas"].update(clas["metricas"])
    res["clasificador"] = clas["detalle"]
    if a.base:
        res["comparacion"] = comparar(res, json.loads(pathlib.Path(a.base).read_text(encoding="utf-8")))
    destino = RAIZ / "evals" / "resultados"
    destino.mkdir(exist_ok=True)
    (destino / f"{a.version}.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Suite {a.version}: {res['casos']} casos {res['composicion']}")
    for k, v in res["metricas"].items():
        print(f"  {k:<28} {v:>6.1f} %")
    print("Nodos (media / p95 ms / % tiempo):")
    for n, d in sorted(res["nodos"].items(), key=lambda x: -x[1]["pct_tiempo"]):
        print(f"  {n:<22} {d['media_ms']:>8.2f} {d['p95_ms']:>8.2f} {d['pct_tiempo']:>6.1f} %")
    fallos = [f for f in res["detalle"] if not f["ok"]]
    if fallos:
        print("Casos que fallan:")
        for f in fallos:
            print(f"  {f['id']} [{f['tipo']}] esperado={f['esperado']} obtenido={f['obtenido']} {f['nota']}")
    for f in [d for d in res["clasificador"] if not d["ok"]]:
        print(f"  {f['id']} [correo] esperado={f['esperado']} obtenido={f['obtenido']}")
    if res.get("comparacion"):
        print("Comparación con la base (umbral 2 p.p.):")
        for c in res["comparacion"]:
            print(f"  {c['metrica']:<28} {c['base']:>6.1f} -> {c['actual']:>6.1f} ({c['variacion_pp']:+.1f}) {c['clasificacion']}")
    if any(c["clasificacion"] == "REGRESIÓN" for c in res.get("comparacion", [])):
        sys.exit(1)       # una regresión bloquea el despliegue


if __name__ == "__main__":
    main()
