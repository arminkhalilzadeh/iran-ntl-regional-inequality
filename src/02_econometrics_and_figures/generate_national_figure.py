"""
Generate the 2-panel National-Level NTL-GDP Validation Figure (1371-1402 SH, N=32)
for the Advisor Progress Presentation.
"""
import os
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

plt.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["DejaVu Sans", "Arial"],
    "font.size": 11.5,
    "axes.titlesize": 13,
    "axes.titleweight": "bold",
    "axes.labelsize": 11.5,
    "xtick.labelsize": 10.5,
    "ytick.labelsize": 10.5,
    "legend.fontsize": 9.8,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "figure.facecolor": "white",
    "axes.facecolor": "white",
    "savefig.facecolor": "white",
    "savefig.bbox": "tight",
})

ROOT = Path(os.environ.get("THESIS_ROOT", r"c:\Users\ars\Desktop\Econ\Thesis"))
DATA_CSV = ROOT / "My_thesis/Data/Master_Panel/National_Annual_NTL_GDP_1371_1402.csv"
OUT_PNG = ROOT / "Presentation/Advisor_Update_Dec2026/figures/fig03b_national_ntl_gdp_1371_1402.png"

NAVY = "#1f3a60"
TEAL = "#1b9e77"
CORAL = "#d95f02"
SLATE = "#5c6b73"
GOLD = "#c88a00"


def ols_fit_ci(x, y):
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    n = len(x)
    xm, ym = x.mean(), y.mean()
    sxx = np.sum((x - xm) ** 2)
    b1 = np.sum((x - xm) * (y - ym)) / sxx
    b0 = ym - b1 * xm
    resid = y - (b0 + b1 * x)
    s2 = np.sum(resid ** 2) / (n - 2)
    xg = np.linspace(x.min(), x.max(), 200)
    yh = b0 + b1 * xg
    ci = 1.96 * np.sqrt(s2 * (1.0 / n + ((xg - xm) ** 2) / sxx))
    return xg, yh, yh - ci, yh + ci


def main():
    df = pd.read_csv(DATA_CSV)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.2, 4.9), dpi=300)
    plt.subplots_adjust(wspace=0.25)

    # ---- Panel A: Indexed Time Series (1371 = 100) ----
    y_sh = df["Year_SH"].values
    idx_nonmining = 100.0 * df["VA_NonMining"] / df["VA_NonMining"].iloc[0]
    idx_total = 100.0 * df["VA_Basic"] / df["VA_Basic"].iloc[0]
    idx_ntl = 100.0 * df["NTL_mask10km"] / df["NTL_mask10km"].iloc[0]

    # Shade pre-provincial backcasting decade (1371-1382)
    ax1.axvspan(1371, 1383, color="#e8eef5", alpha=0.65, zorder=0)
    ax1.axvline(1383, color=SLATE, linestyle="--", linewidth=1.1, zorder=1)
    ax1.axvline(1392, color=GOLD, linestyle=":", linewidth=1.3, zorder=1)

    ax1.plot(y_sh, idx_nonmining, color=TEAL, linewidth=2.4, marker="o", markersize=4.2,
             label="Non-Mining Real GDP (Basic Prices)")
    ax1.plot(y_sh, idx_total, color=NAVY, linewidth=2.0, linestyle="--", marker="s", markersize=3.5,
             label="Total Real GDP (Basic Prices)")
    ax1.plot(y_sh, idx_ntl, color=CORAL, linewidth=2.3, marker="^", markersize=4.5,
             label="National NTL (10 km Flare-Masked)")

    ax1.text(1376.8, 255, "Backcast Window\n(No Prov. GDP)", ha="center", va="center",
             fontsize=9.0, color=NAVY, fontweight="bold")
    ax1.text(1392.4, 118, "VIIRS\nLink (1392)", ha="left", va="bottom",
             fontsize=8.8, color=GOLD, fontweight="bold")

    ax1.set_title("A. Long-Run National Co-Movement (1371 = 100)")
    ax1.set_xlabel("Iranian Solar Year (SH)")
    ax1.set_ylabel("Index (1371 SH = 100)")
    ax1.set_xlim(1370.5, 1402.8)
    ax1.set_ylim(85, 485)
    ax1.grid(True, linestyle=":", alpha=0.35)
    ax1.legend(loc="upper left", frameon=True, facecolor="white", framealpha=0.92, edgecolor="#cccccc")

    # ---- Panel B: Log-Log Scatter (Non-Mining GDP vs 10km Masked NTL) ----
    x = df["ln_ntl_mask10km"].values
    y = df["ln_va_nonmining"].values
    is_dmsp = df["Year_SH"] <= 1391
    is_viirs = df["Year_SH"] >= 1392

    xg, yh, lo, hi = ols_fit_ci(x, y)
    ax2.fill_between(xg, lo, hi, color=TEAL, alpha=0.14, zorder=1)
    ax2.plot(xg, yh, color=NAVY, linewidth=2.1, zorder=2, label="Log-Log OLS Fit (N = 32)")

    ax2.scatter(x[is_dmsp], y[is_dmsp], color=TEAL, edgecolor="white", linewidth=0.7,
                s=64, zorder=3, label="DMSP Era (1371–1391, n = 21)")
    ax2.scatter(x[is_viirs], y[is_viirs], color=CORAL, edgecolor="white", linewidth=0.7,
                marker="D", s=60, zorder=4, label="VIIRS Era (1392–1402, n = 11)")

    # Label a few anchor years clearly
    for yr, dx, dy in [(1371, 0.04, -0.05), (1383, -0.20, 0.03), (1392, 0.05, -0.08), (1402, -0.08, -0.08)]:
        row = df[df["Year_SH"] == yr].iloc[0]
        ax2.annotate(str(yr), (row["ln_ntl_mask10km"], row["ln_va_nonmining"]),
                     xytext=(row["ln_ntl_mask10km"] + dx, row["ln_va_nonmining"] + dy),
                     fontsize=9.0, color="#333333", fontweight="bold")

    box_text = (
        "National Time-Series Estimates (1371–1402)\n"
        "• Log-Log:  β = 0.801*** (SE = 0.036),  R² = 0.949\n"
        "• + Trend:  β = 0.588*** (SE = 0.144),  R² = 0.953\n"
        "• Pre-1383 (n = 12): β = 0.638***,  R² = 0.929"
    )
    ax2.text(0.03, 0.96, box_text, transform=ax2.transAxes, va="top", ha="left",
             fontsize=9.1, family="sans-serif",
             bbox=dict(boxstyle="round,pad=0.45", facecolor="#f7f9fc", edgecolor=NAVY, linewidth=0.9))

    ax2.set_title("B. National Non-Mining GDP vs. Flare-Masked NTL")
    ax2.set_xlabel("log(National NTL, 10 km Flare-Masked)")
    ax2.set_ylabel("log(National Non-Mining Real GDP, Base 1400)")
    ax2.grid(True, linestyle=":", alpha=0.35)
    ax2.legend(loc="lower right", frameon=True, facecolor="white", framealpha=0.92, edgecolor="#cccccc")

    fig.savefig(OUT_PNG, dpi=300)
    plt.close(fig)
    print(f"Saved: {OUT_PNG}")


if __name__ == "__main__":
    main()
