"""Render the README chart from the exported marts: python -m etl.charts"""
from __future__ import annotations

import duckdb
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter

from etl.pipeline import MART_DIR, ROOT

OUT = ROOT / "images" / "nyc_budget_overview.png"

BLUE, ORANGE = "#257de0", "#f47230"
INK, INK_2, GRID = "#191919", "#666666", "#e6e6e6"
MIN_FY27_BUDGET = 1.5e9  # agencies shown in the growth panel


def _mart(name: str) -> str:
    return f"read_parquet('{MART_DIR / name}.parquet')"


def load_data():
    con = duckdb.connect()
    totals = con.sql(f"""
        SELECT fiscal_year, sum(adopted_amount) / 1e9 AS adopted, sum(modified_amount) / 1e9 AS modified
        FROM {_mart('fact_budget_annual')} WHERE NOT is_intra_city
        GROUP BY 1 ORDER BY 1
    """).fetchall()
    growth = con.sql(f"""
        WITH a AS (
            SELECT d.agency_short_name AS agency,
                   sum(adopted_amount) FILTER (WHERE fiscal_year = 2017) AS fy17,
                   sum(adopted_amount) FILTER (WHERE fiscal_year = 2027) AS fy27
            FROM {_mart('fact_budget_annual')} f
            JOIN {_mart('dim_agency')} d USING (agency_number)
            WHERE NOT is_intra_city GROUP BY 1
        )
        SELECT agency, fy27 / 1e9, 100 * (pow(fy27 / fy17, 0.1) - 1) AS cagr
        FROM a WHERE fy27 >= {MIN_FY27_BUDGET} AND fy17 > 0
        ORDER BY cagr
    """).fetchall()
    return totals, growth


def style(ax):
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color("#bbbbbb")
    ax.tick_params(colors=INK_2, labelsize=9, length=0)


def main() -> None:
    totals, growth = load_data()
    plt.rcParams["font.family"] = "Arial"

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 6), dpi=160,
                                   gridspec_kw={"width_ratios": [1.15, 1], "wspace": 0.55})
    fig.patch.set_facecolor("white")

    # --- Panel 1: city-wide adopted vs modified budget -------------------------
    fy = [r[0] for r in totals]
    adopted = [r[1] for r in totals]
    mod_fy = [r[0] for r in totals if r[2] is not None]
    modified = [r[2] for r in totals if r[2] is not None]

    style(ax1)
    ax1.grid(axis="y", color=GRID, linewidth=0.8)
    ax1.set_axisbelow(True)
    ax1.plot(mod_fy, modified, color=ORANGE, linewidth=2, marker="o", markersize=4,
             markeredgecolor="white", markeredgewidth=1, zorder=3)
    ax1.plot(fy, adopted, color=BLUE, linewidth=2, marker="o", markersize=4,
             markeredgecolor="white", markeredgewidth=1, zorder=4)

    ax1.annotate(f"Adopted\n${adopted[-1]:.1f}B", (fy[-1], adopted[-1]), xytext=(8, -4),
                 textcoords="offset points", fontsize=9, color=INK, va="top", fontweight="bold")
    ax1.annotate(f"Modified\n${modified[-1]:.1f}B", (mod_fy[-1], modified[-1]), xytext=(-6, 10),
                 textcoords="offset points", fontsize=9, color=INK, ha="right", va="bottom",
                 fontweight="bold")
    ax1.annotate(f"${adopted[0]:.1f}B", (fy[0], adopted[0]), xytext=(0, -14),
                 textcoords="offset points", fontsize=9, color=INK_2, ha="center")

    i21 = fy.index(2021)
    gap = modified[mod_fy.index(2021)] - adopted[i21]
    ax1.annotate("", xy=(2021, modified[mod_fy.index(2021)] - 0.6), xytext=(2021, adopted[i21] + 0.6),
                 arrowprops={"arrowstyle": "<->", "color": INK_2, "linewidth": 1})
    ax1.text(2021, adopted[i21] - 2.2,
             f"FY21: ${gap:.1f}B (+{100 * gap / adopted[i21]:.0f}%)\nadded during the year",
             fontsize=8.5, color=INK_2, ha="center", va="top")

    ax1.set_xticks(fy)
    ax1.set_xticklabels([f"FY{str(y)[2:]}" for y in fy], fontsize=8.5)
    ax1.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"${v:.0f}B"))
    ax1.set_ylim(70, 135)
    ax1.set_xlim(fy[0] - 0.5, fy[-1] + 1.6)
    ax1.set_title(r"City-wide budget grew from \$82B to \$126B (FY17–FY27)",
                  loc="left", fontsize=12, fontweight="bold", color=INK, pad=22)
    ax1.text(0, 1.02, "Adopted (June) vs. modified (latest) budget, net of intra-city",
             transform=ax1.transAxes, fontsize=9, color=INK_2)

    # --- Panel 2: growth by agency --------------------------------------------
    style(ax2)
    ax2.spines["bottom"].set_visible(False)
    ax2.grid(axis="x", color=GRID, linewidth=0.8)
    ax2.set_axisbelow(True)

    labels = [f"{a}  ${b:.1f}B" for a, b, _ in growth]
    cagr = [c for _, _, c in growth]
    bars = ax2.barh(labels, cagr, color=BLUE, height=0.62, zorder=3)
    for bar, v in zip(bars, cagr):
        x = bar.get_width()
        ax2.text(x + (0.3 if v >= 0 else -0.3), bar.get_y() + bar.get_height() / 2,
                 f"{v:+.1f}%", va="center", ha="left" if v >= 0 else "right",
                 fontsize=8.5, color=INK)
    ax2.axvline(0, color="#bbbbbb", linewidth=1, zorder=2)
    ax2.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.0f}%"))
    ax2.set_xlim(min(cagr) - 2.5, max(cagr) + 3)
    ax2.tick_params(axis="y", labelsize=8.5, colors=INK)
    ax2.set_title("Health + Hospitals and Homeless Services grew fastest",
                  loc="left", fontsize=12, fontweight="bold", color=INK, pad=22, x=-0.62)
    ax2.text(-0.62, 1.02, f"Annual growth FY17→FY27, agencies with ≥ ${MIN_FY27_BUDGET / 1e9:.1f}B "
             "(FY27 adopted shown)", transform=ax2.transAxes, fontsize=9, color=INK_2)

    fig.text(0.02, 0.015,
             "Source: NYC Open Data, Expense Budget (mwzb-yiwb), OMB publications Apr 2016 – Jun 2026. "
             "Budgeted amounts, not actual spending. Net of intra-city transfers.",
             fontsize=8, color=INK_2)

    fig.subplots_adjust(left=0.05, right=0.97, top=0.86, bottom=0.1)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT, facecolor="white")
    print(f"wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
