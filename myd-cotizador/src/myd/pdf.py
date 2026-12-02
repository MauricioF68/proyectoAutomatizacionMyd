"""Plantilla ÚNICA de cotización (invariante 6): USD, IGV 18 %, validez y pago de condiciones.json,
numeración DT-26-### y paginación "Pág. X de Y" correcta (corrige los errores de la línea base)."""
from __future__ import annotations

from decimal import Decimal
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

AZUL = colors.HexColor("#1f3a5f")


class _CanvasNumerado(canvas.Canvas):
    """Dibuja 'Pág. X de Y' cuando ya se conoce el total de páginas."""

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self._paginas: list[dict] = []

    def showPage(self):
        self._paginas.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total = len(self._paginas)
        for p in self._paginas:
            self.__dict__.update(p)
            self.setFont("Helvetica", 8)
            self.setFillColor(colors.grey)
            self.drawRightString(A4[0] - 40, 25, f"Pág. {self._pageNumber:02d} de {total:02d}")
            self.drawString(40, 25, "MYD Controles Industriales S.R.L. · Documento generado por el cotizador agéntico")
            super().showPage()
        super().save()


def _m(v) -> str:
    return f"{Decimal(str(v)):,.2f}"


def generar_pdf(num: str, cot: dict, cond: dict, destino: Path) -> Path:
    st = getSampleStyleSheet()
    destino.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(str(destino), pagesize=A4, leftMargin=40, rightMargin=40, topMargin=40, bottomMargin=50,
                            title=f"Cotización {num}", author=cond["empresa"])
    e = [Paragraph(f"<b>{cond['empresa']}</b>", st["Title"]),
         Paragraph(f"{cond['direccion']} · RUC {cond['ruc']}", st["Normal"]), Spacer(1, 14),
         Paragraph(f"<b>COTIZACIÓN N° {num}</b>", st["Heading2"]),
         Paragraph(f"Señores: {cot['empresa']} · RUC {cot['ruc']}<br/>Fecha: {cot['fecha']}", st["Normal"]), Spacer(1, 10)]
    filas = [["ITEM", "DESCRIPCIÓN", "CANT.", "P.U. (USD)", "P.V. (USD)"]]
    for i, l in enumerate(cot["lineas"], 1):
        inc = "<br/>".join("• " + x for x in l["incluye"])
        importe = Decimal(str(l["precio_venta"])) * int(l["cantidad"])
        filas.append([str(i), Paragraph(f"<b>{l['nombre']}</b><br/>{inc}", st["BodyText"]), str(l["cantidad"]),
                      _m(l["precio_venta"]), _m(importe)])
    t = cot["totales"]
    filas += [["", "", "", "SUB TOTAL", _m(t["subtotal"])], ["", "", "", "IGV 18%", _m(t["igv"])],
              ["", "", "", "TOTAL USD", _m(t["total"])]]
    tabla = Table(filas, colWidths=[35, 270, 40, 70, 70], repeatRows=1)
    tabla.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), AZUL), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                               ("GRID", (0, 0), (-1, -4), 0.5, colors.grey), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                               ("ALIGN", (2, 1), (-1, -1), "RIGHT"), ("FONTNAME", (3, -3), (-1, -1), "Helvetica-Bold"),
                               ("LINEABOVE", (3, -1), (-1, -1), 1, AZUL)]))
    e += [tabla, Spacer(1, 14), Paragraph("<b>CONDICIONES COMERCIALES</b>", st["Heading3"]),
          Paragraph(f"Forma de pago: {cond['forma_pago']}<br/>Validez de oferta: {cond['validez_dias']} días<br/>"
                    f"Lugar de entrega: {cond['lugar']}<br/>Garantía: {cond['garantia']}<br/>"
                    "Valores expresados en dólares americanos.", st["Normal"]),
          Spacer(1, 20), Paragraph(cond["firmante"], st["Normal"])]
    doc.build(e, canvasmaker=_CanvasNumerado)
    return destino
