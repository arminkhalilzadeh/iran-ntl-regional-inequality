"""
Step 4C (Carbon Pipeline): Publication-Grade Figures (300 DPI) & Master Excel Workbook
======================================================================================
Reads all verified CSV & Stata-exported tables in Carbon/Data/ and generates:
  1. Six multi-panel 300-DPI diagnostic & thesis figures in Carbon/Figures/:
       - Fig1_Urban_GE_Alpha_and_Definitions_2012_2024.png
       - Fig2_Provincial_Windows_Methods_30vs31.png
       - Fig3_Backcast_1371_1403_Horizons_and_1379_Validation.png
       - Fig4_Trend_Selection_Diagnostics_Seam_and_Tracking.png
       - Fig5_Selected_Trends_vs_HIES_Individual_Gini.png
       - Fig6_Provincial_GE_Alpha_Spectrum_1371_1403.png
  2. Unified multi-sheet Excel master workbook in Carbon/Data/:
       - Carbon_Master_Spatial_Inequality_Outputs.xlsx
"""
import os
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

CARBON_DIR = Path(os.environ.get("THESIS_ROOT", r"c:\Users\ars\Desktop\Econ\Thesis")) / "Carbon"
DATA_DIR = CARBON_DIR / "Data"
FIG_DIR = CARBON_DIR / "Figures"
TAB_DIR = CARBON_DIR / "Tables"
FIG_DIR.mkdir(parents=True, exist_ok=True)
TAB_DIR.mkdir(parents=True, exist_ok=True)

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 10.5,
    "axes.titlesize": 11.5,
    "axes.titleweight": "bold",
    "axes.labelsize": 10.5,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "grid.alpha": 0.23,
    "grid.linestyle": "--",
    "legend.frameon": True,
    "legend.framealpha": 0.93,
    "legend.edgecolor": "#CBD5E1",
    "figure.dpi": 300,
    "savefig.dpi": 300,
    "savefig.bbox": "tight",
})

C_NAVY = "#1B365D"
C_TEAL = "#0D9488"
C_CRIM = "#B91C1C"
C_AMBER = "#D97706"
C_PURPLE = "#6D28D9"
C_SLATE = "#475569"
C_BLUE = "#2563EB"
C_GREEN = "#15803D"


def zscore(s):
    return (s - s.mean()) / s.std()


def main():
    df30 = pd.read_csv(DATA_DIR / "Provincial_Panel_30provs_1371_1403.csv")
    df31 = pd.read_csv(DATA_DIR / "Provincial_Panel_31provs_1371_1403.csv")
    urb = pd.read_csv(DATA_DIR / "Urban_Inequality_AllVariants_GE_1391_1403.csv")
    prov_ineq = pd.read_csv(DATA_DIR / "Provincial_Inequality_AllTrends_GE_1371_1403.csv")
    eval_df = pd.read_csv(DATA_DIR / "Provincial_Trends_Evaluation_Matrix.csv")
    g28 = pd.read_csv(DATA_DIR / "Historical_28Units_Inequality_Check_1379_1402.csv")
    oos_suite = pd.read_csv(DATA_DIR / "Provincial_OOS_Validation_Suite.csv")
    py_models = pd.read_csv(DATA_DIR / "Provincial_Calibration_Models_Summary.csv")
    st_cal = pd.read_csv(DATA_DIR / "Stata_Calibration_Results.csv")
    st_comov = pd.read_csv(DATA_DIR / "Stata_HIES_Comovement_Results.csv")
    ts_sel = pd.read_csv(DATA_DIR / "Selected_Trends_vs_HIES_Master_1371_1403.csv")

    piv_g = prov_ineq.pivot(index="Year_SH", columns="Trend_ID", values="Weighted_Gini")

    # =========================================================================
    # FIGURE 1: Urban Satellite-Defined Cities — Definitions, Flare Mask & GE(alpha)
    # =========================================================================
    fig, axes = plt.subplots(2, 2, figsize=(13.5, 9.5))
    u_clean = urb[urb["Year_SH"] >= 1392].copy()  # 2013-2024 clean VIIRS

    # (a) 4 City Definitions under 10km Static Mask
    ax = axes[0, 0]
    for (bmod, thr), lbl, col, ls in [
        (("Fixed_2018", 5), "Fixed 2018, T=5 (1,649 cities, Primary)", C_NAVY, "-"),
        (("Fixed_2018", 3), "Fixed 2018, T=3 (2,410 cities)", C_TEAL, "--"),
        (("Dynamic", 5),    "Dynamic Annual, T=5", C_AMBER, "-."),
        (("Dynamic", 3),    "Dynamic Annual, T=3", C_PURPLE, ":"),
    ]:
        s = u_clean[(u_clean["Mask_Regime"] == "mask10km") & (u_clean["Boundary_Model"] == bmod) & (u_clean["Threshold"] == thr)]
        ax.plot(s["Year_SH"], s["Weighted_Gini"], label=lbl, color=col, ls=ls, lw=2.1, marker="o", ms=3.8)
    ax.set_title("(a) Urban Weighted Gini Across 4 City Definitions (10km Masked)")
    ax.set_xlabel("Solar Hijri Year (1392–1403 / 2013–2024)")
    ax.set_ylabel("Population-Weighted Gini")
    ax.legend(fontsize=8.3)

    # (b) Flare-Masking Regimes at Fixed 2018, T=5
    ax = axes[0, 1]
    for mreg, lbl, col, ls in [
        ("unmasked",     "Unmasked VIIRS (+92 flare pseudo-cities)", C_CRIM, "--"),
        ("mask10km",     "Static 10 km Mask (Primary)", C_NAVY, "-"),
        ("mask10km_dyn", "Dynamic Annual 10 km Mask (BCM>0)", C_TEAL, "-."),
        ("mask5km",      "Static 5 km Mask", C_AMBER, ":"),
    ]:
        s = u_clean[(u_clean["Mask_Regime"] == mreg) & (u_clean["Boundary_Model"] == "Fixed_2018") & (u_clean["Threshold"] == 5)]
        ax.plot(s["Year_SH"], s["Weighted_Gini"], label=lbl, color=col, ls=ls, lw=2.1, marker="s", ms=3.5)
    ax.set_title("(b) Gas-Flare Masking Impact (Fixed 2018, T=5)")
    ax.set_xlabel("Solar Hijri Year (1392–1403)")
    ax.set_ylabel("Population-Weighted Gini")
    ax.legend(fontsize=8.3)

    # (c) Full GE(alpha) Spectrum (Normalized 1392 = 100) for Fixed 2018, T=5, mask10km
    ax = axes[1, 0]
    s_prim = u_clean[(u_clean["Mask_Regime"] == "mask10km") & (u_clean["Boundary_Model"] == "Fixed_2018") & (u_clean["Threshold"] == 5)].sort_values("Year_SH")
    for col_ge, lbl, clr, ls in [
        ("GE_m1",        "GE(-1) [Bottom-Tail Sensitive]", C_PURPLE, ":"),
        ("GE_0_MLD",     "GE(0) = MLD [Middle/Broad]", C_TEAL, "-"),
        ("GE_0p5",       "GE(0.5) [Symmetric]", C_GREEN, "--"),
        ("GE_1_Theil",   "GE(1) = Theil T [Upper-Middle]", C_AMBER, "-."),
        ("Weighted_Gini","Weighted Gini [Rank-Weighted]", C_NAVY, "-"),
    ]:
        vals = s_prim[col_ge].values
        ax.plot(s_prim["Year_SH"], 100.0 * vals / vals[0], label=lbl, color=clr, ls=ls, lw=2.0, marker="o", ms=3.5)
    ax.set_title("(c) Urban GE(alpha) Spectrum (Fixed T5, 10km; 1392 = 100)")
    ax.set_xlabel("Solar Hijri Year (1392–1403)")
    ax.set_ylabel("Index (1392 = 100)")
    ax.legend(fontsize=8.2)

    # (d) Top-Tail GE(2) Raw vs 99th-Percentile Winsorized
    ax = axes[1, 1]
    ax.plot(s_prim["Year_SH"], s_prim["GE_2"], label="Raw GE(2) = 0.5*CV^2 (2022 industrial cluster spike)", color=C_CRIM, ls="--", lw=2.0, marker="^", ms=4)
    ax.plot(s_prim["Year_SH"], s_prim["GE_2_Winsor99"], label="Winsorized p99 GE(2) (Smooth rise, no outlier spike)", color=C_NAVY, ls="-", lw=2.2, marker="o", ms=4)
    ax.set_yscale("log")
    ax.set_title("(d) Top-Tail GE(2) Sensitivity to Single Industrial Outlier (Log Scale)")
    ax.set_xlabel("Solar Hijri Year (1392–1403)")
    ax.set_ylabel("GE(2) (Log Scale)")
    ax.legend(fontsize=8.3)

    fig.tight_layout()
    fig.savefig(FIG_DIR / "Fig1_Urban_GE_Alpha_and_Definitions_2012_2024.png")
    plt.close(fig)

    # =========================================================================
    # FIGURE 2: Provincial Windows, Methods (Lessmann vs Henderson), and 30 vs 31 Provinces
    # =========================================================================
    fig, axes = plt.subplots(2, 2, figsize=(13.8, 9.6))

    # (a) Sub-Category 1: 1391-1402 VIIRS + Official GDP Overlap (30 Provinces)
    ax = axes[0, 0]
    w1 = range(1391, 1403)
    for tid, lbl, clr, ls in [
        ("P0_30_Obs_Official_NO_90_02",      "Official Non-Oil GDP Only", C_NAVY, "-"),
        ("P1_30_VIIRS_HendOptW_NO_91_02",    "Henderson Optimal (w=0.82)", C_TEAL, "--"),
        ("P1_30_VIIRS_Hend48_NO_91_01",      "Henderson Iran Table-6 (w=0.484, 91-01)", C_AMBER, "-."),
        ("P1_30_VIIRS_LessPure_NO_91_02",    "Lessmann Pure Predicted (VIIRS)", C_PURPLE, ":"),
        ("P1_30_VIIRS_DirectIdxBlend50_91_02","Direct 50-50 Index Blend (No Reg.)", C_CRIM, "--"),
    ]:
        s = piv_g[tid].dropna()
        s = s[s.index.isin(w1)]
        ax.plot(s.index, s.values, label=lbl, color=clr, ls=ls, lw=2.0, marker="o", ms=3.5)
    ax.set_title("(a) Sub-Cat 1: Official GDP + VIIRS Overlap (1391–1402, 30 Prov)")
    ax.set_xlabel("Solar Hijri Year")
    ax.set_ylabel("Population-Weighted Gini")
    ax.legend(fontsize=8.0)

    # (b) Sub-Category 2: Forward Forecast to 1403 (VIIRS-Only vs Combined NTL, 30 vs 31 Prov)
    ax = axes[0, 1]
    for tid, lbl, clr, ls in [
        ("P2_31_VIIRS_LessChain_NO_91_03_Tr02", "31-Prov Actual + VIIRS Chain Forecast", C_CRIM, "-"),
        ("P2_31_VIIRS_LessPure_NO_91_03_Tr02",  "31-Prov Lessmann Pure (VIIRS-Only)", C_AMBER, "--"),
        ("P2_30_VIIRS_LessChain_NO_91_03_Tr02", "30-Prov Actual + VIIRS Chain Forecast", C_NAVY, "-"),
        ("P2_30_VIIRS_LessPure_NO_91_03_Tr02",  "30-Prov Lessmann Pure (VIIRS-Only)", C_TEAL, "--"),
        ("P2_30_Comb_LessPure_NO_91_03_Tr01",   "30-Prov Lessmann Pure (Combined NTL)", C_SLATE, ":"),
    ]:
        s = piv_g[tid].dropna()
        ax.plot(s.index, s.values, label=lbl, color=clr, ls=ls, lw=2.0, marker="s", ms=3.5)
    ax.axvline(1402, color="#64748B", ls=":", lw=1.2)
    ax.set_title("(b) Sub-Cat 2: Forward Forecast to 1403 (30 vs 31 Prov, VIIRS vs Comb.)")
    ax.set_xlabel("Solar Hijri Year (1391–1403)")
    ax.set_ylabel("Population-Weighted Gini")
    ax.legend(fontsize=7.8)

    # (c) Sub-Category 3: 1383-1402 Full Spliced GDP + Combined NTL (30 Provinces)
    ax = axes[1, 0]
    for tid, lbl, clr, ls in [
        ("P0_30_Obs_Spliced_NO_83_02",     "Observed/Spliced Non-Oil GDP (1383–1402)", C_NAVY, "-"),
        ("P3_30_Comb_HendOptW_NO_83_02",   "Henderson Optimal Composite (w=0.820)", C_TEAL, "--"),
        ("P3_30_Comb_Hend48_NO_83_01",     "Henderson Iran Table-6 (w=0.484)", C_AMBER, "-."),
        ("P3_30_Comb_LessPure_NO_83_02",   "Lessmann Pure Predicted (1383–1402)", C_PURPLE, ":"),
        ("P0_30_NTL_Comb10km_71_03",       "Pure Combined NTL 10km (1383–1402)", C_CRIM, "--"),
    ]:
        s = piv_g[tid].loc[1383:1402].dropna()
        ax.plot(s.index, s.values, label=lbl, color=clr, ls=ls, lw=2.0, marker="o", ms=3.3)
    ax.set_title("(c) Sub-Cat 3: Observed Spliced Window (1383–1402, 30 Prov)")
    ax.set_xlabel("Solar Hijri Year (1383–1402)")
    ax.set_ylabel("Population-Weighted Gini")
    ax.legend(fontsize=8.0)

    # (d) 30-Province vs 31-Province Comparison Across Official & Reconstructed Series
    ax = axes[1, 1]
    for tid, lbl, clr, ls in [
        ("P0_31_Obs_Official_NO_90_02",       "31-Prov Official Non-Oil GDP (1390–1402)", C_CRIM, "-"),
        ("P0_30_Obs_Official_NO_90_02",       "30-Prov Official Non-Oil GDP (Tehran+Alborz merged)", C_NAVY, "-"),
        ("P4_31_Full_LessPure_NO_71_03_Tr01", "31-Prov Lessmann Pure Exploratory (1371–1403)", C_AMBER, "--"),
        ("P4_30_Full_LessPure_NO_71_03_Tr01", "30-Prov Lessmann Pure Primary (1371–1403)", C_TEAL, "--"),
    ]:
        s = piv_g[tid].dropna()
        ax.plot(s.index, s.values, label=lbl, color=clr, ls=ls, lw=2.0)
    ax.axvline(1389, color="#64748B", ls=":", lw=1.2)
    ax.text(1389.3, 0.275, "Alborz split\n(1389 SH)", fontsize=8.2, color="#475569")
    ax.set_title("(d) Geography Effect: 30 Stable Units vs. 31 Provinces (1371–1403)")
    ax.set_xlabel("Solar Hijri Year")
    ax.set_ylabel("Population-Weighted Gini")
    ax.legend(fontsize=8.0)

    fig.tight_layout()
    fig.savefig(FIG_DIR / "Fig2_Provincial_Windows_Methods_30vs31.png")
    plt.close(fig)

    # =========================================================================
    # FIGURE 3: Full 1371-1403 Backcast Envelope, Multi-Horizon Tiers & OOS Validation
    # =========================================================================
    fig, axes = plt.subplots(1, 3, figsize=(16.5, 5.3))

    # (a) Multi-Horizon Reliability Tiers & Functional-Form Envelope (1371-1403)
    ax = axes[0]
    s_totfe = piv_g["P4_30_Full_LessPure_NO_71_03_Tr01"]
    s_eq1 = piv_g["P4_30_Full_LessEq1_NO_71_03_Tr01"]
    s_hend = piv_g["P4_30_Full_HendOptW_NO_71_03_Tr01"]
    s_chain = piv_g["P4_30_Full_LessChain_NO_71_03_Tr02"]
    s_obs = piv_g["P0_30_Obs_Spliced_NO_83_02"]

    ax.fill_between(s_totfe.index, np.minimum(s_totfe, s_eq1), np.maximum(s_totfe, s_eq1),
                    color="#93C5FD", alpha=0.25, label="Backcast Spec Envelope (Total-FE vs Exact Eq.1)")
    ax.plot(s_totfe.index, s_totfe.values, label="Lessmann Dataset A (Total-Level FE)", color=C_TEAL, ls="--", lw=2.0)
    ax.plot(s_eq1.index, s_eq1.values, label="Lessmann Exact Eq.1 (CRS Per-Capita FE)", color=C_PURPLE, ls="-.", lw=2.0)
    ax.plot(s_hend.index, s_hend.values, label="Henderson Composite (Dataset B, w=0.82)", color=C_AMBER, ls="-", lw=2.2)
    ax.plot(s_obs.dropna().index, s_obs.dropna().values, label="Observed/Spliced Non-Oil GDP (1383–1402)", color=C_NAVY, lw=2.6)

    for x_cut, txt in [(1375, "1375\nCensus"), (1379, "1379\n28p GDP"), (1383, "1383\n30p Obs"), (1391, "1391\nVIIRS")]:
        ax.axvline(x_cut, color="#64748B", ls=":", lw=1.1)
        ax.text(x_cut + 0.25, 0.281, txt, fontsize=7.5, color="#334155", va="top")
    ax.set_title("(a) 1371–1403 Backcast Envelope & Reliability Cutoffs")
    ax.set_xlabel("Solar Hijri Year (1371–1403)")
    ax.set_ylabel("Population-Weighted Gini (30 Prov)")
    ax.legend(fontsize=7.7, loc="lower left")

    # (b) Out-of-Sample 1379-1382 Historical Validation against Actual 28-Unit SCI Accounts
    ax = axes[1]
    g28_sub = g28[g28["Year_SH"] <= 1390]
    ax.plot(g28_sub["Year_SH"], g28_sub["Gini28_Actual_SCI"], label="Actual 28-Unit SCI Regional Accounts", color=C_NAVY, lw=2.5, marker="o", ms=4.5)
    ax.plot(g28_sub["Year_SH"], g28_sub["Gini28_Lessmann_TotalFE"], label="Backcast: Dataset A (Total-Level FE)", color=C_TEAL, ls="--", lw=2.0, marker="s", ms=4)
    ax.plot(g28_sub["Year_SH"], g28_sub["Gini28_Lessmann_ExactEq1"], label="Backcast: Lessmann Exact Eq.1 (CRS)", color=C_PURPLE, ls="-.", lw=2.0, marker="^", ms=4)
    ax.axvspan(1379, 1382.5, color="#FDE68A", alpha=0.28, label="Out-of-Sample Backcast Test (1379–82)")
    ax.set_title("(b) Historical Backcast Check (28-Unit Map, 1379–1390)")
    ax.set_xlabel("Solar Hijri Year")
    ax.set_ylabel("28-Unit Population-Weighted Gini")
    ax.legend(fontsize=8.0)

    # (c) Out-of-Sample 1402 Holdout Forecast Accuracy (31 Provinces: VIIRS-Only vs Combined NTL)
    ax = axes[2]
    d31_02 = df31[df31["Year_SH"] == 1402].copy()
    x_act = np.log(d31_02["GDP_Official_NonOil_1400"].values)
    y_viirs = np.log(d31_02["GDP_LessPure_NO_VIIRS_91_01"].values)
    y_comb = np.log(d31_02["GDP_LessPure_NO_Comb_83_01"].values)
    ax.scatter(x_act, y_viirs, color=C_TEAL, s=42, alpha=0.88, label="VIIRS-Only (91–01): RMSE=0.1238, Bias=+0.019")
    ax.scatter(x_act, y_comb, color=C_AMBER, marker="x", s=42, alpha=0.85, label="Combined NTL (83–01): RMSE=0.1286, Bias=+0.056")
    lims = [min(x_act.min(), y_viirs.min()) - 0.15, max(x_act.max(), y_viirs.max()) + 0.15]
    ax.plot(lims, lims, color=C_NAVY, ls="--", lw=1.5, label="45-Degree Exact Forecast Line")
    ax.set_xlim(lims); ax.set_ylim(lims)
    ax.set_title("(c) 1402 Out-of-Sample Forecast (31 Provinces)")
    ax.set_xlabel("Actual Official 1402 ln(Non-Oil GDP)")
    ax.set_ylabel("Out-of-Sample Predicted 1402 ln(Non-Oil GDP)")
    ax.legend(fontsize=7.8)

    fig.tight_layout()
    fig.savefig(FIG_DIR / "Fig3_Backcast_1371_1403_Horizons_and_1379_Validation.png")
    plt.close(fig)

    # =========================================================================
    # FIGURE 4: Trend Selection Scorecard (Tracking Correlation vs Seam Continuity)
    # =========================================================================
    fig, axes = plt.subplots(1, 2, figsize=(13.5, 5.2))

    cand = [
        ("P4_30_Full_HendOptW_NO_71_03_Tr01",  "Henderson OptW (Dataset B, 30p)"),
        ("P4_30_Full_LessChain_NO_71_03_Tr02", "Lessmann Chain-Ext (30p)"),
        ("P4_30_Full_LessHyb_NO_71_03_Tr02",   "Lessmann Raw Hybrid (30p)"),
        ("P4_30_Full_LessPure_NO_71_03_Tr01",  "Lessmann Pure Dataset A (30p)"),
        ("P4_30_Full_LessEq1_NO_71_03_Tr01",   "Lessmann Exact Eq.1 CRS (30p)"),
        ("P4_31_Full_LessPure_NO_71_03_Tr01",  "Lessmann Pure 31-Prov"),
        ("P3_30_Comb_DirectIdxBlend50_83_02",  "Direct 50-50 Index Blend (No Reg)"),
        ("P1_30_VIIRS_DirectShare50_91_02",    "Direct 50-50 Share Blend (No Reg)"),
        ("P0_30_NTL_Comb10km_71_03",           "Pure Combined NTL 10km (30p)"),
    ]
    ev_map = eval_df.set_index("Trend_ID")
    lbls = [c[1] for c in cand][::-1]
    tids = [c[0] for c in cand][::-1]

    ax = axes[0]
    corrs = [ev_map.loc[t, "Corr_with_ObsNonOil_83_02"] for t in tids]
    bars_c = [C_TEAL if v >= 0.9 else (C_BLUE if v >= 0.3 else C_CRIM) for v in corrs]
    ax.barh(lbls, corrs, color=bars_c, alpha=0.88)
    ax.axvline(0, color="#334155", lw=1.0)
    ax.set_title("(a) Level Correlation with Observed Non-Oil GDP Gini (1383–1402)")
    ax.set_xlabel("Pearson r vs. Observed Spliced Non-Oil GDP Gini")

    ax = axes[1]
    s_02_03 = [ev_map.loc[t, "Seam_AbsJump_1402_1403"] if pd.notna(ev_map.loc[t, "Seam_AbsJump_1402_1403"]) else 0.0 for t in tids]
    ax.barh(lbls, s_02_03, color=C_AMBER, alpha=0.88)
    ax.set_title("(b) Forecast Boundary Seam Step |Gini(1403) - Gini(1402)|")
    ax.set_xlabel("Absolute Gini Change at 1402 -> 1403 Transition (Smaller = Smoother)")

    fig.tight_layout()
    fig.savefig(FIG_DIR / "Fig4_Trend_Selection_Diagnostics_Seam_and_Tracking.png")
    plt.close(fig)

    # =========================================================================
    # FIGURE 5: Selected Master Trends vs. National HIES Individual Gini & Stata Regressions
    # =========================================================================
    fig, axes = plt.subplots(1, 3, figsize=(16.8, 5.4))

    # (a) 33-Year Long-Run Co-Movement (Standardized Z-Scores, 1371-1403)
    ax = axes[0]
    ax.plot(ts_sel["Year_SH"], zscore(ts_sel["HIES_Gini"]), label="Individual Inequality: Official SCI HIES Gini", color=C_CRIM, lw=2.6)
    ax.plot(ts_sel["Year_SH"], zscore(ts_sel["Gini_Prov30_HendOptW_NO"]), label="Selected Long-Run Composite: Henderson (Dataset B)", color=C_NAVY, lw=2.1)
    ax.plot(ts_sel["Year_SH"], zscore(ts_sel["Gini_Prov30_LessPure_NO"]), label="Selected Long-Run Modeled: Lessmann (Dataset A)", color=C_TEAL, ls="--", lw=1.9)
    obs_s = ts_sel.dropna(subset=["Gini_Prov30_ObsSpliced_NO"])
    ax.plot(obs_s["Year_SH"], zscore(obs_s["Gini_Prov30_ObsSpliced_NO"]), label="Selected Observed GDP: Spliced Non-Oil (83–02)", color=C_AMBER, ls="-.", lw=2.0)
    ax.axvline(1375, color="#64748B", ls=":", lw=1.0)
    ax.axvline(1383, color="#64748B", ls=":", lw=1.0)
    ax.set_title("(a) 33-Year Evolution: Provincial Spatial vs. HIES Gini (Z-Score)")
    ax.set_xlabel("Solar Hijri Year (1371–1403)")
    ax.set_ylabel("Standardized Z-Score (SD Units)")
    ax.legend(fontsize=7.7)

    # (b) Modern VIIRS Era (1392-1403 / 2013-2024): Urban Cities vs 31-Province vs HIES Gini
    ax = axes[1]
    v_sub = ts_sel[ts_sel["Year_SH"] >= 1392].copy()
    ax.plot(v_sub["Year_SH"], zscore(v_sub["HIES_Gini"]), label="Official SCI HIES Individual Gini", color=C_CRIM, lw=2.6, marker="o", ms=4.2)
    ax.plot(v_sub["Year_SH"], zscore(v_sub["Gini_Urb_FixT5_10km"]), label="Selected Urban: Fixed T5 (10km, r=+0.644)", color=C_TEAL, lw=2.3, marker="s", ms=4.0)
    ax.plot(v_sub["Year_SH"], zscore(v_sub["Gini_Prov31_PureVIIRS_10km"]), label="31-Prov Pure VIIRS 10km (r=+0.817)", color=C_PURPLE, ls="--", lw=1.9, marker="^", ms=3.8)
    ax.plot(v_sub["Year_SH"], zscore(v_sub["Gini_Prov31_VIIRSChain_NO"]), label="31-Prov Non-Oil GDP + VIIRS Forecast (r=+0.107)", color=C_NAVY, ls="-.", lw=1.9)
    ax.set_title("(b) Modern VIIRS Era (1392–1403): Urban vs. 31-Prov vs. HIES")
    ax.set_xlabel("Solar Hijri Year (1392–1403 / 2013–2024)")
    ax.set_ylabel("Standardized Z-Score (SD Units)")
    ax.legend(fontsize=7.6)

    # (c) Stata 17 Newey-West Level vs Linearly-Detrended Correlations (r_lvl vs r_det)
    ax = axes[2]
    focus_rows = [
        "Prov30 Observed Non-Oil GDP (83-02)",
        "Prov30 Henderson Composite (Census 75-03)",
        "Prov30 Lessmann Pure Dataset A (71-03)",
        "Urban Fixed-2018 T5 (10km Static, 92-03)",
        "Urban Fixed-2018 T5 (10km Dynamic, 92-03)",
        "Urban Fixed-2018 T3 (10km Static, 92-03)",
        "Urban Unmasked T5 [Placebo/Flares] (92-03)",
        "Prov31 VIIRS+GDP Chain Forecast (92-03)",
        "Prov31 Pure VIIRS NTL 10km (92-03)",
    ]
    st_sub = st_comov[st_comov["Series_Label"].isin(focus_rows)].set_index("Series_Label").reindex(focus_rows[::-1])
    y_pos = np.arange(len(st_sub))
    ax.barh(y_pos + 0.17, st_sub["r_pearson"].values, height=0.33, color=C_NAVY, label="Level Correlation (r_lvl)")
    ax.barh(y_pos - 0.17, st_sub["r_det"].values, height=0.33, color=C_TEAL, label="Detrended Partial Corr. (r_det)")
    ax.set_yticks(y_pos)
    short_y = [s.replace(" (10km Static, 92-03)", "").replace(" (10km Dynamic, 92-03)", " Dyn") for s in st_sub.index]
    ax.set_yticklabels(short_y, fontsize=8.0)
    ax.axvline(0, color="#334155", lw=1.0)
    ax.set_title("(c) Stata 17 Co-Movement: Levels vs. Detrended")
    ax.set_xlabel("Correlation with National HIES Individual Gini")
    ax.legend(fontsize=8.0)

    fig.tight_layout()
    fig.savefig(FIG_DIR / "Fig5_Selected_Trends_vs_HIES_Individual_Gini.png")
    plt.close(fig)

    # =========================================================================
    # FIGURE 6: Provincial GE(alpha) Spectrum (1371-1403 & 1383-1402)
    # =========================================================================
    fig, axes = plt.subplots(1, 2, figsize=(13.2, 4.9))

    s_obs_ge = prov_ineq[prov_ineq["Trend_ID"] == "P0_30_Obs_Spliced_NO_83_02"].sort_values("Year_SH")
    s_hen_ge = prov_ineq[prov_ineq["Trend_ID"] == "P4_30_Full_HendOptW_NO_71_03_Tr01"].sort_values("Year_SH")

    for ax, d_ge, ttl, base_yr in [
        (axes[0], s_obs_ge, "(a) Observed/Spliced Non-Oil GDP GE(alpha) (1383=100)", 1383),
        (axes[1], s_hen_ge, "(b) Reconstructed Henderson Composite GE(alpha) (1383=100)", 1383),
    ]:
        b_row = d_ge[d_ge["Year_SH"] == base_yr].iloc[0]
        for col_ge, lbl, clr, ls in [
            ("GE_m1",         "GE(-1) [Bottom-Tail]", C_PURPLE, ":"),
            ("GE_0_MLD",      "GE(0) = MLD", C_TEAL, "-"),
            ("GE_0p5",        "GE(0.5)", C_GREEN, "--"),
            ("GE_1_Theil",    "GE(1) = Theil T", C_AMBER, "-."),
            ("GE_2",          "GE(2) = 0.5*CV^2 [Top-Tail]", C_CRIM, "--"),
            ("Weighted_Gini", "Weighted Gini", C_NAVY, "-"),
        ]:
            ax.plot(d_ge["Year_SH"], 100.0 * d_ge[col_ge] / float(b_row[col_ge]), label=lbl, color=clr, ls=ls, lw=2.0)
        ax.set_title(ttl)
        ax.set_xlabel("Solar Hijri Year")
        ax.set_ylabel(f"Normalized Index ({base_yr} = 100)")
        ax.legend(fontsize=8.2)

    fig.tight_layout()
    fig.savefig(FIG_DIR / "Fig6_Provincial_GE_Alpha_Spectrum_1371_1403.png")
    plt.close(fig)

    # =========================================================================
    # MASTER EXCEL WORKBOOK (All Panels, Trends, Diagnostics & Stata Results)
    # =========================================================================
    xlsx_path = DATA_DIR / "Carbon_Master_Spatial_Inequality_Outputs.xlsx"
    with pd.ExcelWriter(xlsx_path, engine="openpyxl") as xw:
        ts_sel.to_excel(xw, sheet_name="01_Selected_Trends_vs_HIES", index=False)
        st_comov.to_excel(xw, sheet_name="02_Stata_HIES_Regressions", index=False)
        st_cal.to_excel(xw, sheet_name="03_Stata_Calibrations", index=False)
        oos_suite.to_excel(xw, sheet_name="04_OOS_Validation_Suite", index=False)
        g28.to_excel(xw, sheet_name="05_Hist_1379_1382_28ProvCheck", index=False)
        eval_df.to_excel(xw, sheet_name="06_Trend_Selection_Scorecard", index=False)
        urb.to_excel(xw, sheet_name="07_Urban_All20_GE_Alpha", index=False)
        prov_ineq.to_excel(xw, sheet_name="08_Provincial_All54_GE_Alpha", index=False)
        py_models.to_excel(xw, sheet_name="09_Python_Model_Parameters", index=False)

    print("Step 4C complete! Generated 6 multi-panel 300-DPI figures and Master Workbook:", xlsx_path)


if __name__ == "__main__":
    main()
