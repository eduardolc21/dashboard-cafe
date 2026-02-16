"""
metrics.py – Cálculo de los 5 KPIs y datos para gráficos.

Genera solo valores agregados, nunca series completas.
"""

from __future__ import annotations

import pandas as pd


def safe_div(a: float, b: float) -> float | None:
    """División segura, retorna None si b == 0."""
    if b == 0 or pd.isna(b):
        return None
    return a / b


# ---------------------------------------------------------------------------
# KPIs
# ---------------------------------------------------------------------------

def compute_kpis(
    df_veritrade: pd.DataFrame,
    df_futures: pd.DataFrame,
    agricola_data: dict,
) -> tuple[list[dict], list[str]]:
    """Calcula los 5 KPIs del dashboard.

    Retorna (kpis_list, warnings).

    KPIs:
    1. Volumen total exportado (toneladas)
    2. Valor FOB total (millones USD)
    3. Precio FOB promedio ponderado (USD/kg)
    4. Top 5 mercados destino
    5. Precio internacional promedio (USD/kg)
    """
    warnings: list[str] = []
    kpis: list[dict] = []

    # --- Determinar periodo ---
    if not df_veritrade.empty:
        fecha_min = df_veritrade["fecha"].min()
        fecha_max = df_veritrade["fecha"].max()
        periodo = f"{fecha_min.strftime('%b %Y')} – {fecha_max.strftime('%b %Y')}"
    else:
        periodo = "Sin datos"

    # --- KPI 1: Volumen total exportado ---
    vol_kg = df_veritrade["volumen_kg"].sum()
    vol_tm = vol_kg / 1000.0
    kpis.append({
        "id": "volumen_total",
        "titulo": "Volumen exportado",
        "valor": f"{vol_tm:,.0f}",
        "unidad": "toneladas",
        "detalle": periodo,
        "disponible": vol_kg > 0,
    })

    # --- KPI 2: Valor FOB total ---
    fob_total = df_veritrade["valor_fob_usd"].sum()
    fob_mm = fob_total / 1_000_000.0
    kpis.append({
        "id": "valor_fob",
        "titulo": "Valor FOB total",
        "valor": f"US$ {fob_mm:,.1f} M",
        "unidad": "millones USD",
        "detalle": periodo,
        "disponible": fob_total > 0,
    })

    # --- KPI 3: Precio FOB promedio ponderado (USD/kg) ---
    precio_fob = safe_div(fob_total, vol_kg)
    if precio_fob is not None:
        kpis.append({
            "id": "precio_fob_promedio",
            "titulo": "Precio FOB promedio",
            "valor": f"US$ {precio_fob:,.2f}",
            "unidad": "USD/kg",
            "detalle": "Ponderado por volumen",
            "disponible": True,
        })
    else:
        warnings.append("KPI precio FOB: división por cero (volumen=0)")
        kpis.append({
            "id": "precio_fob_promedio",
            "titulo": "Precio FOB promedio",
            "valor": "No disponible",
            "unidad": "USD/kg",
            "detalle": "Volumen exportado = 0",
            "disponible": False,
        })

    # --- KPI 4: Top 5 mercados destino ---
    if "pais_destino" in df_veritrade.columns:
        top_paises = (
            df_veritrade.groupby("pais_destino")["valor_fob_usd"]
            .sum()
            .sort_values(ascending=False)
            .head(5)
        )
        if not top_paises.empty:
            top_list = []
            for pais, fob in top_paises.items():
                pct = safe_div(fob, fob_total) or 0
                top_list.append({
                    "pais": str(pais),
                    "valor_fob_usd": round(fob, 2),
                    "participacion_pct": round(pct * 100, 1),
                })
            kpis.append({
                "id": "top_mercados",
                "titulo": "Top 5 mercados",
                "valor": top_list[0]["pais"],
                "unidad": f"{top_list[0]['participacion_pct']}% del FOB",
                "detalle": ", ".join(t["pais"] for t in top_list),
                "disponible": True,
                "desglose": top_list,
            })
        else:
            kpis.append({
                "id": "top_mercados",
                "titulo": "Top 5 mercados",
                "valor": "Sin datos",
                "unidad": "",
                "detalle": "",
                "disponible": False,
            })
    else:
        kpis.append({
            "id": "top_mercados",
            "titulo": "Top 5 mercados",
            "valor": "No disponible",
            "unidad": "",
            "detalle": "Falta desglose por país",
            "disponible": False,
        })

    # --- KPI 5: Precio internacional promedio ---
    if not df_futures.empty:
        precio_intl = df_futures["precio_usd_kg"].mean()
        precio_ultimo = df_futures.sort_values("fecha").iloc[-1]["precio_usd_kg"]
        kpis.append({
            "id": "precio_internacional",
            "titulo": "Precio internacional",
            "valor": f"US$ {precio_ultimo:,.2f}",
            "unidad": "USD/kg (último cierre)",
            "detalle": f"Promedio periodo: US$ {precio_intl:,.2f}/kg",
            "disponible": True,
        })
    else:
        kpis.append({
            "id": "precio_internacional",
            "titulo": "Precio internacional",
            "valor": "No disponible",
            "unidad": "USD/kg",
            "detalle": "Sin datos de futuros",
            "disponible": False,
        })
    # --- KPI 6: Producción Nacional ---
    prod_nac = agricola_data.get("produccion_nacional", {})
    # Buscar el año más reciente (2025 o 2024)
    # Preferimos 2025 si existe
    prod_val = prod_nac.get("produccion_2025_tm", 0)
    anio_prod = 2025
    if prod_val == 0:
        prod_val = prod_nac.get("produccion_2024_tm", 0)
        anio_prod = 2024
    
    if prod_val > 0:
        var_pct = prod_nac.get("var_pct", 0)
        sign = "+" if var_pct > 0 else ""
        kpis.append({
            "id": "produccion_nacional",
            "titulo": f"Producción Nacional ({anio_prod})",
            "valor": f"{prod_val:,.0f}",
            "unidad": "toneladas",
            "detalle": f"Variación anual: {sign}{var_pct}%",
            "disponible": True,
        })
    else:
         kpis.append({
            "id": "produccion_nacional",
            "titulo": "Producción Nacional",
            "valor": "No disponible",
            "unidad": "",
            "detalle": "Falta hoja c-18",
            "disponible": False,
        })
    return kpis, warnings


# ---------------------------------------------------------------------------
# Datos para gráficos (agregados mensuales, no series completas en JSON)
# ---------------------------------------------------------------------------

def compute_chart_data(
    df_veritrade: pd.DataFrame,
    df_futures: pd.DataFrame,
    agricola_data: dict,
) -> tuple[dict, list[str]]:
    """Calcula datos agregados para los 3 gráficos.

    Los datos se usan SOLO internamente por charts.py para generar SVG.
    NO se exportan a JSON público.

    Retorna (chart_data_dict, warnings).
    """
    warnings: list[str] = []
    charts: dict = {}

    # --- Chart 1: Evolución mensual de exportaciones ---
    if not df_veritrade.empty:
        monthly = (
            df_veritrade.groupby(["anio", "mes"])
            .agg(
                volumen_kg=("volumen_kg", "sum"),
                valor_fob_usd=("valor_fob_usd", "sum"),
            )
            .reset_index()
            .sort_values(["anio", "mes"])
        )
        monthly["volumen_tm"] = monthly["volumen_kg"] / 1000.0
        monthly["precio_fob_usd_kg"] = monthly.apply(
            lambda r: safe_div(r["valor_fob_usd"], r["volumen_kg"]), axis=1
        )
        monthly["label"] = monthly.apply(
            lambda r: f"{int(r['anio'])}-{int(r['mes']):02d}", axis=1
        )
        charts["monthly_exports"] = monthly
    else:
        warnings.append("Chart1: sin datos de exportaciones mensuales")
        charts["monthly_exports"] = pd.DataFrame()

    # --- Chart 2: Top 10 destinos por valor FOB ---
    if not df_veritrade.empty and "pais_destino" in df_veritrade.columns:
        top_dest = (
            df_veritrade.groupby("pais_destino")
            .agg(
                valor_fob_usd=("valor_fob_usd", "sum"),
                volumen_kg=("volumen_kg", "sum"),
            )
            .sort_values("valor_fob_usd", ascending=False)
            .head(10)
            .reset_index()
        )
        top_dest["volumen_tm"] = top_dest["volumen_kg"] / 1000.0
        charts["top_destinations"] = top_dest
    else:
        warnings.append(
            "Chart2: sin datos de destinos (falta columna pais_destino)"
        )
        charts["top_destinations"] = pd.DataFrame()

    # --- Chart 3: Evolución precio internacional vs FOB ---
    if not df_futures.empty:
        futures_monthly = (
            df_futures.groupby(["anio", "mes"])["precio_usd_kg"]
            .mean()
            .reset_index()
            .sort_values(["anio", "mes"])
        )
        futures_monthly["label"] = futures_monthly.apply(
            lambda r: f"{int(r['anio'])}-{int(r['mes']):02d}", axis=1
        )
        charts["price_evolution"] = futures_monthly
    else:
        warnings.append("Chart3: sin datos de precio internacional")
        charts["price_evolution"] = pd.DataFrame()

    return charts, warnings


# ---------------------------------------------------------------------------
# Insights / Hallazgos
# ---------------------------------------------------------------------------

def generate_insights(
    kpis: list[dict],
    chart_data: dict,
    agricola_data: dict,
) -> list[str]:
    """Genera bullets de hallazgos del mes."""
    insights: list[str] = []

    # Volumen y valor
    for kpi in kpis:
        if kpi["id"] == "volumen_total" and kpi["disponible"]:
            insights.append(
                f"Se exportaron {kpi['valor']} toneladas de café verde "
                f"en el periodo {kpi['detalle']}."
            )
        if kpi["id"] == "valor_fob" and kpi["disponible"]:
            insights.append(
                f"El valor FOB total alcanzó {kpi['valor']}."
            )

    # Precio FOB vs internacional
    fob_kpi = next((k for k in kpis if k["id"] == "precio_fob_promedio"), None)
    intl_kpi = next((k for k in kpis if k["id"] == "precio_internacional"), None)
    if fob_kpi and fob_kpi["disponible"] and intl_kpi and intl_kpi["disponible"]:
        insights.append(
            f"El precio FOB promedio fue {fob_kpi['valor']}/kg, "
            f"mientras que el precio internacional (futuros) cerró en {intl_kpi['valor']}/kg."
        )

    # Top mercado
    top_kpi = next((k for k in kpis if k["id"] == "top_mercados"), None)
    if top_kpi and top_kpi["disponible"] and "desglose" in top_kpi:
        top = top_kpi["desglose"][0]
        insights.append(
            f"{top['pais']} lidera como principal destino con "
            f"{top['participacion_pct']}% del valor FOB exportado."
        )

    # Producción nacional
    prod = agricola_data.get("produccion_nacional", {})
    if prod:
        if prod.get("var_pct") is not None:
            insights.append(
                f"La producción nacional de café pergamino en 2025 fue "
                f"{prod['produccion_2025_tm']:,.0f} toneladas "
                f"({'+' if prod['var_pct'] > 0 else ''}{prod['var_pct']:.1f}% vs 2024)."
            )

    # Tendencia mensual
    monthly = chart_data.get("monthly_exports")
    if monthly is not None and not monthly.empty and len(monthly) >= 2:
        last = monthly.iloc[-1]
        prev = monthly.iloc[-2]
        if prev["volumen_tm"] > 0:
            var = (last["volumen_tm"] - prev["volumen_tm"]) / prev["volumen_tm"] * 100
            direction = "creció" if var > 0 else "disminuyó"
            insights.append(
                f"En {last['label']}, el volumen exportado {direction} "
                f"{abs(var):.1f}% respecto al mes anterior."
            )

    return insights
