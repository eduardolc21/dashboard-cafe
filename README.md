# Dashboard Café Verde – Exportaciones Peruanas

Dashboard estático para monitoreo mensual de exportaciones de café verde peruano (partida 0901.11.90.00). Desplegado en GitHub Pages sin exponer datos brutos.

## Arquitectura

```
Modo 1 (activo): Repo público + GitHub Pages
┌─────────────────┐     ┌──────────────┐     ┌──────────────┐
│ Datos locales    │ ──▷ │ Pipeline     │ ──▷ │ docs/public/  │
│ (data_raw/)      │     │ Python local │     │ JSON + SVG    │
│ .xlsx, .csv      │     │              │     │               │
└─────────────────┘     └──────────────┘     └──────┬───────┘
                                                     │ git push
                                                     ▼
                                              ┌──────────────┐
                                              │ GitHub Pages  │
                                              │ (site/)       │
                                              └──────────────┘
```

**Privacidad:** Los archivos `.xlsx` y `.csv` NUNCA se commitean (`.gitignore`). Solo se publican KPIs agregados, bullets y gráficos SVG.

## Estructura del repositorio

```
Dashboard_exportaciones/
├── data_raw/                    # Datos fuente (NO versionados)
│   ├── agricola_diciembre_2025.xlsx
│   ├── veritrade_cafe_en025_feb026.xlsx
│   └── USCoffee_Futures_Historical Data.csv
├── pipeline/                    # ETL Python
│   ├── main.py                  # Orquestador
│   ├── extract_files.py         # Carga de archivos
│   ├── transform.py             # Limpieza y mapeo
│   ├── metrics.py               # KPIs y datos de gráficos
│   ├── charts.py                # Generación SVG
│   ├── schema.py                # Auto-mapeo robusto
│   └── requirements.txt
├── docs/                        # Sitio estático
│   ├── index.html
│   ├── style.css
│   ├── app.js
│   └── public/                  # Generado por pipeline
│       ├── kpis.json
│       ├── meta.json
│       ├── insights.json
│       └── charts/*.svg
├── .github/workflows/deploy.yml # Deploy a Pages
├── .gitignore
└── README.md
```

## Setup inicial (Ubuntu)

```bash
# 1. Clonar el repo
git clone <tu-repo-url>
cd Dashboard_exportaciones

# 2. Crear entorno virtual
python3 -m venv .venv
source .venv/bin/activate

# 3. Instalar dependencias
pip install -r pipeline/requirements.txt

# 4. Colocar datos en data_raw/
mkdir -p data_raw
cp /ruta/a/agricola_diciembre_2025.xlsx data_raw/
cp /ruta/a/veritrade_cafe_en025_feb026.xlsx data_raw/
cp /ruta/a/"USCoffee_Futures_Historical Data.csv" data_raw/
```

## Flujo mensual de actualización

```bash
# 1. Activar entorno
source .venv/bin/activate

# 2. Actualizar archivos en data_raw/ con los del nuevo mes

# 3. Ejecutar pipeline
python -m pipeline.main --input-dir data_raw --output-dir docs/public

# 4. Verificar resultado localmente
cd docs && python3 -m http.server 5173
# Abrir http://localhost:5173 en el navegador
# Ctrl+C para detener

# 5. Verificación anti-fuga
cd ..
find site -iname "*.xlsx" -o -iname "*.csv"
# ↑ Debe retornar vacío

# Verificar que kpis.json no tenga arrays largos
python3 -c "
import json
with open('docs/public/kpis.json') as f:
    data = json.load(f)
    for item in data:
        for k, v in item.items():
            if isinstance(v, list) and len(v) > 50:
                print(f'ALERTA: {k} tiene {len(v)} elementos')
    print(f'OK: {len(data)} KPIs, sin arrays largos')
"

# 6. Commitear y push
git add docs/public/ pipeline/ .github/ README.md .gitignore site/index.html site/style.css site/app.js
git commit -m "Actualización mensual: $(date +%B\ %Y)"
git push
```

## KPIs del dashboard

| # | KPI | Fuente |
|---|-----|--------|
| 1 | Volumen total exportado (TM) | Veritrade |
| 2 | Valor FOB total (millones USD) | Veritrade |
| 3 | Precio FOB promedio ponderado (USD/kg) | Veritrade |
| 4 | Top 5 mercados destino | Veritrade |
| 5 | Precio internacional (USD/kg) | ICE Futures |

## Gráficos

1. **Exportaciones mensuales**: barras (volumen TM) + línea (precio FOB USD/kg)
2. **Top 10 destinos**: barras horizontales por valor FOB
3. **Evolución de precios**: línea precio internacional vs FOB exportación

## Auto-mapeo robusto

El pipeline incluye auto-mapeo inteligente de columnas (`schema.py`):

- **Normalización**: tildes, espacios, caracteres especiales → formato estándar
- **Sinónimos**: cada campo lógico tiene múltiples nombres posibles
- **Resolución de conflictos**: exacto > contiene > más corto > primero + warning
- **Conversión automática**: cents/lb → USD/kg para futuros de café
- **Registro**: `meta.json` documenta qué columnas se usaron y warnings

## Degradación segura

- Si falta columna `pais_destino`: KPI Top mercados = "No disponible: falta desglose por país"
- Si faltan columnas no críticas: warning y continuar
- Si falta columna crítica (volumen, FOB): error accionable
- División por cero: KPI = "No disponible" + warning

## Modo 2 (CI mensual) – Documentación

> **NO habilitado por defecto.** Para activar, sería necesario:
>
> 1. Subir datos cifrados a un bucket privado (S3/GCS)
> 2. Agregar secrets de acceso en GitHub
> 3. Modificar `deploy.yml` para incluir paso de descarga + ejecución del pipeline
> 4. Agregar cron schedule: `schedule: [{cron: '0 10 5 * *'}]`
>
> Esto requiere infraestructura adicional y costos de almacenamiento.
> Se recomienda Modo 1 para mantener simplicidad y control.
