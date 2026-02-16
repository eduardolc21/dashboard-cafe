"""
transform.py – Limpieza, mapeo de columnas y transformación de datos.

Aplica auto-mapeo robusto (schema.py) y genera DataFrames limpios
para cálculo de métricas.
"""

from __future__ import annotations

from typing import Any

import pandas as pd

from .schema import (
    detect_and_convert_price_to_usd_kg,
    normalize_colname,
    resolve_columns,
    validate_month,
    validate_year,
)


# ---------------------------------------------------------------------------
# Transformación de Veritrade (exportaciones)
# ---------------------------------------------------------------------------

def transform_veritrade(
    df: pd.DataFrame,
) -> tuple[pd.DataFrame, dict[str, str], list[str]]:
    """Limpia y mapea el DataFrame de Veritrade.

    Retorna (df_clean, column_mapping, warnings).
    """
    warnings: list[str] = []

    # Filtrar solo partida 901119000 si la columna existe
    try:
        mapping, map_warnings = resolve_columns(
            df,
            required_fields=["fecha", "volumen_kg", "valor_fob_usd"],
            optional_fields=[
                "pais_destino", "precio_unitario_usd_kg", "partida",
                "exportador",
            ],
            source_label="veritrade",
        )
        warnings.extend(map_warnings)
    except ValueError as e:
        raise ValueError(str(e))

    # Filtrar por partida 901119000 si disponible
    if "partida" in mapping:
        col_partida = mapping["partida"]
        # Normalizar la partida a string sin decimales
        df[col_partida] = df[col_partida].astype(str).str.replace(r"\.0$", "", regex=True)
        mask = df[col_partida].str.contains("901119", na=False)
        n_before = len(df)
        df = df[mask].copy()
        n_after = len(df)
        if n_after < n_before:
            warnings.append(
                f"Veritrade: filtrado partida 901119: {n_before} → {n_after} filas"
            )
        if n_after == 0:
            warnings.append(
                "Veritrade: 0 filas después de filtrar partida 901119. "
                "Verificar que el archivo contiene café verde."
            )

    # Crear columnas estandarizadas
    df_clean = pd.DataFrame()

    # Fecha
    col_fecha = mapping["fecha"]
    df_clean["fecha"] = pd.to_datetime(df[col_fecha], errors="coerce")
    df_clean["anio"] = df_clean["fecha"].dt.year
    df_clean["mes"] = df_clean["fecha"].dt.month

    # Volumen
    col_vol = mapping["volumen_kg"]
    df_clean["volumen_kg"] = pd.to_numeric(df[col_vol], errors="coerce").fillna(0)

    # Valor FOB
    col_fob = mapping["valor_fob_usd"]
    df_clean["valor_fob_usd"] = pd.to_numeric(df[col_fob], errors="coerce").fillna(0)

    # País destino (opcional)
    if "pais_destino" in mapping:
        df_clean["pais_destino"] = df[mapping["pais_destino"]].astype(str).str.strip()
    else:
        warnings.append(
            "Veritrade: columna 'pais_destino' no encontrada. "
            "KPIs de Top mercados y Top destinos = 'No disponible: falta desglose por país'"
        )

    # Precio unitario (opcional)
    if "precio_unitario_usd_kg" in mapping:
        df_clean["precio_unitario_usd_kg"] = pd.to_numeric(
            df[mapping["precio_unitario_usd_kg"]], errors="coerce"
        )

    # Exportador (opcional)
    if "exportador" in mapping:
        df_clean["exportador"] = df[mapping["exportador"]].astype(str).str.strip()

    # Eliminar filas con fecha nula
    null_dates = df_clean["fecha"].isna().sum()
    if null_dates > 0:
        warnings.append(f"Veritrade: {null_dates} filas con fecha nula eliminadas")
        df_clean = df_clean.dropna(subset=["fecha"])

    # Validaciones
    warnings.extend(validate_year(df_clean["anio"], "veritrade"))
    warnings.extend(validate_month(df_clean["mes"], "veritrade"))

    return df_clean, mapping, warnings


# ---------------------------------------------------------------------------
# Transformación de Futures (precio internacional)
# ---------------------------------------------------------------------------

def transform_futures(
    df: pd.DataFrame,
) -> tuple[pd.DataFrame, dict[str, str], list[str]]:
    """Limpia y mapea el DataFrame de futuros de café.

    Retorna (df_clean, column_mapping, warnings).
    """
    warnings: list[str] = []

    mapping, map_warnings = resolve_columns(
        df,
        required_fields=["precio_close"],
        optional_fields=["fecha"],
        source_label="futures",
    )
    warnings.extend(map_warnings)

    df_clean = pd.DataFrame()

    # Fecha
    if "fecha" in mapping:
        col_fecha = mapping["fecha"]
        df_clean["fecha"] = pd.to_datetime(df[col_fecha], errors="coerce")
    else:
        # Buscar columna "Date" directamente
        date_cols = [c for c in df.columns if "date" in c.lower()]
        if date_cols:
            df_clean["fecha"] = pd.to_datetime(df[date_cols[0]], errors="coerce")
            mapping["fecha"] = date_cols[0]
        else:
            raise ValueError(
                "Futures: no se encontró columna de fecha. "
                f"Columnas disponibles: {list(df.columns)}"
            )

    # Precio
    col_price = mapping["precio_close"]
    raw_price = df[col_price]

    # Limpiar posibles formatos con comas/texto
    if raw_price.dtype == object:
        raw_price = raw_price.astype(str).str.replace(",", "", regex=False)

    price_series = pd.to_numeric(raw_price, errors="coerce")
    converted, conv_warnings = detect_and_convert_price_to_usd_kg(
        price_series, col_name=col_price
    )
    warnings.extend(conv_warnings)

    df_clean["precio_usd_kg"] = converted
    df_clean["anio"] = df_clean["fecha"].dt.year
    df_clean["mes"] = df_clean["fecha"].dt.month

    # Eliminar nulos
    df_clean = df_clean.dropna(subset=["fecha", "precio_usd_kg"])

    return df_clean, mapping, warnings


# ---------------------------------------------------------------------------
# Transformación de Agrícola (ya viene como dict desde extract)
# ---------------------------------------------------------------------------

def transform_agricola(
    data: dict,
) -> tuple[dict, list[str]]:
    """Procesa datos agrícolas extraídos.

    Retorna (data_limpio, warnings).
    """
    warnings: list[str] = []

    result = {
        "produccion_nacional": data.get("produccion_nacional", {}),
        "top_regiones_2025": [],
    }

    # Extraer top regiones productoras de 2025
    regional = data.get("produccion_regional", {})
    if regional:
        regs_2025 = [
            v for v in regional.values()
            if v.get("anio") == 2025 and v.get("produccion_tm", 0) > 0
        ]
        regs_2025.sort(key=lambda x: x["produccion_tm"], reverse=True)
        result["top_regiones_2025"] = regs_2025[:10]
        warnings.append(
            f"Agrícola: {len(regs_2025)} regiones productoras en 2025"
        )
    else:
        warnings.append(
            "Agrícola: sin datos regionales disponibles"
        )

    return result, warnings
