"""Tablero para revisar la deriva de los equipos.  Uso: streamlit run app.py"""
import pandas as pd
import numpy as np
import plotly.graph_objects as go
import streamlit as st
from detector import analizar

st.set_page_config(page_title="Deriva de equipos", layout="wide")
st.title("Detección de deriva y anomalías en calibraciones")
st.caption("Proyecta cuándo cada equipo saldría de tolerancia y sugiere su intervalo de calibración.")

archivo = st.sidebar.file_uploader("Historial de calibraciones (CSV)", type="csv")
df = pd.read_csv(archivo) if archivo else pd.read_csv("data/calibraciones.csv")
if not archivo:
    st.sidebar.info("Usando datos ficticios de ejemplo.")

r = analizar(df)
c = r["estado"].value_counts()
cols = st.columns(4)
for col, est in zip(cols, ["Fuera de tolerancia", "En riesgo", "Atípico", "Estable"]):
    col.metric(est, int(c.get(est, 0)))

filtro = st.multiselect("Estados", list(c.index), default=[e for e in c.index if e != "Estable"])
vista = r[r["estado"].isin(filtro)][[
    "codigo", "tipo", "estado", "ratio_ultimo", "deriva_rel_anual",
    "fecha_salida_estimada", "proxima_calibracion", "intervalo_meses", "intervalo_sugerido"]]
st.dataframe(vista.rename(columns={
    "ratio_ultimo": "(|error|+U)/EMP", "deriva_rel_anual": "Deriva (EMP/año)",
    "fecha_salida_estimada": "Salida estimada", "proxima_calibracion": "Próxima cal.",
    "intervalo_meses": "Intervalo actual", "intervalo_sugerido": "Intervalo sugerido"}).round(2),
    width="stretch", hide_index=True)

codigo = st.selectbox("Ver historial del equipo", r["codigo"])
g = df[df["codigo"] == codigo].copy()
g["fecha"] = pd.to_datetime(g["fecha"])
g = g.sort_values("fecha")
emp = g["emp"].iloc[-1]
unidad = g["unidad"].iloc[-1] if "unidad" in g else ""

fig = go.Figure()
fig.add_trace(go.Scatter(x=g["fecha"], y=g["error"], mode="markers+lines", name="Error",
                         error_y=dict(type="data", array=g["incertidumbre"], visible=True)))
x = (g["fecha"] - g["fecha"].iloc[0]).dt.days / 365.25
if len(g) >= 3:
    m, b = np.polyfit(x, g["error"], 1)
    xf = np.linspace(0, x.iloc[-1] + 2, 30)
    fig.add_trace(go.Scatter(x=g["fecha"].iloc[0] + pd.to_timedelta(xf * 365.25, unit="D"),
                             y=m * xf + b, mode="lines", name="Tendencia (+2 años)",
                             line=dict(dash="dot")))
for s in (1, -1):
    fig.add_hline(y=s * emp, line_color="red", line_dash="dash",
                  annotation_text="EMP" if s == 1 else None)
fig.update_layout(yaxis_title=f"Error ({unidad})", height=420, margin=dict(t=30))
st.plotly_chart(fig, width="stretch")

fila = r[r["codigo"] == codigo].iloc[0]
st.write(f"**Estado:** {fila['estado']} · **Intervalo sugerido:** {fila['intervalo_sugerido']} meses "
         f"(actual {fila['intervalo_meses']}) · **Salida estimada:** {fila['fecha_salida_estimada'] or '—'}")
