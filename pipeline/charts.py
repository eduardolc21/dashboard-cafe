"""
charts.py – Genera los 3 gráficos SVG del dashboard.

Usa matplotlib con estilo personalizado (paleta café).
Los SVG se guardan en site/public/charts/.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import pandas as pd

# ---------------------------------------------------------------------------
# Paleta de colores (café)
# ---------------------------------------------------------------------------

COLORS = {
    "primary": "#6F4E37",       # café oscuro
    "secondary": "#A0522D",     # sienna
    "accent": "#D2691E",        # chocolate
    "light": "#DEB887",         # burlywood
    "bg": "#FFF8F0",            # crema
    "text": "#3E2723",          # marrón oscuro
    "grid": "#E0D5C8",          # beige grid
    "green": "#2E7D32",         # verde para positivo
    "red": "#C62828",           # rojo para negativo
    "blue": "#1565C0",          # azul para precio intl
}

BAR_PALETTE = [
    "#6F4E37", "#A0522D", "#D2691E", "#CD853F", "#DEB887",
    "#8B4513", "#D2B48C", "#BC8F8F", "#F4A460", "#DAA520",
]


def _setup_style():
    """Configura estilo global de matplotlib."""
    plt.rcParams.update({
        "figure.facecolor": COLORS["bg"],
        "axes.facecolor": COLORS["bg"],
        "axes.edgecolor": COLORS["grid"],
        "axes.labelcolor": COLORS["text"],
        "xtick.color": COLORS["text"],
        "ytick.color": COLORS["text"],
        "text.color": COLORS["text"],
        "font.family": "sans-serif",
        "font.size": 10,
        "axes.grid": True,
        "grid.color": COLORS["grid"],
        "grid.alpha": 0.5,
    })


# ---------------------------------------------------------------------------
# Chart 1: Evolución mensual de exportaciones
# ---------------------------------------------------------------------------

def chart_monthly_exports(
    df: pd.DataFrame,
    output_path: Path,
) -> list[str]:
    """Gráfico de barras + línea: volumen mensual (barras) y precio FOB (línea)."""
    warnings: list[str] = []

    if df.empty:
        warnings.append("Chart1: sin datos, generando placeholder")
        _placeholder_svg(output_path, "Evolución mensual\n(sin datos disponibles)")
        return warnings

    _setup_style()
    fig, ax1 = plt.subplots(figsize=(12, 5))

    x = range(len(df))
    labels = df["label"].tolist()

    # Barras: volumen
    bars = ax1.bar(
        x, df["volumen_tm"], color=COLORS["primary"], alpha=0.8,
        label="Volumen (TM)", width=0.7,
    )
    ax1.set_xlabel("Mes")
    ax1.set_ylabel("Volumen (toneladas)", color=COLORS["primary"])
    ax1.tick_params(axis="y", labelcolor=COLORS["primary"])
    ax1.set_xticks(x)
    ax1.set_xticklabels(labels, rotation=45, ha="right", fontsize=8)
    ax1.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:,.0f}"))

    # Línea: precio FOB
    if "precio_fob_usd_kg" in df.columns and df["precio_fob_usd_kg"].notna().any():
        ax2 = ax1.twinx()
        ax2.plot(
            x, df["precio_fob_usd_kg"], color=COLORS["accent"],
            marker="o", markersize=4, linewidth=2, label="Precio FOB (USD/kg)",
        )
        ax2.set_ylabel("Precio FOB (USD/kg)", color=COLORS["accent"])
        ax2.tick_params(axis="y", labelcolor=COLORS["accent"])

    ax1.set_title("Exportaciones mensuales de café verde", fontsize=13, fontweight="bold")

    # Leyenda combinada
    lines1, labels1 = ax1.get_legend_handles_labels()
    if "precio_fob_usd_kg" in df.columns:
        lines2, labels2 = ax2.get_legend_handles_labels()
        ax1.legend(lines1 + lines2, labels1 + labels2, loc="upper left", fontsize=8)
    else:
        ax1.legend(loc="upper left", fontsize=8)

    fig.tight_layout()
    fig.savefig(output_path, format="svg", bbox_inches="tight")
    plt.close(fig)

    return warnings


# ---------------------------------------------------------------------------
# Chart 2: Top 10 destinos por valor FOB
# ---------------------------------------------------------------------------

def chart_top_destinations(
    df: pd.DataFrame,
    output_path: Path,
) -> list[str]:
    """Gráfico de barras horizontales: top destinos por valor FOB."""
    warnings: list[str] = []

    if df.empty:
        warnings.append("Chart2: sin datos de destinos, generando placeholder")
        _placeholder_svg(output_path, "Top destinos\n(sin desglose por país)")
        return warnings

    _setup_style()
    fig, ax = plt.subplots(figsize=(10, 6))

    # Ordenar de menor a mayor para que el top quede arriba
    df_sorted = df.sort_values("valor_fob_usd", ascending=True)
    n = len(df_sorted)
    colors = BAR_PALETTE[:n][::-1]

    y_pos = range(n)
    fob_millions = df_sorted["valor_fob_usd"] / 1_000_000

    bars = ax.barh(
        y_pos, fob_millions, color=colors, edgecolor="white", height=0.7
    )
    ax.set_yticks(y_pos)
    ax.set_yticklabels(df_sorted["pais_destino"], fontsize=9)
    ax.set_xlabel("Valor FOB (millones USD)")
    ax.set_title(
        "Top 10 destinos de exportación por valor FOB",
        fontsize=13, fontweight="bold",
    )
    ax.xaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"${v:,.1f}M"))

    # Etiquetas en las barras
    for bar, val in zip(bars, fob_millions):
        ax.text(
            bar.get_width() + fob_millions.max() * 0.01,
            bar.get_y() + bar.get_height() / 2,
            f"${val:,.1f}M",
            va="center", fontsize=8, color=COLORS["text"],
        )

    fig.tight_layout()
    fig.savefig(output_path, format="svg", bbox_inches="tight")
    plt.close(fig)

    return warnings


# ---------------------------------------------------------------------------
# Chart 3: Evolución de precio internacional vs FOB
# ---------------------------------------------------------------------------

def chart_price_evolution(
    df_futures: pd.DataFrame,
    df_monthly_exports: pd.DataFrame,
    output_path: Path,
) -> list[str]:
    """Líneas: precio internacional (futuros) y precio FOB mensual."""
    warnings: list[str] = []

    if df_futures.empty:
        warnings.append("Chart3: sin datos de precio, generando placeholder")
        _placeholder_svg(output_path, "Evolución de precios\n(sin datos disponibles)")
        return warnings

    _setup_style()
    fig, ax = plt.subplots(figsize=(12, 5))

    # Precio internacional
    ax.plot(
        range(len(df_futures)),
        df_futures["precio_usd_kg"],
        color=COLORS["blue"], linewidth=2,
        label="Precio internacional (futuros, USD/kg)",
        marker="", linestyle="-",
    )
    labels_intl = df_futures["label"].tolist()

    # Precio FOB mensual superpuesto
    if not df_monthly_exports.empty and "precio_fob_usd_kg" in df_monthly_exports.columns:
        # Alinear por label (año-mes)
        fob_data = df_monthly_exports[
            df_monthly_exports["precio_fob_usd_kg"].notna()
        ].copy()
        if not fob_data.empty:
            # Mapear labels de FOB a posiciones del eje x de futuros
            label_to_idx = {l: i for i, l in enumerate(labels_intl)}
            fob_x = []
            fob_y = []
            for _, row in fob_data.iterrows():
                if row["label"] in label_to_idx:
                    fob_x.append(label_to_idx[row["label"]])
                    fob_y.append(row["precio_fob_usd_kg"])
            if fob_x:
                ax.plot(
                    fob_x, fob_y,
                    color=COLORS["accent"], linewidth=2,
                    marker="o", markersize=5,
                    label="Precio FOB exportación (USD/kg)",
                )

    # Eje X
    step = max(1, len(labels_intl) // 12)
    tick_positions = list(range(0, len(labels_intl), step))
    ax.set_xticks(tick_positions)
    ax.set_xticklabels(
        [labels_intl[i] for i in tick_positions],
        rotation=45, ha="right", fontsize=8,
    )

    ax.set_ylabel("Precio (USD/kg)")
    ax.set_title(
        "Evolución del precio del café: internacional vs FOB exportación",
        fontsize=13, fontweight="bold",
    )
    ax.legend(loc="upper left", fontsize=9)
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"${v:.2f}"))

    fig.tight_layout()
    fig.savefig(output_path, format="svg", bbox_inches="tight")
    plt.close(fig)

    return warnings


# ---------------------------------------------------------------------------
# Placeholder SVG
# ---------------------------------------------------------------------------

def _placeholder_svg(output_path: Path, text: str):
    """Genera un SVG placeholder cuando no hay datos."""
    _setup_style()
    fig, ax = plt.subplots(figsize=(10, 5))
    ax.text(
        0.5, 0.5, text,
        transform=ax.transAxes, ha="center", va="center",
        fontsize=16, color=COLORS["secondary"],
    )
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    fig.savefig(output_path, format="svg", bbox_inches="tight")
    plt.close(fig)


# ---------------------------------------------------------------------------
# Generador principal
# ---------------------------------------------------------------------------

def generate_all_charts(
    chart_data: dict,
    output_dir: Path,
) -> list[str]:
    """Genera los 3 SVGs en output_dir/charts/."""
    warnings: list[str] = []
    charts_dir = output_dir / "charts"
    charts_dir.mkdir(parents=True, exist_ok=True)

    # Chart 1
    w = chart_monthly_exports(
        chart_data.get("monthly_exports", pd.DataFrame()),
        charts_dir / "chart_exportaciones_mensuales.svg",
    )
    warnings.extend(w)

    # Chart 2
    w = chart_top_destinations(
        chart_data.get("top_destinations", pd.DataFrame()),
        charts_dir / "chart_top_destinos.svg",
    )
    warnings.extend(w)

    # Chart 3
    w = chart_price_evolution(
        chart_data.get("price_evolution", pd.DataFrame()),
        chart_data.get("monthly_exports", pd.DataFrame()),
        charts_dir / "chart_precios.svg",
    )
    warnings.extend(w)

    return warnings
