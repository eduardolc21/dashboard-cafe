"""
schema.py – Auto-mapeo robusto de columnas y validaciones.

Normaliza nombres de columna, resuelve sinónimos y detecta hojas automáticamente.
"""

from __future__ import annotations

import re
import unicodedata
from typing import Any

import pandas as pd

# ---------------------------------------------------------------------------
# A) Normalización de nombres de columnas
# ---------------------------------------------------------------------------

def normalize_colname(s: str) -> str:
    """Normaliza un nombre de columna:
    - lower
    - elimina tildes/diacríticos
    - reemplaza espacios, guiones, puntos → _
    - colapsa múltiples _
    - elimina caracteres no alfanuméricos/underscore
    """
    s = str(s).lower().strip()
    s = unicodedata.normalize("NFD", s)
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    s = re.sub(r"[\s\-\.]+", "_", s)
    s = re.sub(r"[^a-z0-9_]", "", s)
    s = re.sub(r"_+", "_", s)
    s = s.strip("_")
    return s


# ---------------------------------------------------------------------------
# B) Diccionario de sinónimos por campo lógico
# ---------------------------------------------------------------------------

FIELD_SYNONYMS: dict[str, list[str]] = {
    # --- Campos de tiempo ---
    "anio": [
        "anio", "ano", "year", "yyyy", "campaign_year", "period_year",
        "anos", "anios",
    ],
    "mes": [
        "mes", "month", "mm", "period_month", "n_mes", "mes_num",
        "month_num",
    ],
    "fecha": [
        "fecha", "date", "trade_date", "datetime", "timestamp",
    ],

    # --- Exportaciones (Veritrade) ---
    "volumen_kg": [
        "kg_neto", "volumen_kg", "volumen", "peso_kg", "kg",
        "net_weight_kg", "cantidad_kg", "qty_kg", "quantity_kg",
        "peso_neto_kg", "netweight", "net_weight",
    ],
    "valor_fob_usd": [
        "u_fob_tot", "valor_fob_usd", "fob_usd", "valor_fob", "fob",
        "valor_usd", "usd_fob", "fob_value", "value_usd",
        "valor_fob_us", "valor_fob_us", "fob_us",
    ],
    "pais_destino": [
        "pais_de_destino", "pais_destino", "destino", "pais",
        "country", "country_name", "importer_country",
        "market", "mercado", "dest_country",
    ],
    "precio_unitario_usd_kg": [
        "u_fob_und_1", "precio_unitario", "unit_price",
        "precio_usd_kg", "usd_per_kg", "precio_unit_usdkg",
        "precio_fob_kg", "unitvalue",
    ],
    "partida": [
        "partida_aduanera", "partida", "tariff", "hs_code",
        "codigo_arancelario",
    ],
    "exportador": [
        "exportador", "exporter", "shipper", "empresa",
    ],

    # --- Precio internacional (USCoffee Futures) ---
    "precio_close": [
        "price", "close", "adj_close", "settle", "settlement",
        "last", "precio", "closing_price", "close_price",
    ],

    # --- Precio/mercado nacional (agrícola) ---
    "precio_chacra_s_kg": [
        "precio_chacra", "precio_chacra_s_kg", "precio_productor",
        "precio_en_chacra", "farmgate_price", "precio_finca",
        "precio_origen", "s_kg", "precio_soles_kg", "precio_s_kg",
    ],
    "region": [
        "region", "departamento", "depto", "department", "zona",
        "area", "ubigeo_region", "region_nombre",
    ],
    "produccion_tm": [
        "produccion_tm", "produccion_tn", "produccion", "production_t",
        "toneladas", "tm", "tn", "ton", "tons", "volume_tons",
    ],
}


# ---------------------------------------------------------------------------
# C) Resolución de columnas
# ---------------------------------------------------------------------------

def _score_candidate(norm_col: str, pattern: str) -> tuple[int, int]:
    """Devuelve (prioridad, longitud) – menor = mejor."""
    if norm_col == pattern:
        return (0, len(norm_col))
    if pattern in norm_col:
        return (1, len(norm_col))
    if norm_col in pattern:
        return (2, len(norm_col))
    return (99, len(norm_col))


def resolve_columns(
    df: pd.DataFrame,
    required_fields: list[str],
    optional_fields: list[str] | None = None,
    source_label: str = "unknown",
) -> tuple[dict[str, str], list[str]]:
    """Mapea campos lógicos → columnas reales del DataFrame.

    Retorna:
        mapping: {campo_lógico: columna_original}
        warnings: lista de advertencias
    """
    optional_fields = optional_fields or []
    warnings: list[str] = []
    mapping: dict[str, str] = {}

    norm_to_orig: dict[str, str] = {}
    for col in df.columns:
        n = normalize_colname(str(col))
        if n:
            norm_to_orig[n] = str(col)

    all_fields = required_fields + optional_fields

    for field in all_fields:
        synonyms = FIELD_SYNONYMS.get(field, [field])
        candidates: list[tuple[tuple[int, int], str, str]] = []

        for norm_col, orig_col in norm_to_orig.items():
            for syn in synonyms:
                score = _score_candidate(norm_col, syn)
                if score[0] < 99:
                    candidates.append((score, norm_col, orig_col))
                    break

        if not candidates:
            if field in required_fields:
                raise ValueError(
                    f"[{source_label}] Columna requerida '{field}' no encontrada. "
                    f"Sinónimos buscados: {synonyms}. "
                    f"Columnas disponibles (normalizadas): {sorted(norm_to_orig.keys())}"
                )
            continue

        candidates.sort(key=lambda x: x[0])

        best = candidates[0]
        mapping[field] = best[2]

        if len(candidates) > 1 and candidates[0][0] == candidates[1][0]:
            w = (
                f"[{source_label}] Ambigüedad en campo '{field}': "
                f"candidatos {[c[2] for c in candidates[:3]]}; "
                f"elegido '{best[2]}'"
            )
            warnings.append(w)

    return mapping, warnings


# ---------------------------------------------------------------------------
# D) Auto-detección de hoja (Excel)
# ---------------------------------------------------------------------------

def detect_sheet(filepath: str, preferred: str = "data") -> tuple[str, str]:
    """Detecta la mejor hoja de un Excel.

    Retorna (nombre_hoja, motivo).
    """
    xl = pd.ExcelFile(filepath)
    sheets = xl.sheet_names

    for s in sheets:
        if s.lower() == preferred.lower():
            return s, f"Hoja '{s}' encontrada (preferida)"

    return sheets[0], f"Hoja preferida '{preferred}' no existe; usando primera: '{sheets[0]}'"


# ---------------------------------------------------------------------------
# E) Conversión de unidades
# ---------------------------------------------------------------------------

LB_TO_KG = 0.45359237


def detect_and_convert_price_to_usd_kg(
    values: pd.Series,
    col_name: str = "",
) -> tuple[pd.Series, list[str]]:
    """Detecta si los precios son USD/lb o cents/lb y convierte a USD/kg.

    Heurística:
    - Si mediana > 50 → probablemente cents/lb → dividir por 100 y luego por LB_TO_KG
    - Si mediana entre 0.5 y 50 → probablemente USD/lb → dividir por LB_TO_KG
    - Si mediana > 0 y < 0.5 → probablemente ya USD/kg (poco probable para café)

    Retorna (serie_convertida, warnings).
    """
    warnings: list[str] = []
    clean = pd.to_numeric(values, errors="coerce").dropna()

    if clean.empty:
        warnings.append("Precio internacional: sin valores numéricos válidos")
        return values, warnings

    median = clean.median()

    if median > 50:
        factor = 100 * LB_TO_KG
        converted = pd.to_numeric(values, errors="coerce") / factor
        warnings.append(
            f"Precio internacional (col '{col_name}'): mediana={median:.2f}, "
            f"detectado como cents/lb → convertido a USD/kg (÷{factor:.4f})"
        )
        return converted, warnings

    if median > 0.5:
        converted = pd.to_numeric(values, errors="coerce") / LB_TO_KG
        warnings.append(
            f"Precio internacional (col '{col_name}'): mediana={median:.2f}, "
            f"detectado como USD/lb → convertido a USD/kg (÷{LB_TO_KG:.7f})"
        )
        return converted, warnings

    warnings.append(
        f"Precio internacional (col '{col_name}'): mediana={median:.4f}, "
        f"asumido ya en USD/kg (sin conversión)"
    )
    return pd.to_numeric(values, errors="coerce"), warnings


# ---------------------------------------------------------------------------
# F) Validaciones mínimas
# ---------------------------------------------------------------------------

def validate_year(series: pd.Series, label: str = "") -> list[str]:
    warnings: list[str] = []
    non_null = series.dropna()
    if non_null.empty:
        return warnings
    try:
        years = non_null.astype(int)
        bad = years[(years < 1990) | (years > 2100)]
        if len(bad) > 0:
            warnings.append(
                f"[{label}] {len(bad)} valores de año fuera de rango [1990-2100]"
            )
    except (ValueError, TypeError):
        warnings.append(f"[{label}] Columna año contiene valores no enteros")
    return warnings


def validate_month(series: pd.Series, label: str = "") -> list[str]:
    warnings: list[str] = []
    non_null = series.dropna()
    if non_null.empty:
        return warnings
    try:
        months = non_null.astype(int)
        bad = months[(months < 1) | (months > 12)]
        if len(bad) > 0:
            warnings.append(
                f"[{label}] {len(bad)} valores de mes fuera de rango [1-12]"
            )
    except (ValueError, TypeError):
        warnings.append(f"[{label}] Columna mes contiene valores no enteros")
    return warnings


def dedup_monthly(
    df: pd.DataFrame,
    year_col: str,
    month_col: str,
    sum_cols: list[str],
    label: str = "",
) -> tuple[pd.DataFrame, list[str]]:
    """Agrupa duplicados por año+mes, sumando las columnas indicadas."""
    warnings: list[str] = []
    before = len(df)
    agg_dict = {c: "sum" for c in sum_cols if c in df.columns}
    # Mantener la primera fila para columnas no sumadas
    other_cols = [c for c in df.columns if c not in sum_cols
                  and c != year_col and c != month_col]
    for c in other_cols:
        agg_dict[c] = "first"

    grouped = df.groupby([year_col, month_col], as_index=False).agg(agg_dict)
    after = len(grouped)

    if after < before:
        warnings.append(
            f"[{label}] {before - after} filas duplicadas por año+mes "
            f"agrupadas (sumando volumen/FOB)"
        )
    return grouped, warnings
