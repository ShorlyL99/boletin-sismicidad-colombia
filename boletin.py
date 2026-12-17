"""Boletín semanal de sismicidad de Colombia a partir del CSV del catálogo del SGC.

Uso:
    python boletin.py datos/catalogo.csv                    # última semana completa (lunes a domingo)
    python boletin.py datos/catalogo.csv --semana 2026-12-07  # semana que empieza ese lunes

El CSV se descarga de https://www.sgc.gov.co/catalogo (periodo "Este año" o más largo,
para tener historial con el cual comparar la semana).
"""
import argparse
import base64
import io
import sys
import unicodedata
from datetime import date, timedelta
from html import escape
from pathlib import Path

import folium
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

# Encabezado normalizado (sin tildes, minúsculas) -> nombre interno. Se busca por prefijo.
COLUMNAS = {
    # nombres exactos del CSV que descarga sgc.gov.co/catalogo
    "local_time": "fecha", "utc_time": "fecha_utc", "latitude": "lat", "longitude": "lon",
    "depth": "prof", "magnitude": "mag", "place": "region", "status": "estado",
    # encabezados de la tabla del visor, por si cambian el CSV
    "fecha local": "fecha",
    "fecha utc": "fecha_utc",
    "latitud": "lat",
    "longitud": "lon",
    "profundidad": "prof",
    "magnitud": "mag",
    "region": "region",
    "estado": "estado",
}
COLOR_PROF = [(30, "#d7301f", "Superficial (< 30 km)"), (120, "#fc8d59", "Intermedio (30–120 km)"),
              (1e9, "#4575b4", "Profundo (> 120 km)")]


def _norm(texto):
    return unicodedata.normalize("NFKD", str(texto)).encode("ascii", "ignore").decode().strip().lower()


def leer_catalogo(ruta):
    df = pd.read_csv(ruta, sep=None, engine="python", encoding="utf-8-sig")
    renombrar = {c: COLUMNAS[_norm(c)] for c in df.columns if _norm(c) in COLUMNAS}  # exactos primero
    for col in df.columns:
        for prefijo, interno in COLUMNAS.items():
            if col not in renombrar and _norm(col).startswith(prefijo) and interno not in renombrar.values():
                renombrar[col] = interno
                break
    if "id" in df:
        df = df.drop_duplicates("id")
    df = df.rename(columns=renombrar)
    faltan = {"lat", "lon", "prof", "mag"} - set(df.columns)
    if faltan or not ({"fecha", "fecha_utc"} & set(df.columns)):
        sys.exit(f"El CSV no tiene las columnas esperadas. Faltan: {faltan or 'fecha'}. Columnas: {list(df.columns)}")
    if "fecha" in df:
        df["fecha"] = pd.to_datetime(df["fecha"], errors="coerce")
    else:  # el catálogo reporta en hora local de Colombia (UTC−5)
        df["fecha"] = pd.to_datetime(df["fecha_utc"], errors="coerce") - pd.Timedelta(hours=5)
    for c in ("lat", "lon", "prof", "mag"):  # admite "13.0 km" o "2,7"
        df[c] = pd.to_numeric(df[c].astype(str).str.replace(",", ".").str.extract(r"(-?\d+(?:\.\d+)?)")[0],
                              errors="coerce")
    df["departamento"] = df.get("region", pd.Series("", index=df.index)).map(departamento)
    return df.dropna(subset=["fecha", "lat", "lon"]).sort_values("fecha")


def departamento(region):
    """'Chaparral - Tolima, Colombia' -> 'Tolima'; 'Costa de Nariño' u otros -> el texto tal cual."""
    if not isinstance(region, str) or not region.strip():
        return "Sin dato"
    texto = region.rsplit(",", 1)[0] if region.strip().endswith("Colombia") else region
    return texto.split(" - ")[-1].strip()


def semana_por_defecto(ultima_fecha):
    """Lunes de la última semana completa (lunes a domingo) antes de la última fecha del catálogo."""
    d = ultima_fecha.date()
    lunes_actual = d - timedelta(days=d.weekday())
    return lunes_actual - timedelta(days=7) if d < lunes_actual + timedelta(days=6) else lunes_actual


def figura_png(fig):
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=130, bbox_inches="tight")
    plt.close(fig)
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def grafico_diario(sem, inicio):
    dias = pd.date_range(inicio, periods=7)
    conteo = sem.groupby(sem["fecha"].dt.normalize()).size().reindex(dias, fill_value=0)
    fig, ax = plt.subplots(figsize=(6, 2.8))
    nombres = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]
    ax.bar([f"{nombres[d.weekday()]} {d.day}" for d in dias], conteo.values, color="#2b5d3a")
    ax.set_ylabel("Sismos")
    ax.spines[["top", "right"]].set_visible(False)
    return figura_png(fig)


def grafico_historico(semanales, inicio, umbral):
    fig, ax = plt.subplots(figsize=(6, 2.8))
    ax.plot(semanales.index, semanales.values, color="#8a9a8f", lw=1.2)
    ax.scatter([pd.Timestamp(inicio)], [semanales.get(pd.Timestamp(inicio), 0)], color="#d7301f", zorder=3,
               label="Esta semana")
    ax.axhline(umbral, color="#d7301f", ls="--", lw=0.8, label="Percentil 90")
    ax.set_ylabel("Sismos por semana")
    ax.legend(frameon=False, fontsize=8)
    ax.spines[["top", "right"]].set_visible(False)
    fig.autofmt_xdate()
    return figura_png(fig)


def mapa(sem):
    m = folium.Map(location=[4.5, -74], zoom_start=5, attr="Esri, HERE, Garmin, © OpenStreetMap",
                   tiles="https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}")
    for _, r in sem.iterrows():
        color = next(c for lim, c, _ in COLOR_PROF if (r["prof"] if pd.notna(r["prof"]) else 0) < lim)
        mag = r["mag"] if pd.notna(r["mag"]) else 1
        folium.CircleMarker(
            [r["lat"], r["lon"]], radius=max(2, mag * 2.2), color=color, fill=True, fill_opacity=0.6, weight=1,
            tooltip=f"{r['fecha']:%d/%m %H:%M} · M{mag:.1f} · {r['prof']:.0f} km · {r.get('region', '')}",
        ).add_to(m)
    fig = folium.Figure(height=480)  # sin esto el iframe queda de 200 px
    m.add_to(fig)
    return fig._repr_html_()  # iframe autocontenido


def generar(df, inicio):
    fin = inicio + timedelta(days=7)
    sem = df[(df["fecha"] >= pd.Timestamp(inicio)) & (df["fecha"] < pd.Timestamp(fin))]
    if sem.empty:
        sys.exit(f"No hay sismos entre {inicio} y {fin}. Revisa el periodo del CSV.")

    # Historial: semanas completas anteriores a la del boletín (lunes a domingo)
    semanales = df.set_index("fecha").resample("W-MON", label="left", closed="left").size()
    previas = semanales[semanales.index < pd.Timestamp(inicio)]
    if len(previas) > 1 and previas.index[0] < df["fecha"].min().normalize():
        previas = previas.iloc[1:]  # la primera semana del CSV suele estar incompleta
    # mediana y percentil 90: las semanas de réplicas o enjambres inflan la media y σ
    media, umbral = (previas.median(), previas.quantile(0.9)) if len(previas) >= 4 else (float("nan"), float("nan"))
    n = len(sem)

    mayor = sem.loc[sem["mag"].idxmax()] if sem["mag"].notna().any() else None
    prof = sem["prof"]
    bandas = [(prof < 30).sum(), ((prof >= 30) & (prof < 120)).sum(), (prof >= 120).sum()]
    top_dep = sem["departamento"].value_counts().head(5)
    top_sismos = sem.nlargest(10, "mag")

    # Texto automático
    hallazgos = []
    if pd.notna(media):
        var = (n - media) / media * 100
        estado = "por encima de lo habitual" if n > umbral else "dentro de lo habitual"
        rango = (previas < n).mean()
        hallazgos.append(f"Se registraron <b>{n}</b> sismos, {var:+.0f}% frente a la mediana semanal de "
                         f"{media:.0f} ({len(previas)} semanas previas), más que el {rango:.0%} de las semanas del año: "
                         f"actividad <b>{estado}</b>.")
    else:
        hallazgos.append(f"Se registraron <b>{n}</b> sismos. No hay historial suficiente para comparar.")
    if mayor is not None:
        hallazgos.append(f"El sismo de mayor magnitud fue de <b>M{mayor['mag']:.1f}</b> el "
                         f"{mayor['fecha']:%d/%m a las %H:%M}, en {escape(str(mayor.get('region', '')))}, "
                         f"a {mayor['prof']:.0f} km de profundidad.")
    if len(top_dep):
        dep, k = top_dep.index[0], top_dep.iloc[0]
        hallazgos.append(f"<b>{escape(dep)}</b> concentró {k} sismos ({k / n:.0%} del total).")
    if "region" in sem and sem["region"].notna().any():
        reg, k = sem["region"].value_counts().index[0], sem["region"].value_counts().iloc[0]
        if k / n >= 0.15:  # posible enjambre
            hallazgos.append(f"Posible enjambre: {k} eventos localizados en <b>{escape(reg)}</b>.")

    filas = "".join(
        f"<tr><td>{r['fecha']:%d/%m %H:%M}</td><td>{r['mag']:.1f}</td><td>{r['prof']:.0f}</td>"
        f"<td>{escape(str(r.get('region', '')))}</td></tr>" for _, r in top_sismos.iterrows())
    deps = "".join(f"<tr><td>{escape(d)}</td><td>{k}</td></tr>" for d, k in top_dep.items())
    leyenda = "".join(f'<span><i style="background:{c}"></i>{t}</span>' for _, c, t in COLOR_PROF)
    hist = (f'<img src="{grafico_historico(pd.concat([previas, semanales[semanales.index == pd.Timestamp(inicio)]]), inicio, umbral)}" alt="Sismos por semana en el historial">'
            if pd.notna(media) else "<p>Sin historial suficiente.</p>")
    semana_iso = inicio.isocalendar()

    return f"""<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Boletín semanal de sismicidad · Semana {semana_iso.week} de {semana_iso.year}</title>
<style>
 body{{font:15px/1.5 system-ui,Segoe UI,sans-serif;color:#1d2a22;max-width:980px;margin:0 auto;padding:24px;background:#fbfaf7}}
 h1{{font-size:26px;margin:0}} h2{{font-size:17px;margin:28px 0 8px;border-bottom:1px solid #d9dccf;padding-bottom:4px}}
 .sub{{color:#5b6a60;margin:4px 0 20px}}
 .kpis{{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}}
 .kpi{{background:#fff;border:1px solid #e3e5da;border-radius:8px;padding:12px}}
 .kpi b{{display:block;font-size:26px;font-variant-numeric:tabular-nums}} .kpi span{{color:#5b6a60;font-size:13px}}
 .dos{{display:grid;grid-template-columns:1fr 1fr;gap:16px}} img{{width:100%}}
 table{{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}} td,th{{text-align:left;padding:5px 8px;border-bottom:1px solid #eceee5}}
 th{{font-size:13px;color:#5b6a60}} .ley span{{margin-right:14px;font-size:13px}} .ley i{{display:inline-block;width:10px;height:10px;border-radius:50%;margin-right:5px}}
 footer{{margin-top:32px;color:#5b6a60;font-size:12px}}
 @media(max-width:700px){{.kpis{{grid-template-columns:1fr 1fr}}.dos{{grid-template-columns:1fr}}}}
</style></head><body>
<h1>Boletín semanal de sismicidad · Colombia</h1>
<p class="sub">Semana {semana_iso.week} de {semana_iso.year}: del {inicio:%d/%m/%Y} al {fin - timedelta(days=1):%d/%m/%Y} (hora local)</p>
<div class="kpis">
 <div class="kpi"><b>{n}</b><span>sismos registrados</span></div>
 <div class="kpi"><b>{f"{media:.0f}" if pd.notna(media) else "—"}</b><span>mediana semanal</span></div>
 <div class="kpi"><b>{f"M{mayor['mag']:.1f}" if mayor is not None else "—"}</b><span>magnitud máxima</span></div>
 <div class="kpi"><b>{(sem["mag"] >= 4).sum()}</b><span>sismos de M ≥ 4.0</span></div>
</div>
<h2>Resumen</h2><ul>{"".join(f"<li>{h}</li>" for h in hallazgos)}</ul>
<h2>Mapa de la semana</h2>
<div class="ley">{leyenda} · tamaño proporcional a la magnitud</div>
{mapa(sem)}
<div class="dos">
 <div><h2>Sismos por día</h2><img src="{grafico_diario(sem, inicio)}" alt="Sismos por día de la semana"></div>
 <div><h2>Comparación con el historial</h2>{hist}</div>
</div>
<div class="dos">
 <div><h2>Sismos de mayor magnitud</h2><table><tr><th>Fecha</th><th>M</th><th>Prof. (km)</th><th>Región</th></tr>{filas}</table></div>
 <div><h2>Departamentos más activos</h2><table><tr><th>Departamento</th><th>Sismos</th></tr>{deps}</table>
 <h2>Por profundidad</h2><table>{"".join(f"<tr><td>{t}</td><td>{k}</td></tr>" for (_, _, t), k in zip(COLOR_PROF, bandas))}</table></div>
</div>
<footer>Fuente: Servicio Geológico Colombiano, catálogo de sismos (sgc.gov.co/catalogo), consultado el {date.today():%d/%m/%Y}.
Incluye eventos manuales y automáticos. Boletín generado automáticamente con Python; no es un producto oficial del SGC.</footer>
</body></html>"""


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("csv", type=Path)
    ap.add_argument("--semana", type=date.fromisoformat, help="lunes de la semana (AAAA-MM-DD)")
    ap.add_argument("--salida", type=Path, default=Path(__file__).parent / "boletines")
    a = ap.parse_args()
    df = leer_catalogo(a.csv)
    inicio = a.semana or semana_por_defecto(df["fecha"].max())
    inicio -= timedelta(days=inicio.weekday())  # siempre desde el lunes
    a.salida.mkdir(parents=True, exist_ok=True)
    iso = inicio.isocalendar()
    destino = a.salida / f"boletin-{iso.year}-S{iso.week:02d}.html"
    destino.write_text(generar(df, inicio), encoding="utf-8")
    escribir_indice(a.salida)
    print(destino)


def escribir_indice(carpeta):
    """Archivo de boletines (index.html) para GitHub Pages, del más reciente al más antiguo."""
    items = "".join(f'<li><a href="{p.name}">Semana {p.stem[-2:]} de {p.stem[8:12]}</a></li>'
                    for p in sorted(carpeta.glob("boletin-*-S*.html"), reverse=True))
    (carpeta / "index.html").write_text(
        f"""<!DOCTYPE html><html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Boletines semanales de sismicidad · Colombia</title>
<style>body{{font:16px/1.6 system-ui,Segoe UI,sans-serif;color:#1d2a22;max-width:640px;margin:0 auto;padding:32px 24px;background:#fbfaf7}}
a{{color:#2b5d3a}} li{{margin:6px 0}} p{{color:#5b6a60}}</style></head><body>
<h1>Boletines semanales de sismicidad · Colombia</h1>
<p>Generados con Python a partir del catálogo del Servicio Geológico Colombiano. No son productos oficiales del SGC.
<a href="https://github.com/ShorlyL99/boletin-sismicidad-colombia">Código y método</a>.</p>
<ul>{items}</ul></body></html>""", encoding="utf-8")


if __name__ == "__main__":
    main()
