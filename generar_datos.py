"""Genera un historial ficticio de calibraciones para probar el detector.

Cada equipo tiene varias calibraciones en el tiempo. En cada una se registra
el error encontrado, la incertidumbre expandida (U) y el error máximo
permitido (EMP). Algunos equipos son estables y otros se desvían de formas
distintas, para que el detector tenga casos reales que encontrar.

Uso:  python generar_datos.py
"""
from pathlib import Path
import numpy as np
import pandas as pd

RNG = np.random.default_rng(42)

TIPOS = [
    # tipo, magnitud, unidad, EMP, U típica, prefijo
    ("Balanza analítica", "Masa", "mg", 1.0, 0.15, "BAL"),
    ("Termómetro digital", "Temperatura", "°C", 0.5, 0.08, "TER"),
    ("Manómetro", "Presión", "psi", 2.0, 0.30, "MAN"),
    ("Micrómetro", "Longitud", "µm", 4.0, 0.60, "MIC"),
    ("Medidor de pH", "pH", "pH", 0.05, 0.008, "PHM"),
]

# Escenarios y su probabilidad
ESCENARIOS = ["estable", "deriva", "salto", "ruido_creciente"]
PROB = [0.60, 0.22, 0.12, 0.06]


def historial_equipo(codigo, tipo, magnitud, unidad, emp, u, escenario):
    n_cal = RNG.integers(5, 10)
    intervalo_meses = RNG.choice([6, 12, 12, 12])
    # El historial termina entre 1 y 10 meses antes de hoy
    fin = pd.Timestamp.today().normalize() - pd.Timedelta(days=int(RNG.integers(30, 300)))
    inicio = fin - pd.DateOffset(months=int((n_cal - 1) * intervalo_meses))
    offset = RNG.normal(0, 0.15 * emp)
    deriva = RNG.uniform(0.12, 0.30) * emp * RNG.choice([-1, 1])  # por año
    salto_en = RNG.integers(2, n_cal - 1)
    salto = RNG.uniform(0.5, 0.9) * emp * RNG.choice([-1, 1])

    filas = []
    for i in range(n_cal):
        fecha = inicio + pd.DateOffset(months=int(i * intervalo_meses))
        fecha += pd.Timedelta(days=int(RNG.integers(-20, 20)))
        anios = (fecha - inicio).days / 365.25
        ruido = 0.08 * emp
        error = offset
        if escenario == "deriva":
            error += deriva * anios
        elif escenario == "salto" and i >= salto_en:
            error += salto
        elif escenario == "ruido_creciente":
            ruido = 0.08 * emp * (1 + 1.2 * i)
        error += RNG.normal(0, ruido)
        filas.append({
            "codigo": codigo, "tipo": tipo, "magnitud": magnitud, "unidad": unidad,
            "fecha": fecha.strftime("%Y-%m-%d"),
            "error": round(error, 4),
            "incertidumbre": round(u * RNG.uniform(0.9, 1.1), 4),
            "emp": emp,
            "intervalo_meses": intervalo_meses,
            "escenario_real": escenario,  # solo para evaluar el detector
        })
    return filas


def main(n_equipos=60, salida="data/calibraciones.csv"):
    filas = []
    for k in range(n_equipos):
        tipo, mag, uni, emp, u, pre = TIPOS[k % len(TIPOS)]
        esc = RNG.choice(ESCENARIOS, p=PROB)
        filas += historial_equipo(f"{pre} {100 + k:03d}", tipo, mag, uni, emp, u, esc)
    df = pd.DataFrame(filas)
    Path(salida).parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(salida, index=False)
    print(f"{len(df)} calibraciones de {n_equipos} equipos -> {salida}")


if __name__ == "__main__":
    main()
