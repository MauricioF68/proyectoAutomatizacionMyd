"""Hook PostToolUse: corre ruff sobre cada .py editado y devuelve los errores al asistente."""
import json
import subprocess
import sys

datos = json.load(sys.stdin)
ruta = str(datos.get("tool_input", {}).get("file_path", ""))
if ruta.endswith(".py"):
    r = subprocess.run([sys.executable, "-m", "ruff", "check", ruta], capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stdout or r.stderr, file=sys.stderr)
        sys.exit(2)
