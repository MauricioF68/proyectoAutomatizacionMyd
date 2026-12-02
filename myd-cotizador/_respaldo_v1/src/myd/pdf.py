"""Plantilla ÚNICA de cotización (corrige formato, moneda, validez y numeración inconsistentes)."""
from pathlib import Path
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet


def generar_pdf(num: str, cot: dict, cond: dict, destino: Path) -> Path:
    st = getSampleStyleSheet()
    destino.parent.mkdir(exist_ok=True)
    doc = SimpleDocTemplate(str(destino), pagesize=A4, leftMargin=40, rightMargin=40, topMargin=40, bottomMargin=40)
    e = [Paragraph(f"<b>{cond['empresa']}</b>", st["Title"]), Paragraph(f"{cond['direccion']} · RUC {cond['ruc']}", st["Normal"]),
         Spacer(1, 14), Paragraph(f"<b>COTIZACIÓN N° {num}</b>", st["Heading2"]),
         Paragraph(f"Señores: {cot['empresa']} · RUC {cot['ruc']}<br/>Fecha: {cot['fecha']}", st["Normal"]), Spacer(1, 10)]
    filas = [["ITEM", "DESCRIPCIÓN", "CANT.", "P.U. (USD)", "P.V. (USD)"]]
    for i, l in enumerate(cot["lineas"], 1):
        inc = "<br/>".join("• " + x for x in l["incluye"])
        filas.append([str(i), Paragraph(f"<b>{l['nombre']}</b><br/>{inc}", st["BodyText"]), l["cantidad"],
                      f"{l['precio_lista']:,.2f}", f"{l['precio_venta']:,.2f}"])
    t = cot["totales"]
    filas += [["", "", "", "SUB TOTAL", f"{t['subtotal']:,.2f}"], ["", "", "", "IGV 18%", f"{t['igv']:,.2f}"], ["", "", "", "TOTAL USD", f"{t['total']:,.2f}"]]
    tabla = Table(filas, colWidths=[35, 270, 40, 70, 70])
    tabla.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1f3a5f")), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                               ("GRID", (0, 0), (-1, -4), 0.5, colors.grey), ("VALIGN", (0, 0), (-1, -1), "TOP"), ("FONTNAME", (3, -3), (-1, -1), "Helvetica-Bold")]))
    e += [tabla, Spacer(1, 14), Paragraph("<b>CONDICIONES COMERCIALES</b>", st["Heading3"]),
          Paragraph(f"Forma de pago: {cond['forma_pago']}<br/>Validez de oferta: {cond['validez_dias']} días<br/>"
                    f"Lugar de entrega: {cond['lugar']}<br/>Garantía: {cond['garantia']}<br/>Valores expresados en dólares americanos.", st["Normal"]),
          Spacer(1, 20), Paragraph(cond["firmante"], st["Normal"])]
    doc.build(e)
    return destino
