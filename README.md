# Boletín semanal de sismicidad de Colombia

Genera cada semana un boletín de sismicidad a partir del catálogo del Servicio Geológico Colombiano (SGC), como los informes periódicos que producen los observatorios y las áreas de gestión del riesgo. Un script en Python lee el catálogo, compara la semana con el historial del año, redacta un resumen automático y entrega un HTML autocontenido con mapa interactivo, gráficas y tablas.

**Ver los boletines:** [shorlyl99.github.io/boletin-sismicidad-colombia/boletines/](https://shorlyl99.github.io/boletin-sismicidad-colombia/boletines/). El más reciente es el de la [semana 50 de 2026](https://shorlyl99.github.io/boletin-sismicidad-colombia/boletines/boletin-2026-S50.html), del 7 al 13 de diciembre.

## Qué encontró el boletín de la semana 50

- Hubo **954 sismos**, un 65 % más que la semana típica del año (mediana de 579). Superó al 90 % de las semanas de 2026, así que la actividad quedó marcada como **por encima de lo habitual**.
- **Enjambre en Chaparral (Tolima):** 606 eventos, el 65 % del total. No es nuevo: la misma zona produjo 1.750 eventos en la semana del 14 de septiembre, el pico del año.
- El sismo de mayor magnitud fue de M4.1, en el océano Pacífico, a 29 km de profundidad.
- 164 sismos profundos (más de 120 km), concentrados en el nido de Bucaramanga (Santander).

## Qué contiene cada boletín

| Sección | Contenido |
|---|---|
| Indicadores | Total de sismos, mediana semanal, magnitud máxima y sismos de M ≥ 4.0 |
| Resumen automático | Comparación con el historial, sismo mayor, departamento más activo y posibles enjambres |
| Mapa interactivo | Sismos coloreados por profundidad y con tamaño según la magnitud (Leaflet sobre el mapa base gris de Esri) |
| Gráficas | Sismos por día y serie semanal del año con el umbral de actividad alta |
| Tablas | Los 10 sismos de mayor magnitud, departamentos más activos y conteo por profundidad |

## Método

- **Semana del boletín:** de lunes a domingo, en hora local de Colombia (UTC−5), que es la que reporta el catálogo. Por defecto se toma la última semana completa.
- **Línea base:** mediana y percentil 90 de las semanas anteriores del año. No uso media + 2σ porque las semanas de réplicas o enjambres la distorsionan: el sismo M7.4 de San José del Palmar (Chocó, agosto de 2026) y el enjambre de Chaparral en septiembre llevaron algunas semanas por encima de 1.000 eventos. Con esos picos, la desviación estándar es tan grande que una semana con 44 % más sismos quedaba marcada como "habitual".
- **Actividad alta:** la semana supera el percentil 90 del historial.
- **Posible enjambre:** una sola localidad concentra al menos el 15 % de los eventos de la semana. Es una alerta para revisar, no una clasificación formal.
- **Profundidad:** superficial (menos de 30 km), intermedio (30 a 120 km) y profundo (más de 120 km).
- **Departamento:** se extrae del campo `place` del catálogo (por ejemplo, "Chaparral - Tolima, Colombia" → Tolima).

## Uso

```bash
python -m venv .venv
.venv/Scripts/pip install -r requirements.txt      # en Linux o macOS: .venv/bin/pip
.venv/Scripts/python boletin.py datos/catalogo.csv                      # última semana completa
.venv/Scripts/python boletin.py datos/catalogo.csv --semana 2026-12-07  # semana que empieza ese lunes
.venv/Scripts/python test_boletin.py                                    # prueba con datos sintéticos
```

**Datos de entrada:** en [sgc.gov.co/catalogo](https://www.sgc.gov.co/catalogo) elige el periodo "Este año" y pulsa Consultar. En la vista de tabla, descarga el CSV y guárdalo en `datos/`. Se recomienda un periodo largo, porque el historial es lo que permite comparar la semana.

## Estructura

```
boletin.py          lectura del catálogo, análisis y generación del HTML
test_boletin.py     pruebas con un catálogo sintético y con el formato real del CSV del SGC
boletines/          boletines generados (boletin-AAAA-SNN.html) e index.html, publicados con GitHub Pages
datos/              CSV del SGC (no se versiona)
```

## Decisiones y limitaciones

- **Descarga manual del catálogo:** el servicio web del catálogo del SGC no acepta consultas por script. Las fuentes que sí lo permiten (USGS, EMSC) registran solo unos 4 sismos por semana en Colombia, frente a una mediana de 579 en el catálogo del SGC. Preferí datos completos a una automatización con datos pobres.
- El boletín cuenta todos los eventos del CSV. La descarga usada solo trae eventos revisados ("manual").
- Es un ejercicio de análisis con datos abiertos y **no es un producto oficial del SGC**. Para información oficial consulta el [catálogo del SGC](https://www.sgc.gov.co/catalogo).

## Próximos pasos

- Calcular el valor b de Gutenberg‑Richter por zona y estimar la magnitud de completitud.
- Detectar enjambres con DBSCAN espaciotemporal en lugar de agrupar por localidad.

## Fuente de los datos

Servicio Geológico Colombiano, catálogo de sismos de la Red Sismológica Nacional de Colombia: [sgc.gov.co/catalogo](https://www.sgc.gov.co/catalogo).

---
Autoría: Shorly López Pérez, ingeniería geológica y maestría en Ingeniería Analítica (Universidad Nacional de Colombia).
