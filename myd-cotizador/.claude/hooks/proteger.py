"""Hook PreToolUse: bloquea la edición directa de umbrales y línea base; el agente debe proponer el diff."""
import json
import sys

datos = json.load(sys.stdin)
ruta = str(datos.get("tool_input", {}).get("file_path", "")).replace("\\", "/")
if ruta.endswith("decision/umbrales.py") or ruta.endswith("evals/resultados/v1.json"):
    print("BLOQUEADO: los umbrales y la línea base solo cambian por un diff revisado por el equipo.", file=sys.stderr)
    sys.exit(2)
