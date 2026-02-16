"""
main.py – Orquestador del pipeline de datos del Dashboard Café.

Uso:
    python -m pipeline.main --input-dir data_raw --output-dir site/public
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from .extract_files import load_agricola, load_futures, load_veritrade, locate_files
from .transform import transform_agricola, transform_futures, transform_veritrade
from .metrics import compute_chart_data, compute_kpis, generate_insights
from .charts import generate_all_charts

import pandas as pd


def run(input_dir: str, output_dir: str) -> None:
    """Ejecuta el pipeline completo."""
    all_warnings: list[str] = []
    column_mappings: dict = {}

    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    print("=" * 60)
    print("  Dashboard Café – Pipeline de datos")
    print("=" * 60)

    # ------------------------------------------------------------------
    # 1. LOCALIZAR ARCHIVOS
    # ------------------------------------------------------------------
    print("\n[1/5] Localizando archivos...")
    files, loc_warnings = locate_files(input_dir)
    all_warnings.extend(loc_warnings)

    for source, path in files.items():
        status = f"OK: {path}" if path else "NO ENCONTRADO"
        print(f"  {source}: {status}")

    # ------------------------------------------------------------------
    # 2. EXTRAER Y TRANSFORMAR
    # ------------------------------------------------------------------
    print("\n[2/5] Extrayendo y transformando datos...")

    # Veritrade
    df_veritrade = pd.DataFrame()
    if files["veritrade"]:
        try:
            df_raw, sheet_info, ext_warnings = load_veritrade(files["veritrade"])
            all_warnings.extend(ext_warnings)
            df_veritrade, vt_mapping, tr_warnings = transform_veritrade(df_raw)
            all_warnings.extend(tr_warnings)
            column_mappings["veritrade"] = {
                "file": str(files["veritrade"].name),
                "sheet": sheet_info.get("sheet", ""),
                "header_row": sheet_info.get("header_row", 0),
                "mapping": vt_mapping,
            }
            print(f"  Veritrade: {len(df_veritrade)} registros procesados")
        except Exception as e:
            msg = f"ERROR Veritrade: {e}"
            all_warnings.append(msg)
            print(f"  {msg}")
    else:
        print("  Veritrade: OMITIDO (archivo no encontrado)")
        all_warnings.append(
            "Veritrade: archivo no encontrado. KPIs de exportación no disponibles."
        )

    # Futures
    df_futures = pd.DataFrame()
    if files["futures"]:
        try:
            df_raw_fut, fut_warnings = load_futures(files["futures"])
            all_warnings.extend(fut_warnings)
            df_futures, fut_mapping, tr_warnings = transform_futures(df_raw_fut)
            all_warnings.extend(tr_warnings)
            column_mappings["futures"] = {
                "file": str(files["futures"].name),
                "mapping": fut_mapping,
            }
            print(f"  Futures: {len(df_futures)} registros procesados")
        except Exception as e:
            msg = f"ERROR Futures: {e}"
            all_warnings.append(msg)
            print(f"  {msg}")
    else:
        print("  Futures: OMITIDO (archivo no encontrado)")

    # Agrícola
    agricola_data: dict = {}
    if files["agricola"]:
        try:
            agri_raw, agri_warnings = load_agricola(files["agricola"])
            all_warnings.extend(agri_warnings)
            agricola_data, agri_tr_warnings = transform_agricola(agri_raw)
            all_warnings.extend(agri_tr_warnings)
            column_mappings["agricola"] = {
                "file": str(files["agricola"].name),
                "sheets_used": agri_raw.get("sheets_used", []),
            }
            print(f"  Agrícola: datos procesados")
        except Exception as e:
            msg = f"ERROR Agrícola: {e}"
            all_warnings.append(msg)
            print(f"  {msg}")
    else:
        print("  Agrícola: OMITIDO (archivo no encontrado)")

    # ------------------------------------------------------------------
    # 3. CALCULAR MÉTRICAS
    # ------------------------------------------------------------------
    print("\n[3/5] Calculando KPIs...")
    kpis, kpi_warnings = compute_kpis(df_veritrade, df_futures, agricola_data)
    all_warnings.extend(kpi_warnings)
    for kpi in kpis:
        icon = "✓" if kpi["disponible"] else "✗"
        print(f"  {icon} {kpi['titulo']}: {kpi['valor']}")

    chart_data, chart_warnings = compute_chart_data(
        df_veritrade, df_futures, agricola_data
    )
    all_warnings.extend(chart_warnings)

    insights = generate_insights(kpis, chart_data, agricola_data)
    print(f"\n  Hallazgos generados: {len(insights)}")

    # ------------------------------------------------------------------
    # 4. GENERAR GRÁFICOS SVG (fallback)
    # ------------------------------------------------------------------
    print("\n[4/6] Generando gráficos SVG (fallback)...")
    svg_warnings = generate_all_charts(chart_data, output_path)
    all_warnings.extend(svg_warnings)
    print("  3 SVGs generados en charts/")

    # ------------------------------------------------------------------
    # 5. GENERAR chart_data.json (para gráficos interactivos Chart.js)
    # ------------------------------------------------------------------
    print("\n[5/6] Generando datos para gráficos interactivos...")
    interactive_data = _build_interactive_chart_data(chart_data, agricola_data)
    print(f"  Datasets: {list(interactive_data.keys())}")

    # ------------------------------------------------------------------
    # 6. ESCRIBIR JSONs
    # ------------------------------------------------------------------
    print("\n[6/6] Escribiendo JSONs de salida...")

    # Determinar periodo
    periodo = "Sin datos"
    periodo_corto = "Sin datos"
    if not df_veritrade.empty:
        fmin = df_veritrade["fecha"].min()
        fmax = df_veritrade["fecha"].max()
        periodo = f"{fmin.strftime('%B %Y')} – {fmax.strftime('%B %Y')}"
        periodo_corto = fmax.strftime("%B %Y")

    # meta.json
    meta = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "periodo": periodo,
        "periodo_corto": periodo_corto,
        "column_mappings": column_mappings,
        "warnings": all_warnings,
        "archivos_procesados": {
            k: str(v.name) if v else None for k, v in files.items()
        },
    }
    _write_json(output_path / "meta.json", meta)

    # kpis.json
    _write_json(output_path / "kpis.json", kpis)

    # insights.json
    _write_json(output_path / "insights.json", insights)

    # chart_data.json (datos agregados para gráficos interactivos)
    _write_json(output_path / "chart_data.json", interactive_data)

    print(f"\n  Archivos escritos en: {output_path}")

    # ------------------------------------------------------------------
    # RESUMEN
    # ------------------------------------------------------------------
    error_warnings = [w for w in all_warnings if w.startswith("ERROR")]
    info_warnings = [w for w in all_warnings if not w.startswith("ERROR")]

    print("\n" + "=" * 60)
    if error_warnings:
        print(f"  ERRORES: {len(error_warnings)}")
        for w in error_warnings:
            print(f"    ⚠ {w}")
    print(f"  Warnings: {len(info_warnings)}")
    print("  Pipeline completado.")
    print("=" * 60)


def _build_interactive_chart_data(chart_data: dict, agricola_data: dict) -> dict:
    """Construye datos agregados para gráficos interactivos (Chart.js).

    Solo datos agregados mensuales/por categoría. No series completas.
    """
    result: dict = {}

    # Chart 1: Exportaciones mensuales
    monthly = chart_data.get("monthly_exports")
    if monthly is not None and not monthly.empty:
        result["monthly_exports"] = {
            "labels": monthly["label"].tolist(),
            "volumen_tm": [round(v, 1) for v in monthly["volumen_tm"]],
            "valor_fob_mm": [round(v / 1_000_000, 2) for v in monthly["valor_fob_usd"]],
            "precio_fob_usd_kg": [
                round(v, 2) if pd.notna(v) else None
                for v in monthly.get("precio_fob_usd_kg", [])
            ],
        }

    # Chart 2: Top destinos
    top_dest = chart_data.get("top_destinations")
    if top_dest is not None and not top_dest.empty:
        result["top_destinations"] = {
            "paises": top_dest["pais_destino"].tolist(),
            "valor_fob_mm": [round(v / 1_000_000, 2) for v in top_dest["valor_fob_usd"]],
            "volumen_tm": [round(v, 1) for v in top_dest["volumen_tm"]],
        }

    # Chart 3: Precios
    prices = chart_data.get("price_evolution")
    if prices is not None and not prices.empty:
        result["price_evolution"] = {
            "labels": prices["label"].tolist(),
            "precio_intl_usd_kg": [round(v, 2) for v in prices["precio_usd_kg"]],
        }
        # Agregar precio FOB mensual si disponible
        if monthly is not None and not monthly.empty and "precio_fob_usd_kg" in monthly.columns:
            fob_by_label = {}
            for _, row in monthly.iterrows():
                if pd.notna(row.get("precio_fob_usd_kg")):
                    fob_by_label[row["label"]] = round(row["precio_fob_usd_kg"], 2)
            result["price_evolution"]["precio_fob_usd_kg"] = [
                fob_by_label.get(l) for l in prices["label"]
            ]

    # Chart 4: Producción regional (top 10 regiones 2025)
    top_regs = agricola_data.get("top_regiones_2025", [])
    if top_regs:
        result["produccion_regional"] = {
            "regiones": [r["region"] for r in top_regs],
            "produccion_tm": [round(r["produccion_tm"], 1) for r in top_regs],
        }

    return result


def _write_json(path: Path, data) -> None:
    """Escribe un archivo JSON."""
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2, default=str)


def main():
    parser = argparse.ArgumentParser(description="Pipeline Dashboard Café")
    parser.add_argument(
        "--input-dir", default="data_raw",
        help="Directorio con archivos fuente (default: data_raw)",
    )
    parser.add_argument(
        "--output-dir", default="docs/public",
        help="Directorio de salida (default: docs/public)",
    )
    args = parser.parse_args()
    run(args.input_dir, args.output_dir)


if __name__ == "__main__":
    main()
