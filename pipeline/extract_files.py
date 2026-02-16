"""
extract_files.py – Localiza y carga los 3 archivos fuente.

Busca primero en data_raw/, luego en raíz.
Maneja auto-detección de hoja y skiprows para cada fuente.
"""

from __future__ import annotations

import glob as globmod
import os
from pathlib import Path

import pandas as pd

from .schema import detect_sheet, normalize_colname


# ---------------------------------------------------------------------------
# Patrones de búsqueda por fuente
# ---------------------------------------------------------------------------

FILE_PATTERNS = {
    "veritrade": ["veritrade*caf*.xlsx", "veritrade*.xlsx"],
    "agricola": ["agricola*.xlsx", "midagri*.xlsx"],
    "futures": ["*Coffee*Futures*.csv", "*coffee*futures*.csv", "*coffee*.csv"],
}


def _find_file(base_dirs: list[Path], patterns: list[str]) -> Path | None:
    """Busca un archivo en las dirs dadas, probando cada patrón."""
    for d in base_dirs:
        for pat in patterns:
            matches = sorted(d.glob(pat))
            if matches:
                return matches[0]
    return None


def locate_files(
    input_dir: str,
) -> tuple[dict[str, Path | None], list[str]]:
    """Localiza los 3 archivos fuente.

    Busca en input_dir primero, luego en el directorio padre (raíz del repo).
    Retorna (rutas, warnings).
    """
    input_path = Path(input_dir).resolve()
    root_path = input_path.parent if input_path.name == "data_raw" else input_path
    search_dirs = [input_path]
    if input_path != root_path:
        search_dirs.append(root_path)

    warnings: list[str] = []
    found: dict[str, Path | None] = {}

    for source, patterns in FILE_PATTERNS.items():
        path = _find_file(search_dirs, patterns)
        found[source] = path
        if path is None:
            warnings.append(f"Archivo '{source}' no encontrado en {search_dirs}")
        else:
            warnings.append(f"Archivo '{source}' encontrado: {path}")

    return found, warnings


# ---------------------------------------------------------------------------
# Carga de Veritrade (exportaciones café verde 901119000)
# ---------------------------------------------------------------------------

def load_veritrade(filepath: Path) -> tuple[pd.DataFrame, dict, list[str]]:
    """Carga el Excel de Veritrade detectando la fila de headers correcta.

    Retorna (df, sheet_info, warnings).
    """
    warnings: list[str] = []
    sheet_name, reason = detect_sheet(str(filepath), preferred="Veritrade")
    warnings.append(f"Veritrade: {reason}")

    # Leer sin header para detectar la fila correcta
    raw = pd.read_excel(filepath, sheet_name=sheet_name, header=None, nrows=15)

    header_row = 0
    header_keywords = {"fecha", "exportador", "aduana", "kg_neto", "kg_bruto",
                       "fob", "pais_de_destino", "pais_destino"}
    best_score = 0
    for i in range(min(12, len(raw))):
        row_vals = [normalize_colname(str(v)) for v in raw.iloc[i] if pd.notna(v)]
        # Contar cuántos keywords de header aparecen como valores independientes
        score = sum(
            1 for rv in row_vals
            if any(rv == kw or rv.startswith(kw) for kw in header_keywords)
        )
        if score > best_score:
            best_score = score
            header_row = i

    df = pd.read_excel(
        filepath,
        sheet_name=sheet_name,
        header=header_row,
    )

    if header_row > 0:
        warnings.append(f"Veritrade: headers detectados en fila {header_row}")

    sheet_info = {"sheet": sheet_name, "header_row": header_row}
    return df, sheet_info, warnings


# ---------------------------------------------------------------------------
# Carga de Agrícola (MIDAGRI producción)
# ---------------------------------------------------------------------------

def load_agricola(filepath: Path) -> tuple[dict, list[str]]:
    """Carga datos de café pergamino SOLO desde la hoja c-18 del Excel MIDAGRI.

    La hoja c-18 tiene estructura de paneles lado a lado:
    - Cada panel repite: Región | Años | cultivo1 | cultivo2 | ...
    - El panel que contiene "Café pergamino" está alrededor de cols 38-50
    - Filas: row 3 = headers, row 4-5 = Total Nacional, rows 6+ = regiones
    - Cada región ocupa 2 filas: una para 2024 y otra para 2025

    Retorna (data_dict, warnings).
    """
    warnings: list[str] = []
    xl = pd.ExcelFile(filepath)
    data: dict = {
        "produccion_nacional": {},
        "produccion_regional": {},
        "sheets_used": [],
    }

    SHEET = "c-18"
    if SHEET not in xl.sheet_names:
        warnings.append(
            f"Agrícola: hoja '{SHEET}' no encontrada. "
            f"Hojas disponibles: {xl.sheet_names}. "
            f"KPIs de producción no disponibles."
        )
        return data, warnings

    try:
        df = pd.read_excel(xl, sheet_name=SHEET, header=None)
        warnings.append(f"Agrícola: hoja '{SHEET}' cargada ({df.shape[0]} filas x {df.shape[1]} cols)")
    except Exception as e:
        warnings.append(f"Agrícola: error leyendo '{SHEET}': {e}")
        return data, warnings

    # --- Buscar columna "Café pergamino" ---
    cafe_col = None
    header_row = None
    for row_idx in range(min(10, len(df))):
        for col_idx in range(len(df.columns)):
            val = str(df.iloc[row_idx, col_idx]).strip()
            if "caf" in val.lower() and "pergamino" in val.lower():
                cafe_col = col_idx
                header_row = row_idx
                break
        if cafe_col is not None:
            break

    if cafe_col is None:
        warnings.append(
            "Agrícola: 'Café pergamino' no encontrado en c-18. "
            "KPIs de producción no disponibles."
        )
        return data, warnings

    warnings.append(
        f"Agrícola: 'Café pergamino' encontrado en fila {header_row}, col {cafe_col}"
    )

    # --- Localizar Región y Años del mismo panel ---
    # El panel que contiene café tiene sus propias cols Región/Años
    # Buscar hacia atrás desde cafe_col en la misma fila de header
    region_col = None
    year_col = None
    for c in range(cafe_col - 1, max(-1, cafe_col - 15), -1):
        val = str(df.iloc[header_row, c]).strip().lower()
        if "regi" in val or "depart" in val:
            region_col = c
        if "año" in val or "anos" in val or "anio" in val:
            year_col = c

    if region_col is None or year_col is None:
        warnings.append(
            "Agrícola: no se encontró Región/Años en panel de café. "
            "Buscando por posición relativa..."
        )
        # Fallback: en c-18, el patrón es siempre col+0=Región, col+1=Años
        # Los paneles empiezan cada ~13 columnas. Buscar el inicio del panel.
        for c in range(cafe_col, max(-1, cafe_col - 15), -1):
            sample_vals = [str(df.iloc[r, c]).strip() for r in range(6, min(10, len(df)))]
            if any(len(s) > 3 and s[0].isupper() and not s.replace(".", "").isdigit()
                   for s in sample_vals if s != "nan"):
                region_col = c
                year_col = c + 1
                warnings.append(f"Agrícola: Región detectada en col {c}, Años en col {c+1}")
                break

    if region_col is None or year_col is None:
        warnings.append("Agrícola: imposible detectar Región/Años. Abortando lectura c-18.")
        return data, warnings

    data["sheets_used"].append(SHEET)

    # --- Extraer Total Nacional (rows justo después de header) ---
    for i in range(header_row + 1, min(header_row + 4, len(df))):
        reg_val = str(df.iloc[i, region_col]).strip()
        yr_val = str(df.iloc[i, year_col]).strip()
        cafe_val = df.iloc[i, cafe_col]

        if "total" in reg_val.lower() or "nacional" in reg_val.lower():
            yr_clean = yr_val.replace("p", "").replace("e", "").strip()
            try:
                yr_int = int(float(yr_clean))
                prod = float(cafe_val)
                data["produccion_nacional"][f"produccion_{yr_int}_tm"] = prod
            except (ValueError, TypeError):
                pass
        elif reg_val in ("", "nan") and yr_val not in ("", "nan"):
            # Fila de continuación (solo año, sin nombre de región = sigue Total Nacional)
            yr_clean = yr_val.replace("p", "").replace("e", "").strip()
            try:
                yr_int = int(float(yr_clean))
                prod = float(cafe_val)
                if f"produccion_{yr_int}_tm" not in data["produccion_nacional"]:
                    data["produccion_nacional"][f"produccion_{yr_int}_tm"] = prod
            except (ValueError, TypeError):
                pass

    # Calcular variación
    p24 = data["produccion_nacional"].get("produccion_2024_tm", 0)
    p25 = data["produccion_nacional"].get("produccion_2025_tm", 0)
    if p24 > 0 and p25 > 0:
        data["produccion_nacional"]["var_pct"] = round((p25 - p24) / p24 * 100, 2)

    if data["produccion_nacional"]:
        warnings.append(
            f"Agrícola: producción nacional café = "
            f"{data['produccion_nacional']}"
        )

    # --- Extraer datos regionales ---
    regiones: dict = {}
    current_region = None
    # Data rows start after Total Nacional (approx header_row + 3)
    data_start = header_row + 3
    for i in range(data_start, len(df)):
        reg_val = str(df.iloc[i, region_col]).strip()
        yr_val = str(df.iloc[i, year_col])
        cafe_val = df.iloc[i, cafe_col]

        # Si hay nombre de región, actualizar región actual
        if reg_val and reg_val.lower() not in ("nan", "", "total nacional", "total"):
            current_region = reg_val

        if current_region is None:
            continue

        # Limpiar año
        yr_clean = str(yr_val).replace("p", "").replace("e", "").strip()
        try:
            yr_int = int(float(yr_clean))
        except (ValueError, TypeError):
            continue

        try:
            prod = float(cafe_val)
        except (ValueError, TypeError):
            prod = 0.0

        key = f"{current_region}_{yr_int}"
        regiones[key] = {
            "region": current_region,
            "anio": yr_int,
            "produccion_tm": prod,
        }

    data["produccion_regional"] = regiones
    warnings.append(
        f"Agrícola: {len(regiones)} registros regionales extraídos de c-18"
    )

    return data, warnings


# ---------------------------------------------------------------------------
# Carga de USCoffee Futures (CSV)
# ---------------------------------------------------------------------------

def load_futures(filepath: Path) -> tuple[pd.DataFrame, list[str]]:
    """Carga el CSV de futuros de café.

    Retorna (df, warnings).
    """
    warnings: list[str] = []

    df = pd.read_csv(filepath)
    warnings.append(f"Futures: {len(df)} filas cargadas")

    return df, warnings
