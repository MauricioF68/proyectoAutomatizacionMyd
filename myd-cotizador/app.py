"""Panel de operación de MYD Controles Industriales · Cotizador agéntico.

Flujo: solicitud -> borrador -> aprobación humana (HITL) -> PDF -> aceptación -> confirmación -> agenda.
Ejecutar:  streamlit run app.py
"""
from __future__ import annotations

import json
import pathlib
import sys

RAIZ = pathlib.Path(__file__).parent
sys.path[:0] = [str(RAIZ / "src"), str(RAIZ)]

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from myd import config, registro, servicio  # noqa: E402
from myd.pricing import cargar_catalogo  # noqa: E402

st.set_page_config(page_title="MYD · Cotizador agéntico", page_icon="⚙️", layout="wide")
st.markdown("""<style>
.block-container{padding-top:1.6rem}
.myd-header{background:#1f3a5f;color:#fff;padding:18px 24px;border-radius:10px;margin-bottom:18px}
.myd-header h1{font-size:1.55rem;margin:0;color:#fff}.myd-header p{margin:4px 0 0;opacity:.85}
div[data-testid="stMetric"]{background:#f5f7fa;border:1px solid #e3e8ef;border-radius:10px;padding:10px 14px}
</style>""", unsafe_allow_html=True)

ESTADOS = {"borrador": "🟡 Borrador", "enviada": "🔵 Enviada", "aceptada": "🟣 Aceptada", "agendada": "🟢 Agendada",
           "rechazada": "⚪ Rechazada", "escalada": "🔴 Escalada"}

with st.sidebar:
    st.subheader("Configuración")
    tenant = st.selectbox("Sede / tenant", [config.TENANT_POR_DEFECTO, "myd-trujillo"], help="Cada sede ve solo sus datos")
    usuario = st.text_input("Usuario que aprueba", "Administrador comercial")
    st.caption(f"Modelo: `{config.MODELO}`")
    st.caption(f"LangSmith: {'activo' if __import__('os').getenv('LANGSMITH_TRACING') == 'true' else 'inactivo'}")
    st.divider()
    st.caption("Datos ficticios únicamente (invariante 7).")

st.markdown("""<div class="myd-header"><h1>MYD Controles Industriales · Cotizador agéntico</h1>
<p>Cotizaciones de mantenimiento con agentes LangGraph, cálculo determinista y aprobación humana obligatoria</p></div>""",
            unsafe_allow_html=True)

def avisar(tipo: str, texto: str) -> None:
    """Guarda un aviso y recarga el panel para que los contadores y bandejas se actualicen."""
    st.session_state["aviso"] = (tipo, texto)
    st.session_state.pop("ultimo", None)
    st.rerun()


if "aviso" in st.session_state:
    tipo, texto_aviso = st.session_state.pop("aviso")
    getattr(st, tipo)(texto_aviso)

todas = registro.listar(tenant)
cuenta = {e: sum(c["estado"] == e for c in todas) for e in ESTADOS}
k = st.columns(5)
k[0].metric("Pendientes de aprobación", cuenta["borrador"])
k[1].metric("Enviadas", cuenta["enviada"])
k[2].metric("Por agendar", cuenta["aceptada"])
k[3].metric("Agendadas", cuenta["agendada"])
k[4].metric("Escaladas", cuenta["escalada"])

t1, t2, t3, t4, t5 = st.tabs(["① Nueva solicitud", "② Bandeja de aprobación", "③ Aceptación y agenda",
                              "④ Registro y trazabilidad", "⑤ Calidad y métricas"])

with t1:
    c1, c2 = st.columns([3, 2])
    with c1:
        canal = st.radio("Canal", ["correo", "whatsapp", "web"], horizontal=True)
        ejemplo = "Hola, soy de Cliente Agro S.A.C. (RUC 20000000001). Necesito mantenimiento preventivo de un variador de 45 kW y de su tablero eléctrico."
        texto = st.text_area("Solicitud del cliente", value=ejemplo, height=140)
        if st.button("Procesar solicitud", type="primary") and texto.strip():
            with st.spinner("Extrayendo, validando y calculando..."):
                st.session_state["ultimo"] = servicio.procesar_solicitud(texto, canal, tenant)
    with c2:
        st.markdown("**Catálogo estándar (USD, sin IGV)**")
        st.dataframe(pd.DataFrame([{"Paquete": p["id"], "Precio": p["precio_lista"]} for p in cargar_catalogo()["paquetes"]]),
                     hide_index=True, width="stretch")
    r = st.session_state.get("ultimo")
    if r:
        st.divider()
        color = {"pendiente_aprobacion": "success", "datos_incompletos": "warning", "escalada": "error", "duplicado": "info"}
        getattr(st, color.get(r["resultado"], "info"))(f"**{r['resultado'].replace('_', ' ').capitalize()}** — {r.get('mensaje', '')}")
        st.caption(f"Decisión: {r.get('decision')} · {r.get('motivo')}")
        if r.get("lineas"):
            st.dataframe(pd.DataFrame([{"Paquete": l["nombre"], "Cant.": l["cantidad"], "P.U. USD": l["precio_venta"]}
                                       for l in r["lineas"]]), hide_index=True, width="stretch")
        if r.get("totales"):
            a, b, c = st.columns(3)
            a.metric("Subtotal USD", r["totales"]["subtotal"]); b.metric("IGV 18 %", r["totales"]["igv"]); c.metric("Total USD", r["totales"]["total"])
        for al in r.get("alertas", []):
            st.warning(al)
        with st.expander("Extracción y trazas"):
            st.json({"extraccion": r.get("ext"), "trazas": r.get("trazas")})

with t2:
    pend = servicio.pendientes(tenant)
    if not pend:
        st.info("No hay borradores pendientes de aprobación.")
    for c in pend:
        with st.container(border=True):
            cab = st.columns([2, 2, 1, 2])
            cab[0].markdown(f"### {c['numero']}")
            cab[1].markdown(f"**{c['empresa']}**  \nRUC {c['ruc']}")
            cab[2].metric("Total USD", c["totales"]["total"])
            nivel = "Revisión completa" if c["decision"] == "BORRADOR_REVISION" else "Revisión rápida"
            cab[3].markdown(f"**{nivel}**  \n{c['motivo']}")
            if c.get("observaciones"):
                st.warning(f"Observaciones del extractor: {c['observaciones']}")
            df = pd.DataFrame([{"id": l["id"], "Paquete": l["nombre"], "Cant.": l["cantidad"], "Precio lista": float(l["precio_lista"]),
                                "Precio venta": float(l["precio_venta"])} for l in c["lineas"]])
            editado = st.data_editor(df, key=f"ed-{c['numero']}", hide_index=True, width="stretch",
                                     disabled=["id", "Paquete", "Cant.", "Precio lista"])
            fb = st.text_input("Comentario", key=f"fb-{c['numero']}")
            b1, b2, b3 = st.columns(3)
            cambios = {row["id"]: f"{row['Precio venta']:.2f}" for _, row in editado.iterrows()
                       if abs(row["Precio venta"] - float(next(l["precio_venta"] for l in c["lineas"] if l["id"] == row["id"]))) > 0.001}
            if b1.button("✅ Aprobar y generar PDF", key=f"ap-{c['numero']}", type="primary", disabled=bool(cambios)):
                out = servicio.revisar_cotizacion(c["numero"], {"aprobado": True, "aprobador": usuario, "feedback": fb}, tenant)
                avisar("success", out["mensaje"])
            if b2.button("✏️ Aplicar ajuste de precios", key=f"aj-{c['numero']}", disabled=not cambios):
                out = servicio.revisar_cotizacion(c["numero"], {"aprobado": False, "aprobador": usuario, "feedback": fb,
                                                                "precios": cambios}, tenant)
                avisar("info", out["mensaje"])
            if b3.button("❌ Rechazar", key=f"re-{c['numero']}"):
                out = servicio.revisar_cotizacion(c["numero"], {"aprobado": False, "aprobador": usuario, "feedback": fb}, tenant)
                avisar("warning", out["mensaje"])
    enviadas = [c for c in todas if c["estado"] in ("enviada", "aceptada", "agendada") and c.get("pdf")]
    if enviadas:
        st.markdown("**Cotizaciones generadas**")
        for c in enviadas:
            ruta = pathlib.Path(c["pdf"])
            if ruta.exists():
                st.download_button(f"Descargar {c['numero']}.pdf", ruta.read_bytes(), file_name=ruta.name, key=f"dl-{c['numero']}")

with t3:
    resp = st.text_area("Respuesta del cliente", height=110,
                        placeholder="Aceptamos la cotización DT-26-198. Adjuntamos OC-0001. Fecha sugerida: 2026-12-10.")
    if st.button("Registrar aceptación", type="primary") and resp.strip():
        out = servicio.procesar_aceptacion(resp, tenant)
        avisar("success" if out["resultado"] == "pendiente_confirmacion" else "warning", out["mensaje"])
    por_agendar = [c for c in todas if c["estado"] == "aceptada"]
    for c in por_agendar:
        with st.container(border=True):
            st.markdown(f"**{c['numero']} · {c['empresa']}** — OC: {c.get('oc') or 'sin OC'}")
            vals = servicio.estado_hilo(c["agenda_thread"], "agenda")["valores"]
            fecha = st.date_input("Fecha de visita", value=pd.to_datetime(vals.get("fecha")).date(), key=f"f-{c['numero']}")
            if vals.get("nota_fecha"):
                st.caption(vals["nota_fecha"])
            x, y = st.columns(2)
            if x.button("📅 Confirmar programación", key=f"ok-{c['numero']}", type="primary"):
                avisar("success", servicio.confirmar_agenda(c["numero"], True, usuario, tenant, fecha)["mensaje"])
            if y.button("No confirmar", key=f"no-{c['numero']}"):
                avisar("warning", servicio.confirmar_agenda(c["numero"], False, usuario, tenant)["mensaje"])

with t4:
    if todas:
        st.dataframe(pd.DataFrame([{"Número": c["numero"], "Estado": ESTADOS.get(c["estado"], c["estado"]), "Empresa": c["empresa"],
                                    "Total USD": c["totales"]["total"], "Decisión": c["decision"], "Fecha": c["fecha"]}
                                   for c in todas]), hide_index=True, width="stretch")
    ev = registro.eventos(tenant, limite=100)
    st.markdown("**Bitácora de eventos (auditoría)**")
    st.dataframe(pd.DataFrame([{"Fecha": e["fecha"], "Cotización": e["numero"], "Evento": e["evento"], "Actor": e["actor"],
                                "Detalle": json.dumps(e["detalle"], ensure_ascii=False)[:120]} for e in ev]),
                 hide_index=True, width="stretch")

with t5:
    ruta = RAIZ / "evals" / "resultados"
    archivos = sorted(ruta.glob("*.json")) if ruta.exists() else []
    if not archivos:
        st.info("Corre `make evals` para generar los resultados de la suite.")
    else:
        sel = st.selectbox("Versión evaluada", [a.stem for a in archivos], index=len(archivos) - 1)
        res = json.loads((ruta / f"{sel}.json").read_text(encoding="utf-8"))
        st.caption(f"{res['casos']} casos · composición {res['composicion']}")
        m = res["metricas"]
        cols = st.columns(4)
        for i, (k_, v) in enumerate(m.items()):
            cols[i % 4].metric(k_.replace("_", " ").capitalize(), f"{v:.1f} %")
        st.markdown("**Latencia por nodo**")
        st.dataframe(pd.DataFrame([{"Nodo": n, **d} for n, d in res["nodos"].items()]), hide_index=True, width="stretch")
        fallos = [f for f in res["detalle"] if not f["ok"]]
        if fallos:
            st.markdown("**Casos que fallan**")
            st.dataframe(pd.DataFrame([{"Caso": f["id"], "Tipo": f["tipo"], "Esperado": str(f["esperado"]),
                                        "Obtenido": str(f["obtenido"]), "Nota": f["nota"]} for f in fallos]),
                         hide_index=True, width="stretch")
