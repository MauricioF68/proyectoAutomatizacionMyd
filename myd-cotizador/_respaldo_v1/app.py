"""Panel Streamlit: solicitud -> borrador -> aprobación humana -> aceptación y agenda."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent / "src")); sys.path.insert(0, str(pathlib.Path(__file__).parent))
import streamlit as st
from myd.graph import procesar
from myd import flujo, registro

st.set_page_config(page_title="MyD · Cotizador agéntico", layout="wide")
st.title("MyD Controles Industriales · Cotizador agéntico")
t1, t2, t3 = st.tabs(["1 · Solicitud y borrador", "2 · Aprobación (HITL)", "3 · Aceptación y agenda"])

with t1:
    canal = st.selectbox("Canal", ["correo", "whatsapp"])
    texto = st.text_area("Solicitud del cliente", height=150)
    if st.button("Procesar") and texto:
        r = procesar(texto, canal)
        st.info(f"Decisión: {r.get('decision')} — {r.get('motivo')}")
        st.write(r["mensaje"] if "mensaje" in r else "")
        if r.get("totales") and r.get("resultado") == "pendiente_aprobacion":
            st.json({k: str(v) for k, v in r["totales"].items()})
        for a in r.get("alertas", []):
            st.warning(a)

with t2:
    pend = {n: c for n, c in registro._leer()["cotizaciones"].items() if c["estado"] == "borrador"}
    sel = st.selectbox("Borradores pendientes", list(pend) or ["(ninguno)"])
    if pend and st.button("Aprobar y generar PDF"):
        ruta = flujo.aprobar(sel)
        st.success(f"Aprobada: {ruta.name}")
        st.download_button("Descargar PDF", ruta.read_bytes(), file_name=ruta.name)

with t3:
    resp = st.text_area("Respuesta del cliente", height=120)
    if st.button("Registrar aceptación") and resp:
        out = flujo.procesar_aceptacion(resp)
        st.write(out["mensaje"])
