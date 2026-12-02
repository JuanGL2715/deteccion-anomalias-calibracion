"""Detector de deriva y anomalías en historiales de calibración.

Para cada equipo:
1. Ajusta una tendencia lineal del error en el tiempo (deriva por año).
2. Proyecta cuándo |error| + U alcanzaría el EMP (fecha estimada de salida
   de tolerancia).
3. Mide saltos bruscos entre calibraciones y la dispersión de los residuos.
4. Usa Isolation Forest (scikit-learn) sobre esas características para marcar
   comportamientos atípicos que las reglas no capturan.
5. Asigna un estado y sugiere un intervalo de calibración.

Columnas esperadas en el CSV:
codigo, fecha (AAAA-MM-DD), error, incertidumbre, emp, intervalo_meses
(opcionales: tipo, magnitud, unidad)

Uso:  python detector.py [ruta_csv]
"""
import sys
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler

ORDEN_ESTADO = {"Fuera de tolerancia": 0, "En riesgo": 1, "Atípico": 2, "Estable": 3}


def caracteristicas_equipo(g: pd.DataFrame) -> dict:
    g = g.sort_values("fecha")
    emp = float(g["emp"].iloc[-1])
    t0 = g["fecha"].iloc[0]
    x = (g["fecha"] - t0).dt.days.to_numpy() / 365.25
    y = g["error"].to_numpy()
    u = g["incertidumbre"].to_numpy()

    pendiente, intercepto = np.polyfit(x, y, 1) if len(g) >= 3 else (0.0, y.mean())
    residuos = y - (pendiente * x + intercepto)
    dif = np.abs(np.diff(y))
    salto_max = dif.max() if len(dif) else 0.0
    salto_rel = salto_max / (np.median(dif) + 0.05 * emp) if len(dif) else 0.0

    ultima = g["fecha"].iloc[-1]
    intervalo = int(g["intervalo_meses"].iloc[-1])
    proxima = ultima + pd.DateOffset(months=intervalo)
    ratio_ultimo = (abs(y[-1]) + u[-1]) / emp

    # Fecha en que la tendencia + U llega al EMP
    salida = pd.NaT
    if abs(pendiente) > 1e-9:
        objetivo = np.sign(pendiente) * (emp - u.mean())
        t_sal = (objetivo - intercepto) / pendiente
        if x[-1] < t_sal < x[-1] + 50:  # ignora proyecciones absurdas
            salida = t0 + pd.Timedelta(days=float(t_sal * 365.25))

    return {
        "codigo": g["codigo"].iloc[0],
        "tipo": g["tipo"].iloc[0] if "tipo" in g else "",
        "n_calibraciones": len(g),
        "ultima_calibracion": ultima.date(),
        "proxima_calibracion": proxima.date(),
        "intervalo_meses": intervalo,
        "deriva_rel_anual": pendiente / emp,      # fracción del EMP por año
        "dispersion_rel": residuos.std() / emp,
        "salto_rel": salto_rel,
        "ratio_ultimo": ratio_ultimo,            # (|error|+U)/EMP
        "fecha_salida_estimada": salida.date() if pd.notna(salida) else None,
        "_proxima_ts": proxima,
        "_salida_ts": salida,
    }


def sugerir_intervalo(r) -> int:
    """Regla sencilla inspirada en ILAC-G24 (método de escalera)."""
    actual = r["intervalo_meses"]
    if r["estado"] == "Fuera de tolerancia":
        return max(3, int(actual * 0.5))
    if r["estado"] == "En riesgo" and pd.notna(r["_salida_ts"]):
        meses = (r["_salida_ts"] - pd.Timestamp(r["ultima_calibracion"])).days / 30.4
        return int(np.clip(meses * 0.8, 3, actual))
    if r["estado"] == "Atípico":
        return max(3, int(actual * 0.75))
    if r["ratio_ultimo"] < 0.5 and abs(r["deriva_rel_anual"]) < 0.05:
        return min(24, int(round(actual * 1.25)))
    return actual


def analizar(df: pd.DataFrame, contaminacion: float = 0.12) -> pd.DataFrame:
    df = df.copy()
    df["fecha"] = pd.to_datetime(df["fecha"])
    r = pd.DataFrame([caracteristicas_equipo(g) for _, g in df.groupby("codigo")])

    feats = ["deriva_rel_anual", "dispersion_rel", "salto_rel", "ratio_ultimo"]
    X = r[feats].abs().to_numpy()
    modelo = IsolationForest(n_estimators=300, contamination=contaminacion, random_state=0)
    r["atipico_ml"] = modelo.fit_predict(StandardScaler().fit_transform(X)) == -1
    r["puntaje_anomalia"] = -modelo.score_samples(StandardScaler().fit_transform(X))

    def estado(row):
        if row["ratio_ultimo"] >= 1:
            return "Fuera de tolerancia"
        if pd.notna(row["_salida_ts"]) and row["_salida_ts"] <= row["_proxima_ts"]:
            return "En riesgo"
        if row["atipico_ml"] or row["salto_rel"] > 4:
            return "Atípico"
        return "Estable"

    r["estado"] = r.apply(estado, axis=1)
    r["intervalo_sugerido"] = r.apply(sugerir_intervalo, axis=1)
    r["_orden"] = r["estado"].map(ORDEN_ESTADO)
    r = r.sort_values(["_orden", "puntaje_anomalia"], ascending=[True, False])
    return r.drop(columns=["_orden"]).reset_index(drop=True)


def evaluar(df: pd.DataFrame, r: pd.DataFrame):
    """Compara contra el escenario real (solo existe en los datos ficticios)."""
    if "escenario_real" not in df:
        return
    real = df.groupby("codigo")["escenario_real"].first()
    m = r.set_index("codigo").join(real)
    m["con_problema"] = m["escenario_real"] != "estable"
    m["alertado"] = m["estado"] != "Estable"
    vp = (m.con_problema & m.alertado).sum()
    fp = (~m.con_problema & m.alertado).sum()
    fn = (m.con_problema & ~m.alertado).sum()
    print(f"\nEvaluación: detectó {vp} de {vp + fn} equipos con problema "
          f"(recall {vp / max(vp + fn, 1):.0%}), falsas alarmas: {fp} "
          f"(precisión {vp / max(vp + fp, 1):.0%})")
    print(pd.crosstab(m["escenario_real"], m["estado"]))


def main(ruta="data/calibraciones.csv"):
    df = pd.read_csv(ruta)
    r = analizar(df)
    cols = ["codigo", "tipo", "estado", "ratio_ultimo", "deriva_rel_anual",
            "fecha_salida_estimada", "intervalo_meses", "intervalo_sugerido"]
    pd.set_option("display.width", 160)
    print(r[cols].head(20).round(2).to_string(index=False))
    print("\nResumen:", r["estado"].value_counts().to_dict())
    r.drop(columns=["_proxima_ts", "_salida_ts"]).to_csv("data/resultados.csv", index=False)
    evaluar(df, r)


if __name__ == "__main__":
    main(*sys.argv[1:])
