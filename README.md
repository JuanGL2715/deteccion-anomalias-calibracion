# Detección de deriva y anomalías en calibraciones

Herramienta en Python que analiza el historial de calibración de equipos de medición y responde tres preguntas que un laboratorio se hace a diario:

1. **¿Qué equipos están fuera de tolerancia o a punto de estarlo?**
2. **¿Cuándo saldría de tolerancia cada equipo si sigue su tendencia actual?**
3. **¿Su intervalo de calibración es adecuado, o conviene acortarlo o ampliarlo?**

> Todos los datos de este repositorio son **ficticios** y se generan con `generar_datos.py`.

## Cómo funciona

| Paso | Técnica |
|------|---------|
| Deriva | Regresión lineal del error frente al tiempo (fracción del EMP por año) |
| Proyección | Fecha en que la tendencia + incertidumbre (U) alcanza el EMP |
| Saltos y ruido | Saltos entre calibraciones consecutivas y dispersión de residuos |
| Anomalías | **Isolation Forest** (scikit-learn) sobre esas características |
| Intervalo | Regla tipo escalera inspirada en ILAC-G24 |

Estados: **Fuera de tolerancia** → **En riesgo** (saldría antes de la próxima calibración) → **Atípico** → **Estable**.

## Resultados con los datos de ejemplo

60 equipos, 418 calibraciones. El detector encontró **19 de 23** equipos con problemas simulados (recall 83 %) y **0 falsas alarmas** en los 37 equipos estables. Los casos que se escapan son de ruido creciente y saltos pequeños: ahí es donde hay que mejorar.

## Uso

```bash
pip install -r requirements.txt
python generar_datos.py        # crea data/calibraciones.csv
python detector.py             # tabla en consola + data/resultados.csv
streamlit run app.py           # tablero interactivo
```

Para usar datos propios, el CSV necesita las columnas
`codigo, fecha (AAAA-MM-DD), error, incertidumbre, emp, intervalo_meses` (opcionales: `tipo, magnitud, unidad`).

## Próximos pasos

- Modelos por tipo de equipo y por punto de calibración, no solo por el peor punto.
- Detección de cambios de régimen (CUSUM) para saltos pequeños.
- Leer directamente las hojas de vida en Excel.

---

**English summary:** Python tool that analyzes instrument calibration histories, estimates drift, projects when each instrument will exceed its maximum permissible error, flags anomalies with Isolation Forest and suggests calibration intervals. Includes a Streamlit dashboard. All data is synthetic.

Autor: Juan Alberto Guzmán López · [github.com/JuanGL2715](https://github.com/JuanGL2715)
