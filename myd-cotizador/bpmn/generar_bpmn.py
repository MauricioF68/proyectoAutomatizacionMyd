"""Genera P01-P03 en BPMN 2.0 con diagrama (abre en bpmn.io). Carril superior: humano. Inferior: agente."""
from pathlib import Path
from xml.sax.saxutils import quoteattr as q

H, A = "humano", "agente"
# (id, tipo, nombre, carril, columna)
PROC = {
 "P00_bandeja": ("P00 · Bandeja de correo con clasificación (To-Be, iteración 3)", [
   ("s", "start", "Correo llega a Gmail (aviso Pub/Sub)", A, 0),
   ("t1", "service", "Leer correo nuevo (una vez por Message-ID)", A, 1),
   ("t2", "business", "Clasificar correo (modelo + reglas, umbral 0.70)", A, 2),
   ("g1", "xor", "¿Tipo de correo?", A, 3),
   ("e1", "end", "Solicitud: pasa a P01", A, 4),
   ("e2", "end", "Aceptación: pasa a P03", A, 5),
   ("t3", "user", "Revisar correo dudoso", H, 4),
   ("e3", "end", "Reclasificado por una persona", H, 5),
   ("t4", "service", "Etiquetar MYD/No relacionado (sin borrar)", A, 6),
   ("e4", "end", "Registrado sin acción", A, 7)],
  [("s","t1"),("t1","t2"),("t2","g1"),("g1","e1","Solicitud"),("g1","e2","Aceptación"),("g1","t3","Dudoso"),("t3","e3"),
   ("g1","t4","No relacionado"),("t4","e4")]),
 "P01_recepcion": ("P01 · Recepción de solicitud (To-Be)", [
   ("s", "start", "Solicitud recibida (correo/WhatsApp)", A, 0),
   ("t1", "service", "Extraer empresa, RUC, equipo y servicio", A, 1),
   ("g1", "xor", "¿Datos completos?", A, 2),
   ("t2", "send", "Pedir datos faltantes al cliente", A, 3),
   ("e1", "end", "Esperando datos", A, 4),
   ("g2", "xor", "¿Es obra o metrado?", A, 3),
   ("t3", "user", "Revisar y cotizar manualmente", H, 4),
   ("e2", "end", "Escalada al administrador", H, 5),
   ("t4", "service", "Buscar duplicado en el registro", A, 4),
   ("e3", "end", "Pasa a P02", A, 5)],
  [("s","t1"),("t1","g1"),("g1","t2","No"),("t2","e1"),("g1","g2","Sí"),("g2","t3","Sí"),("t3","e2"),("g2","t4","No"),("t4","e3")]),
 "P02_cotizacion": ("P02 · Cotización con aprobación humana (To-Be)", [
   ("s", "start", "Solicitud válida de P01", A, 0),
   ("t1", "business", "Buscar paquete en catálogo", A, 1),
   ("t2", "service", "Calcular USD + IGV 18% (código)", A, 2),
   ("t3", "business", "Validar precio de venta vs lista", A, 3),
   ("g1", "xor", "¿Alerta o monto alto?", A, 4),
   ("t4", "user", "Revisar y aprobar borrador (HITL)", H, 5),
   ("g2", "xor", "¿Aprobada?", H, 6),
   ("t5", "service", "Generar PDF con plantilla única", A, 7),
   ("t6", "send", "Enviar cotización al cliente", A, 8),
   ("e1", "end", "Cotización enviada", A, 9),
   ("e2", "end", "Borrador devuelto", H, 7)],
  [("s","t1"),("t1","t2"),("t2","t3"),("t3","g1"),("g1","t4","Sí"),("t4","g2"),("g2","t5","Sí"),("g2","e2","No"),("g1","t5","No"),("t5","t6"),("t6","e1")]),
 "P03_aceptacion": ("P03 · Aceptación y agenda (To-Be)", [
   ("s", "start", "Respuesta del cliente", A, 0),
   ("t1", "service", "Ligar con cotización (DT-26-###)", A, 1),
   ("g1", "xor", "¿Cotización enviada y vigente?", A, 2),
   ("t2", "user", "Revisar caso manualmente", H, 3),
   ("e1", "end", "Caso escalado", H, 4),
   ("t3", "service", "Registrar OC y marcar aprobada", A, 3),
   ("t4", "service", "Agendar mantenimiento (.ics)", A, 4),
   ("t5", "send", "Confirmar fecha al cliente", A, 5),
   ("e2", "end", "Mantenimiento agendado", A, 6)],
  [("s","t1"),("t1","g1"),("g1","t2","No"),("t2","e1"),("g1","t3","Sí"),("t3","t4"),("t4","t5"),("t5","e2")]),
}
TAG = {"start": "startEvent", "end": "endEvent", "xor": "exclusiveGateway", "service": "serviceTask", "user": "userTask", "send": "sendTask", "business": "businessRuleTask"}
W, HGT, X0, LANE_H = 110, 70, 190, 220


def pos(n):
    _, t, _, lane, col = n
    cy = (LANE_H // 2 if lane == H else LANE_H + LANE_H // 2) + 20
    w, h = (36, 36) if t in ("start", "end") else (50, 50) if t == "xor" else (W, HGT)
    return X0 + col * 150 + (W - w) // 2, cy - h // 2, w, h


def build(fid, titulo, nodes, flows):
    byid = {n[0]: n for n in nodes}
    p = f"{fid}"
    x = ['<?xml version="1.0" encoding="UTF-8"?>',
         '<bpmn:definitions xmlns:bpmn="http://www.omg.org/spec/BPMN/20100524/MODEL" xmlns:bpmndi="http://www.omg.org/spec/BPMN/20100524/DI" '
         'xmlns:dc="http://www.omg.org/spec/DD/20100524/DC" xmlns:di="http://www.omg.org/spec/DD/20100524/DI" id="Defs_%s" targetNamespace="http://myd/bpmn">' % p,
         f'<bpmn:collaboration id="Col_{p}"><bpmn:participant id="Part_{p}" name={q(titulo)} processRef="Proc_{p}"/></bpmn:collaboration>',
         f'<bpmn:process id="Proc_{p}" isExecutable="false">', '<bpmn:laneSet id="Lanes">']
    for lane, nm in ((H, "Humano: administrador / cliente"), (A, "Automatización: agentes MyD")):
        x.append(f'<bpmn:lane id="Lane_{lane}" name={q(nm)}>' + "".join(f"<bpmn:flowNodeRef>{n[0]}</bpmn:flowNodeRef>" for n in nodes if n[3] == lane) + "</bpmn:lane>")
    x.append("</bpmn:laneSet>")
    inc = {n[0]: [] for n in nodes}; out = {n[0]: [] for n in nodes}
    for i, f in enumerate(flows):
        out[f[0]].append(f"F{i}"); inc[f[1]].append(f"F{i}")
    for n in nodes:
        x.append(f'<bpmn:{TAG[n[1]]} id="{n[0]}" name={q(n[2])}>' + "".join(f"<bpmn:incoming>{i}</bpmn:incoming>" for i in inc[n[0]]) + "".join(f"<bpmn:outgoing>{o}</bpmn:outgoing>" for o in out[n[0]]) + f"</bpmn:{TAG[n[1]]}>")
    for i, f in enumerate(flows):
        nm = f' name={q(f[2])}' if len(f) > 2 else ""
        x.append(f'<bpmn:sequenceFlow id="F{i}" sourceRef="{f[0]}" targetRef="{f[1]}"{nm}/>')
    x.append("</bpmn:process>")
    ancho = X0 + (max(n[4] for n in nodes) + 1) * 150 + 40
    x += [f'<bpmndi:BPMNDiagram id="D"><bpmndi:BPMNPlane id="Pl" bpmnElement="Col_{p}">',
          f'<bpmndi:BPMNShape id="S_part" bpmnElement="Part_{p}" isHorizontal="true"><dc:Bounds x="20" y="20" width="{ancho}" height="{LANE_H*2+40}"/></bpmndi:BPMNShape>']
    for k, lane in enumerate((H, A)):
        x.append(f'<bpmndi:BPMNShape id="S_{lane}" bpmnElement="Lane_{lane}" isHorizontal="true"><dc:Bounds x="50" y="{40+k*LANE_H}" width="{ancho-30}" height="{LANE_H}"/></bpmndi:BPMNShape>')
    for n in nodes:
        px, py, w, h = pos(n)
        x.append(f'<bpmndi:BPMNShape id="S_{n[0]}" bpmnElement="{n[0]}"><dc:Bounds x="{px}" y="{py}" width="{w}" height="{h}"/></bpmndi:BPMNShape>')
    for i, f in enumerate(flows):
        sx, sy, sw, sh = pos(byid[f[0]]); tx, ty, tw, th = pos(byid[f[1]])
        a, b = (sx + sw, sy + sh // 2), (tx, ty + th // 2)
        pts = [a, b] if a[1] == b[1] else [a, ((a[0] + b[0]) // 2, a[1]), ((a[0] + b[0]) // 2, b[1]), b]
        wp = "".join(f'<di:waypoint x="{px}" y="{py}"/>' for px, py in pts)
        x.append(f'<bpmndi:BPMNEdge id="E{i}" bpmnElement="F{i}">{wp}</bpmndi:BPMNEdge>')
    x.append("</bpmndi:BPMNPlane></bpmndi:BPMNDiagram></bpmn:definitions>")
    return "\n".join(x)


if __name__ == "__main__":
    import xml.dom.minidom as md
    for fid, (t, n, f) in PROC.items():
        s = build(fid, t, n, f); md.parseString(s)
        (Path(__file__).parent / f"{fid}.bpmn").write_text(s, encoding="utf-8"); print("OK", fid, len(n), "nodos", len(f), "flujos")
