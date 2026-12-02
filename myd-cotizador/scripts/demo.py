"""Carga datos de DEMOSTRACIÓN (ficticios) con correo y calendario simulados: útil para probar la interfaz y grabar el video.

  python scripts/demo.py            # usa la carpeta salida/ (o MYD_SALIDA)
Crea: correos de clientes (solicitudes, aceptaciones, publicidad, uno dudoso), cotizaciones en varios estados y visitas.
"""
import os
import pathlib
import sys
from datetime import date, timedelta

RAIZ = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RAIZ / "src"), str(RAIZ)]
os.environ.setdefault("MYD_CORREO", "simulado")
os.environ.setdefault("MYD_CALENDARIO", "simulado")

from myd import bandeja, config, servicio  # noqa: E402
from myd.integraciones import get_correo  # noqa: E402

if get_correo().nombre != "simulado":
    sys.exit("La demo solo corre con MYD_CORREO=simulado (no envía correos reales).")
T = config.TENANT_POR_DEFECTO
c = get_correo()
SOL = [
    ("compras1@example.com", "Cotización mantenimiento", "Agroindustrial Valle Demo S.A.C., RUC 20610000001. "
     "Necesitamos mantenimiento preventivo de 2 variadores de 45 kW."),
    ("compras4@example.com", "Urgente variador", "Azucarera Ejemplo S.A.A. RUC 20610000004. "
     "Variador con falla, no enciende, parada de planta. Correctivo urgente en Trujillo."),
    ("compras7@example.com", "Tableros", "Arrocera Chepén Ficticia S.R.L. RUC 20610000007. Mantenimiento de seis tableros eléctricos."),
    ("compras3@example.com", "Termografía", "Pesquera Costa Prueba S.A.C. RUC 20610000003. Termografía de tablero eléctrico en Chiclayo."),
    ("compras6@example.com", "Motores", "Textil Prueba S.A.C. RUC 20610000006. Megado y mantenimiento preventivo de motores eléctricos de 30 kW, son 3."),
    ("compras2@example.com", "PLC", "Molinos del Norte Ficticio S.A.C. RUC 20610000002. Diagnóstico del PLC de la línea de molienda."),
    ("nuevo@example.com", "Consulta precio", "Hola, me pasan precio del mantenimiento de un tablero eléctrico? gracias"),
    ("promo@example.com", "Black Friday herramientas", "Oferta exclusiva 50%. Darse de baja aquí."),
    ("banco@example.com", "Estado de cuenta noviembre", "Adjuntamos su estado de cuenta."),
    ("x@example.com", "Consulta", "¿Con quién puedo hablar sobre un tema de la planta?"),
]
for remitente, asunto, cuerpo in SOL:
    c.depositar(remitente, asunto, cuerpo)
res = bandeja.procesar_nuevos(T, maximo=50)
nums = [r["numero"] for r in res if r.get("resultado") == "pendiente_aprobacion"]
print("Cotizaciones por aprobar:", nums)
# Aprobar algunas, rechazar una, dejar otras pendientes
for n in nums[:3]:
    print(servicio.revisar_cotizacion(n, {"aprobado": True, "aprobador": "aprobador.demo"}, T)["mensaje"])
if len(nums) > 4:
    print(servicio.revisar_cotizacion(nums[4], {"aprobado": False, "aprobador": "aprobador.demo", "feedback": "Cliente fuera de alcance"}, T)["mensaje"])
# Dos clientes aceptan; una visita se confirma
f = date.today() + timedelta(days=6)
if f.weekday() == 6:
    f += timedelta(days=1)
for n, rem in zip(nums[:2], ["compras1@example.com", "compras4@example.com"], strict=False):
    c.depositar(rem, f"Re: Cotización {n}", f"Aceptamos la cotización {n}. OC-{n[-3:]}. Visita el {f.isoformat()}.")
bandeja.procesar_nuevos(T)
print(servicio.confirmar_agenda(nums[0], True, "coordinador.demo", T)["mensaje"])
print("Listo. Abre la interfaz y entra con un usuario de MYD_USUARIOS_INICIALES.")
