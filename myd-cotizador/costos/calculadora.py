"""ROI, TCO, periodo de recuperación y VAN del cotizador (método de la sesión 13).

Uso:  python costos/calculadora.py [costos/supuestos.json]
Cada número sale de un supuesto escrito en el JSON: cambie el supuesto, no el resultado.
"""
from __future__ import annotations

import json
import pathlib
import sys


def calcular(s: dict, factor: float | None = None) -> dict:
    f = s["factor_recuperacion"] if factor is None else factor
    # Costo variable por cotización: tokens x tarifa (la inferencia domina el gasto variable)
    costo_inferencia = (s["tokens_entrada_por_cotizacion"] * s["precio_millon_tokens_entrada_usd"]
                        + s["tokens_salida_por_cotizacion"] * s["precio_millon_tokens_salida_usd"]) / 1e6
    n_anual = s["cotizaciones_mes"] * 12
    nube_anual = s["nube_fija_mes_usd"] * 12 + costo_inferencia * n_anual
    implementacion = s["implementacion_horas"] * s["costo_hora_usd"]
    operacion_anual = s["operacion_horas_mes"] * 12 * s["costo_hora_usd"] + s["soporte_y_finops_anual_usd"]
    tco = implementacion + (nube_anual + operacion_anual) * s["anios"]
    horas_liberadas = n_anual * (s["minutos_manual_por_cotizacion"] - s["minutos_con_agentes_por_cotizacion"]) / 60
    horas_retrabajo = s["retrabajos_mes"] * 12 * s["horas_por_retrabajo"]
    bruto = (horas_liberadas + horas_retrabajo) * s["costo_hora_usd"]
    neto = bruto * f
    costo_anio1 = implementacion + nube_anual + operacion_anual
    costo_regimen = nube_anual + operacion_anual
    flujo_anual = neto - costo_regimen
    payback = implementacion / (flujo_anual / 12) if flujo_anual > 0 else float("inf")
    van = -implementacion + sum(flujo_anual / (1 + s["tasa_descuento"]) ** n for n in range(1, s["anios"] + 1))
    return {"factor_recuperacion": f, "costo_por_cotizacion_inferencia_usd": round(costo_inferencia, 5),
            "nube_anual_usd": round(nube_anual, 2), "implementacion_usd": round(implementacion, 2),
            "operacion_anual_usd": round(operacion_anual, 2), "tco_usd": round(tco, 2),
            "horas_liberadas_anio": round(horas_liberadas + horas_retrabajo, 1), "beneficio_bruto_anual_usd": round(bruto, 2),
            "beneficio_neto_anual_usd": round(neto, 2),
            "roi_anio1_pct": round(100 * (neto - costo_anio1) / costo_anio1, 1),
            "roi_regimen_pct": round(100 * (neto - costo_regimen) / costo_regimen, 1),
            "recuperacion_meses": round(payback, 1), "van_usd": round(van, 2)}


def main() -> None:
    ruta = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else pathlib.Path(__file__).with_name("supuestos.json"))
    s = json.loads(ruta.read_text(encoding="utf-8"))
    base = calcular(s)
    print(f"TCO a {s['anios']} años: USD {base['tco_usd']:,.2f}")
    for k, v in base.items():
        print(f"  {k:<38} {v}")
    print("\nSensibilidad sobre el factor de recuperación:")
    print(f"  {'escenario':<13}{'factor':>7}{'beneficio neto':>16}{'ROI año 1':>11}{'ROI régimen':>13}{'recupera (meses)':>18}{'VAN USD':>11}")
    for nombre, f in (("conservador", 0.30), ("base", 0.50), ("optimista", 0.65)):
        r = calcular(s, f)
        print(f"  {nombre:<13}{f:>7.0%}{r['beneficio_neto_anual_usd']:>16,.2f}{r['roi_anio1_pct']:>10.1f}%"
              f"{r['roi_regimen_pct']:>12.1f}%{r['recuperacion_meses']:>18}{r['van_usd']:>11,.2f}")


if __name__ == "__main__":
    main()
