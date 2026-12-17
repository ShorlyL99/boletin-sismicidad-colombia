"""Prueba rápida con un catálogo sintético: python test_boletin.py"""
import tempfile
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

import boletin

assert boletin.departamento("Chaparral - Tolima, Colombia") == "Tolima"
assert boletin.departamento("Los Santos - Santander, Colombia") == "Santander"
assert boletin.departamento(None) == "Sin dato"
assert boletin.semana_por_defecto(pd.Timestamp("2026-12-16 17:32")) == date(2026, 12, 7)  # miércoles
assert boletin.semana_por_defecto(pd.Timestamp("2026-12-13 23:00")) == date(2026, 12, 7)  # domingo

rng = np.random.default_rng(0)
fechas = pd.date_range("2026-01-03", "2026-12-16", freq="13min")
fechas = fechas[rng.random(len(fechas)) < 0.15]
df = pd.DataFrame({
    "Fecha UTC": (fechas + pd.Timedelta(hours=5)).strftime("%Y-%m-%d %H:%M"),
    "Fecha Local": fechas.strftime("%Y-%m-%d %H:%M"),
    "Latitud (grados)": rng.uniform(-2, 12, len(fechas)).round(3),
    "Longitud (grados)": rng.uniform(-79, -68, len(fechas)).round(3),
    "Profundidad (km)": [f"{p:.1f} km" for p in rng.uniform(0, 180, len(fechas))],
    "Magnitud": rng.exponential(0.6, len(fechas)).round(1) + 0.8,
    "Región": rng.choice(["Chaparral - Tolima, Colombia", "Los Santos - Santander, Colombia"], len(fechas)),
    "Estado": "Manual",
})
with tempfile.TemporaryDirectory() as tmp:
    ruta = Path(tmp) / "cat.csv"
    df.to_csv(ruta, index=False)
    cat = boletin.leer_catalogo(ruta)
    assert len(cat) == len(df) and cat["prof"].between(0, 180).all()
    html = boletin.generar(cat, date(2026, 12, 7))
    esperados = ((cat["fecha"] >= "2026-12-07") & (cat["fecha"] < "2026-12-14")).sum()
    assert f"<b>{esperados}</b><span>sismos registrados" in html, "conteo semanal incorrecto"
    assert "Semana 50 de 2026" in html and "Santander" in html

    # Formato real del CSV del SGC (encabezados en inglés, con columnas *_error)
    ruta.write_text("id,status,place,local_time,utc_time,magnitude,magnitude_error,latitude,latitude_error,"
                    "longitude,longitude_error,depth,depth_error\n"
                    'A1,manual,"Chaparral - Tolima, Colombia",2026-12-08 10:00:00,2026-12-08 15:00:00,2.7,0.3,'
                    "3.83,1.6,-75.64,1.9,13,2\n" * 2, encoding="utf-8")
    real = boletin.leer_catalogo(ruta)
    assert len(real) == 1, "debe quitar duplicados por id"
    assert real.iloc[0][["mag", "lat", "lon", "prof"]].tolist() == [2.7, 3.83, -75.64, 13]
    assert real.iloc[0]["departamento"] == "Tolima"
print("ok")
