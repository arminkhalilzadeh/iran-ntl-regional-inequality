"""
Step 3 (Carbon Pipeline): Complete Urban & Provincial Spatial Inequality Suite + Trend Selection Audit
======================================================================================================
Computes the full Generalized Entropy family GE(alpha) for alpha in {-1, 0, 0.5, 1, 2}, Population-Weighted
Gini, Unweighted Gini, Population-Weighted CV, and P90/P10 across:
  1. All Urban Satellite-Defined City Variants (2012-2024 / 1391-1403 SH, plus clean 2013-2024 / 1392-1403):
       - Boundary models: Fixed_2018 & Dynamic
       - Thresholds: T=5 & T=3 nW/cm^2/sr
       - Flare-masking regimes: mask10km (primary), mask10km_dyn, mask5km, mask5km_dyn, unmasked
  2. All Provincial GDP & NTL Dataset Taxonomies (30-Province Primary & 31-Province Modern/Exploratory):
       - Group P0: Pure Observed/Spliced GDP & Pure NTL (Combined & VIIRS-Only)
       - Group P1: 1391-1401 & 1391-1402 (VIIRS + Official GDP Overlap: Lessmann & Henderson)
       - Group P2: 1391-1403 (Forward Forecast to 1403: Lessmann VIIRS-Only vs Combined-NTL, 30 & 31 provs)
       - Group P3: 1383-1401 & 1383-1402 (Full Spliced GDP + Combined NTL: Lessmann & Henderson)
       - Group P4: 1371-1403 (Full Backcast + Forecast Reconstructed Series: Pure Lessmann [Dataset A],
         Hybrid Actual+Pred, Chain-Linked Actual+Growth, and Henderson Composite [Dataset B], with
         explicit sub-window tags: 1371-1403, 1375-1403, 1379-1403, 1383-1403, 1391-1403)

Also executes a quantitative Trend Diagnostics & Selection Audit (seam-jump test at 1382->1383 and
1402->1403, tracking correlation with observed GDP inequality, 28-unit 1379-1382 historical Gini check,
and 30- vs 31-province comparison) and exports Stata-ready (.dta) & CSV master files of all trends and
the Selected Master Trends (`Selected_Trends_vs_HIES_Master_1371_1403.{csv,dta}`).
"""
import os
from pathlib import Path
import numpy as np
import pandas as pd

THESIS_ROOT = Path(os.environ.get("THESIS_ROOT", r"c:\Users\ars\Desktop\Econ\Thesis"))
MT_DATA = THESIS_ROOT / "My_thesis" / "Data"
URB_DIR = MT_DATA / "Urban_NTL" / "Flare_Masked_v2"
CARBON_DIR = THESIS_ROOT / "Carbon"
OUT_DATA = CARBON_DIR / "Data"
OUT_TAB = CARBON_DIR / "Tables"
OUT_TAB.mkdir(parents=True, exist_ok=True)


def compute_ge_and_gini(values, weights):
    """
    Exact population-weighted & unweighted inequality measures on levels (y_i > 0):
      - Weighted_Gini & Unweighted_Gini
      - GE(-1)  [bottom-tail sensitive]
      - GE(0)   [MLD = Mean Log Deviation]
      - GE(0.5) [symmetric / Atkinson(0.5)-related]
      - GE(1)   [Theil T index]
      - GE(2)   [0.5 * CV^2, top-tail sensitive]
      - Weighted_CV & Weighted_P90_P10
    """
    v = np.asarray(values, dtype=float)
    w = np.asarray(weights, dtype=float)
    m = np.isfinite(v) & np.isfinite(w) & (v > 0) & (w > 0)
    v, w = v[m], w[m]
    if len(v) < 2:
        return None

    order = np.argsort(v)
    vs = v[order]
    ws = w[order] / w[order].sum()
    mu = float(np.sum(ws * vs))
    rel = vs / mu

    # Weighted Gini
    cum_w = np.cumsum(ws)
    cum_wv = np.cumsum(ws * vs)
    cum_wv_prev = np.concatenate(([0.0], cum_wv[:-1]))
    w_gini = 1.0 - 2.0 * float(np.sum(ws * (cum_wv_prev + cum_wv) / (2.0 * mu)))

    # Unweighted Gini
    n = len(vs)
    u_gini = float((2.0 * np.sum(np.arange(1, n + 1) * vs) / (n * np.sum(vs))) - (n + 1.0) / n)

    # Generalized Entropy family GE(alpha)
    ge_m1 = float(0.5 * np.sum(ws * ((1.0 / rel) - 1.0)))
    ge_0_mld = float(np.sum(ws * np.log(1.0 / rel)))
    ge_0p5 = float(4.0 * (1.0 - np.sum(ws * np.sqrt(rel))))
    ge_1_theil = float(np.sum(ws * rel * np.log(rel)))
    w_var = float(np.sum(ws * ((vs - mu) ** 2)))
    w_cv = float(np.sqrt(w_var) / mu)
    ge_2 = 0.5 * (w_cv ** 2)

    p10 = float(vs[min(n - 1, np.searchsorted(cum_w, 0.10))])
    p90 = float(vs[min(n - 1, np.searchsorted(cum_w, 0.90))])

    return {
        "Weighted_Gini": w_gini,
        "Unweighted_Gini": u_gini,
        "GE_m1": ge_m1,
        "GE_0_MLD": ge_0_mld,
        "GE_0p5": ge_0p5,
        "GE_1_Theil": ge_1_theil,
        "GE_2": ge_2,
        "Weighted_CV": w_cv,
        "Weighted_P90_P10": p90 / p10 if p10 > 0 else np.nan,
        "Weighted_Mean": mu,
        "N_Units": int(n),
    }


def build_urban_inequality_complete(hies_df):
    """
    Build complete Urban GE(alpha) & Gini table across all 20 (Mask x Boundary x Threshold) combinations.
    Uses saved cluster micro-panels for mask10km & mask10km_dyn to include exact GE(0.5) & p99-winsorized GE(2),
    and augments upstream verified 20-variant table with exact GE(2) = 0.5 * Weighted_CV^2 for all 5 mask regimes.
    """
    up_urb = pd.read_csv(URB_DIR / "Urban_Inequality_Indices_FlareMasked_2012_2024.csv")
    up_pc = up_urb[up_urb["Metric"] == "NTL_Per_Capita_PopWeighted"].copy()
    up_pc = up_pc.rename(columns={
        "Weighted_GE_m1": "GE_m1",
        "Weighted_MLD": "GE_0_MLD",
        "Weighted_Theil_T": "GE_1_Theil",
        "N_Clusters_Valid": "N_Units",
    })
    up_pc["GE_2"] = 0.5 * (up_pc["Weighted_CV"] ** 2)
    up_pc["GE_0p5"] = np.nan
    up_pc["GE_2_Winsor99"] = np.nan

    # Compute exact GE(0.5) & p99-winsorized GE(2) from the 8 saved cluster micro-panels (mask10km & mask10km_dyn)
    micro_lookup = {}
    for mreg in ["mask10km", "mask10km_dyn"]:
        for bmod in ["Fixed_2018", "Dynamic"]:
            for thr in [5, 3]:
                fpath = URB_DIR / f"Urban_Clusters_{mreg}_{bmod}_T{thr}_2012_2024.csv"
                if fpath.exists():
                    cdf = pd.read_csv(fpath)
                    for yr, grp in cdf.groupby("year"):
                        sub = grp[grp["ghsl_pop"] >= 100.0].copy()
                        res = compute_ge_and_gini(sub["ntl_per_capita"].values, sub["ghsl_pop"].values)
                        p99 = float(np.nanpercentile(sub["ntl_per_capita"].values, 99))
                        res_w = compute_ge_and_gini(np.minimum(sub["ntl_per_capita"].values, p99), sub["ghsl_pop"].values)
                        micro_lookup[(mreg, bmod, thr, int(yr))] = (res["GE_0p5"], res_w["GE_2"], res_w["Weighted_CV"])

    ge05_list, ge2w_list, cvw_list = [], [], []
    for _, r in up_pc.iterrows():
        key = (r["Mask_Regime"], r["Boundary_Model"], int(r["Threshold"]), int(r["Year"]))
        if key in micro_lookup:
            g05, g2w, cvw = micro_lookup[key]
        else:
            g05, g2w, cvw = np.nan, np.nan, np.nan
        ge05_list.append(g05)
        ge2w_list.append(g2w)
        cvw_list.append(cvw)
    up_pc["GE_0p5"] = ge05_list
    up_pc["GE_2_Winsor99"] = ge2w_list
    up_pc["Weighted_CV_Winsor99"] = cvw_list
    up_pc["Variant_ID"] = up_pc["Mask_Regime"] + "_" + up_pc["Boundary_Model"] + "_T" + up_pc["Threshold"].astype(str)
    up_pc = up_pc.merge(hies_df, on="Year_SH", how="left")
    up_pc = up_pc.sort_values(["Mask_Regime", "Boundary_Model", "Threshold", "Year_SH"]).reset_index(drop=True)
    return up_pc


def build_provincial_inequality_catalog(df30, df31, hies_df):
    """
    Build every provincial inequality trend in Armin's taxonomy across 30-province and 31-province panels,
    annotated with explicit Group, Geography, Method, GDP_Target, Sensor, and Valid_Window metadata.
    """
    # Catalog tuples: (Trend_ID, Group, Geography_df, Geo_Label, Col_PC, y_start, y_end, Method_Family, GDP_Target, Description)
    catalog_specs = [
        # === P0: Pure Single-Source Benchmarks ===
        ("P0_30_Obs_Official_NO_90_02",   "P0_SingleSource", df30, "30_Prov", "GDP_Official_NonOil_1400_PC", 1390, 1402, "GDP_Only", "NonOil", "Official SCI Non-Oil GDP (30 prov, 1390-1402)"),
        ("P0_31_Obs_Official_NO_90_02",   "P0_SingleSource", df31, "31_Prov", "GDP_Official_NonOil_1400_PC", 1390, 1402, "GDP_Only", "NonOil", "Official SCI Non-Oil GDP (31 prov, 1390-1402)"),
        ("P0_30_Obs_Spliced_NO_83_02",    "P0_SingleSource", df30, "30_Prov", "GDP_Spliced_NonOil_1400_PC",  1383, 1402, "GDP_Only", "NonOil", "Observed/Spliced Non-Oil GDP (30 prov, 1383-1402)"),
        ("P0_30_Obs_Spliced_Tot_83_02",   "P0_SingleSource", df30, "30_Prov", "GDP_Spliced_Total_1400_PC",   1383, 1402, "GDP_Only", "Total",  "Observed/Spliced Total GDP (30 prov, 1383-1402)"),
        ("P0_31_Obs_Official_Tot_90_02",  "P0_SingleSource", df31, "31_Prov", "GDP_Official_Total_1400_PC",  1390, 1402, "GDP_Only", "Total",  "Official SCI Total GDP (31 prov, 1390-1402)"),
        ("P0_30_NTL_VIIRS10km_91_03",     "P0_SingleSource", df30, "30_Prov", "VIIRS_mask10km_PC",           1391, 1403, "NTL_Only", "NTL",    "Pure VIIRS NTL 10km Masked (30 prov, 1391-1403)"),
        ("P0_31_NTL_VIIRS10km_91_03",     "P0_SingleSource", df31, "31_Prov", "VIIRS_mask10km_PC",           1391, 1403, "NTL_Only", "NTL",    "Pure VIIRS NTL 10km Masked (31 prov, 1391-1403)"),
        ("P0_30_NTL_Comb10km_71_03",      "P0_SingleSource", df30, "30_Prov", "NTL_mask10km_PC",             1371, 1403, "NTL_Only", "NTL",    "Combined DMSP+VIIRS NTL 10km Masked (30 prov, 1371-1403)"),
        ("P0_31_NTL_Comb10km_71_03",      "P0_SingleSource", df31, "31_Prov", "NTL_mask10km_PC",             1371, 1403, "NTL_Only", "NTL",    "Combined DMSP+VIIRS NTL 10km Masked (31 prov, 1371-1403)"),
        ("P0_30_NTL_Unmasked_71_03",      "P0_SingleSource", df30, "30_Prov", "NTL_unmasked_PC",             1371, 1403, "NTL_Only", "NTL",    "Unmasked Combined NTL (30 prov diagnostic, 1371-1403)"),
        ("P0_30_NTL_SimDMSP_Diag_71_03",  "P0_SingleSource", df30, "30_Prov", "NTL_Legacy_SimDMSP_Diag_PC",  1371, 1403, "NTL_Only", "NTL",    "Legacy SimDMSP NTL (30 prov diagnostic, 2017 break)"),

        # === P1: Sub-Category (1) — 1391-1401 & 1391-1402 Overlap (Official GDP + VIIRS: Lessmann & Henderson, 30 & 31 provs) ===
        ("P1_30_VIIRS_LessPure_NO_91_01",   "P1_VIIRS_Overlap", df30, "30_Prov", "GDP_LessPure_NO_VIIRS_91_01_PC",    1391, 1401, "Lessmann_Pure",   "NonOil", "Lessmann Pure Predicted (VIIRS+GDP, 30 prov, 1391-1401)"),
        ("P1_31_VIIRS_LessPure_NO_91_01",   "P1_VIIRS_Overlap", df31, "31_Prov", "GDP_LessPure_NO_VIIRS_91_01_PC",    1391, 1401, "Lessmann_Pure",   "NonOil", "Lessmann Pure Predicted (VIIRS+GDP, 31 prov, 1391-1401)"),
        ("P1_30_VIIRS_HendOptW_NO_91_01",   "P1_VIIRS_Overlap", df30, "30_Prov", "GDP_HendOptW_NO_VIIRS_91_01_PC",    1391, 1401, "Henderson_OptW",  "NonOil", "Henderson Optimal Composite (VIIRS+GDP, 30 prov, 1391-1401)"),
        ("P1_31_VIIRS_HendOptW_NO_91_01",   "P1_VIIRS_Overlap", df31, "31_Prov", "GDP_HendOptW_NO_VIIRS_91_01_PC",    1391, 1401, "Henderson_OptW",  "NonOil", "Henderson Optimal Composite (VIIRS+GDP, 31 prov, 1391-1401)"),
        ("P1_30_VIIRS_Hend48_NO_91_01",     "P1_VIIRS_Overlap", df30, "30_Prov", "GDP_HendIran48_NO_VIIRS_91_01_PC",  1391, 1401, "Henderson_5050",  "NonOil", "Henderson Iran Table-6 w=0.484 (VIIRS+GDP, 30 prov, 1391-1401)"),
        ("P1_31_VIIRS_Hend48_NO_91_01",     "P1_VIIRS_Overlap", df31, "31_Prov", "GDP_HendIran48_NO_VIIRS_91_01_PC",  1391, 1401, "Henderson_5050",  "NonOil", "Henderson Iran Table-6 w=0.484 (VIIRS+GDP, 31 prov, 1391-1401)"),
        ("P1_30_VIIRS_LessPure_NO_91_02",   "P1_VIIRS_Overlap", df30, "30_Prov", "GDP_LessPure_NO_VIIRS_91_02_PC",    1391, 1402, "Lessmann_Pure",   "NonOil", "Lessmann Pure Predicted (VIIRS+GDP, 30 prov, 1391-1402)"),
        ("P1_31_VIIRS_LessPure_NO_91_02",   "P1_VIIRS_Overlap", df31, "31_Prov", "GDP_LessPure_NO_VIIRS_91_02_PC",    1391, 1402, "Lessmann_Pure",   "NonOil", "Lessmann Pure Predicted (VIIRS+GDP, 31 prov, 1391-1402)"),
        ("P1_30_VIIRS_HendOptW_NO_91_02",   "P1_VIIRS_Overlap", df30, "30_Prov", "GDP_HendOptW_NO_VIIRS_91_02_PC",    1391, 1402, "Henderson_OptW",  "NonOil", "Henderson Optimal Composite (VIIRS+GDP, 30 prov, 1391-1402)"),
        ("P1_31_VIIRS_HendOptW_NO_91_02",   "P1_VIIRS_Overlap", df31, "31_Prov", "GDP_HendOptW_NO_VIIRS_91_02_PC",    1391, 1402, "Henderson_OptW",  "NonOil", "Henderson Optimal Composite (VIIRS+GDP, 31 prov, 1391-1402)"),
        ("P1_30_VIIRS_DirectShare50_91_02", "P1_VIIRS_Overlap", df30, "30_Prov", "GDP_DirectShare50_NO_VIIRS_91_02_PC",1391, 1402, "Direct_NoReg",    "NonOil", "Regression-Free 50-50 Share Blend (VIIRS+GDP, 30 prov, 1391-1402)"),
        ("P1_31_VIIRS_DirectShare50_91_02", "P1_VIIRS_Overlap", df31, "31_Prov", "GDP_DirectShare50_NO_VIIRS_91_02_PC",1391, 1402, "Direct_NoReg",    "NonOil", "Regression-Free 50-50 Share Blend (VIIRS+GDP, 31 prov, 1391-1402)"),

        # === P2: Sub-Category (2) — 1391-1403 Forward Forecast to 1403 (Lessmann Only: VIIRS-Only vs Combined-NTL, 30 & 31 provs) ===
        ("P2_30_VIIRS_LessPure_NO_91_03_Tr01",  "P2_Forward_1391_1403", df30, "30_Prov", "GDP_LessPure_NO_VIIRS_91_01_PC",  1391, 1403, "Lessmann_Pure",   "NonOil", "Lessmann Pure Forecast 1391-1403 (VIIRS train 91-01, 30 prov)"),
        ("P2_30_VIIRS_LessPure_NO_91_03_Tr02",  "P2_Forward_1391_1403", df30, "30_Prov", "GDP_LessPure_NO_VIIRS_91_02_PC",  1391, 1403, "Lessmann_Pure",   "NonOil", "Lessmann Pure Forecast 1391-1403 (VIIRS train 91-02, 30 prov)"),
        ("P2_31_VIIRS_LessPure_NO_91_03_Tr01",  "P2_Forward_1391_1403", df31, "31_Prov", "GDP_LessPure_NO_VIIRS_91_01_PC",  1391, 1403, "Lessmann_Pure",   "NonOil", "Lessmann Pure Forecast 1391-1403 (VIIRS train 91-01, 31 prov)"),
        ("P2_31_VIIRS_LessPure_NO_91_03_Tr02",  "P2_Forward_1391_1403", df31, "31_Prov", "GDP_LessPure_NO_VIIRS_91_02_PC",  1391, 1403, "Lessmann_Pure",   "NonOil", "Lessmann Pure Forecast 1391-1403 (VIIRS train 91-02, 31 prov)"),
        ("P2_30_VIIRS_LessHyb_NO_91_03_Tr02",   "P2_Forward_1391_1403", df30, "30_Prov", "GDP_LessHyb_NO_VIIRS_91_02_PC",   1391, 1403, "Lessmann_Hybrid", "NonOil", "Actual GDP 91-02 + Lessmann 1403 Forecast (VIIRS, 30 prov)"),
        ("P2_31_VIIRS_LessHyb_NO_91_03_Tr02",   "P2_Forward_1391_1403", df31, "31_Prov", "GDP_LessHyb_NO_VIIRS_91_02_PC",   1391, 1403, "Lessmann_Hybrid", "NonOil", "Actual GDP 91-02 + Lessmann 1403 Forecast (VIIRS, 31 prov)"),
        ("P2_30_VIIRS_LessChain_NO_91_03_Tr02", "P2_Forward_1391_1403", df30, "30_Prov", "GDP_LessChain_NO_VIIRS_91_02_PC", 1391, 1403, "Lessmann_Chain",  "NonOil", "Actual GDP 91-02 + Chain-Linked 1403 Forecast (VIIRS, 30 prov)"),
        ("P2_31_VIIRS_LessChain_NO_91_03_Tr02", "P2_Forward_1391_1403", df31, "31_Prov", "GDP_LessChain_NO_VIIRS_91_02_PC", 1391, 1403, "Lessmann_Chain",  "NonOil", "Actual GDP 91-02 + Chain-Linked 1403 Forecast (VIIRS, 31 prov)"),
        ("P2_30_Comb_LessPure_NO_91_03_Tr01",   "P2_Forward_1391_1403", df30, "30_Prov", "GDP_LessPure_NO_Comb_83_01_PC",   1391, 1403, "Lessmann_Pure",   "NonOil", "Lessmann Pure Forecast 1391-1403 (Combined NTL train 83-01, 30 prov)"),
        ("P2_31_Comb_LessPure_NO_91_03_Tr01",   "P2_Forward_1391_1403", df31, "31_Prov", "GDP_LessPure_NO_Comb_83_01_PC",   1391, 1403, "Lessmann_Pure",   "NonOil", "Lessmann Pure Forecast 1391-1403 (Combined NTL train 83-01, 31 prov)"),

        # === P3: Sub-Category (3) — 1383-1401 & 1383-1402 Spliced GDP + Combined NTL (Both Lessmann & Henderson, 30 provs) ===
        ("P3_30_Comb_LessPure_NO_83_01",    "P3_Observed_1383_1402", df30, "30_Prov", "GDP_LessPure_NO_Comb_83_01_PC",      1383, 1401, "Lessmann_Pure",   "NonOil", "Lessmann Pure Predicted (Combined+GDP, 30 prov, 1383-1401)"),
        ("P3_30_Comb_HendOptW_NO_83_01",    "P3_Observed_1383_1402", df30, "30_Prov", "GDP_HendOptW_NO_Comb_83_01_PC",      1383, 1401, "Henderson_OptW",  "NonOil", "Henderson Optimal w=0.820 Composite (30 prov, 1383-1401)"),
        ("P3_30_Comb_Hend48_NO_83_01",      "P3_Observed_1383_1402", df30, "30_Prov", "GDP_HendIran48_NO_Comb_83_01_PC",    1383, 1401, "Henderson_5050",  "NonOil", "Henderson Iran Table-6 w=0.484 Composite (30 prov, 1383-1401)"),
        ("P3_30_Comb_DirectShare50_83_02",  "P3_Observed_1383_1402", df30, "30_Prov", "GDP_DirectShare50_NO_Comb_83_01_PC", 1383, 1402, "Direct_NoReg",    "NonOil", "Regression-Free 50-50 Share Blend (Combined+GDP, 30 prov, 1383-1402)"),
        ("P3_30_Comb_LessPure_NO_83_02",    "P3_Observed_1383_1402", df30, "30_Prov", "GDP_LessPure_NO_Comb_83_02_PC",      1383, 1402, "Lessmann_Pure",   "NonOil", "Lessmann Pure Predicted (Combined+GDP, 30 prov, 1383-1402)"),
        ("P3_30_Comb_HendOptW_NO_83_02",    "P3_Observed_1383_1402", df30, "30_Prov", "GDP_HendOptW_NO_Comb_83_02_PC",      1383, 1402, "Henderson_OptW",  "NonOil", "Henderson Optimal w=0.820 Composite (30 prov, 1383-1402)"),

        # === P4: Sub-Category (4) — Full 1371-1403 Backcast + Forecast Reconstructed Series (30-Prov Primary & 31-Prov Exploratory) ===
        ("P4_30_Full_LessPure_NO_71_03_Tr01",  "P4_Full_1371_1403", df30, "30_Prov", "GDP_LessPure_NO_Comb_83_01_PC",    1371, 1403, "Lessmann_Pure",   "NonOil", "Dataset A PRIMARY (Total-Level FE): Lessmann Pure 1371-1403 (Non-Oil, 10km, 30 prov)"),
        ("P4_30_Full_LessPure_NO_71_03_Tr02",  "P4_Full_1371_1403", df30, "30_Prov", "GDP_LessPure_NO_Comb_83_02_PC",    1371, 1403, "Lessmann_Pure",   "NonOil", "Dataset A Full-Train (Total-Level FE): Lessmann Pure 1371-1403 (Tr 83-02, 30 prov)"),
        ("P4_30_Full_LessEq1_NO_71_03_Tr01",   "P4_Full_1371_1403", df30, "30_Prov", "GDP_LessPure_NO_LessEq1_83_01_PC", 1371, 1403, "Lessmann_ExactEq1","NonOil", "Lessmann Exact Eq.1 (ln GDPpc on ln NTL_mean, zero shared denom) 1371-1403 (30 prov)"),
        ("P4_30_Full_HendEq1_NO_71_03_Tr01",   "P4_Full_1371_1403", df30, "30_Prov", "GDP_HendOptW_NO_LessEq1_83_01_PC", 1371, 1403, "Henderson_OptW",  "NonOil", "Henderson Composite + Lessmann Exact Eq.1 Backcast/Forecast 1371-1403 (w=0.820, 30 prov)"),
        ("P4_31_Full_LessEq1_NO_71_03_Tr01",   "P4_Full_1371_1403", df31, "31_Prov", "GDP_LessPure_NO_LessEq1_83_01_PC", 1371, 1403, "Lessmann_ExactEq1","NonOil", "31-Prov Lessmann Exact Eq.1 Backcast/Forecast 1371-1403 (Non-Oil, 31 prov)"),
        ("P4_30_Full_HendOptW_NO_71_03_Tr01",  "P4_Full_1371_1403", df30, "30_Prov", "GDP_HendOptW_NO_Comb_83_01_PC",   1371, 1403, "Henderson_OptW",  "NonOil", "Dataset B ROBUSTNESS: Henderson Composite 1371-1403 (w=0.820, Non-Oil, 30 prov)"),
        ("P4_30_Full_Hend48_NO_71_03_Tr01",    "P4_Full_1371_1403", df30, "30_Prov", "GDP_HendIran48_NO_Comb_83_01_PC", 1371, 1403, "Henderson_5050",  "NonOil", "Henderson Iran w=0.484 Composite 1371-1403 (Non-Oil, 30 prov)"),
        ("P4_30_Full_LessHyb_NO_71_03_Tr01",   "P4_Full_1371_1403", df30, "30_Prov", "GDP_LessHyb_NO_Comb_83_01_PC",    1371, 1403, "Lessmann_Hybrid", "NonOil", "Actual 83-01 + Raw Lessmann Backcast/Forecast 1371-1403 (Non-Oil, 30 prov)"),
        ("P4_30_Full_LessHyb_NO_71_03_Tr02",   "P4_Full_1371_1403", df30, "30_Prov", "GDP_LessHyb_NO_Comb_83_02_PC",    1371, 1403, "Lessmann_Hybrid", "NonOil", "Actual 83-02 + Raw Lessmann Backcast/Forecast 1371-1403 (Non-Oil, 30 prov)"),
        ("P4_30_Full_LessChain_NO_71_03_Tr01", "P4_Full_1371_1403", df30, "30_Prov", "GDP_LessChain_NO_Comb_83_01_PC",  1371, 1403, "Lessmann_Chain",  "NonOil", "Actual 83-01 + Chain-Linked Lessmann Growth 1371-1403 (Non-Oil, 30 prov)"),
        ("P4_30_Full_LessChain_NO_71_03_Tr02", "P4_Full_1371_1403", df30, "30_Prov", "GDP_LessChain_NO_Comb_83_02_PC",  1371, 1403, "Lessmann_Chain",  "NonOil", "Actual 83-02 + Chain-Linked Lessmann Growth 1371-1403 (Non-Oil, 30 prov)"),
        ("P4_30_Full_LessCens_NO_71_03",       "P4_Full_1371_1403", df30, "30_Prov", "GDP_LessPure_NO_LessCens_83_01_PC",1371, 1403, "Lessmann_Pure",  "NonOil", "Lessmann + Top/Low-Coded Pixel Controls 1371-1403 (Non-Oil, 30 prov)"),
        ("P4_30_Full_LessDyn10km_NO_71_03",    "P4_Full_1371_1403", df30, "30_Prov", "GDP_LessPure_NO_Dyn10km_83_01_PC", 1371, 1403, "Lessmann_Pure",  "NonOil", "Lessmann Dynamic 10km Flare Mask 1371-1403 (Non-Oil, 30 prov)"),
        ("P4_30_Full_LessMask5km_NO_71_03",    "P4_Full_1371_1403", df30, "30_Prov", "GDP_LessPure_NO_Mask5km_83_01_PC", 1371, 1403, "Lessmann_Pure",  "NonOil", "Lessmann Static 5km Flare Mask 1371-1403 (Non-Oil, 30 prov)"),
        ("P4_30_Full_LessUnmask_NO_71_03",     "P4_Full_1371_1403", df30, "30_Prov", "GDP_LessPure_NO_Unmask_83_01_PC",  1371, 1403, "Lessmann_Pure",  "NonOil", "Lessmann Unmasked NTL 1371-1403 (Non-Oil, 30 prov)"),
        ("P4_30_Full_LessPure_Tot_71_03",      "P4_Full_1371_1403", df30, "30_Prov", "GDP_LessPure_Tot_Comb_83_01_PC",   1371, 1403, "Lessmann_Pure",  "Total",  "Dataset A Total GDP Robustness 1371-1403 (10km, 30 prov)"),
        ("P4_30_Full_HendOptW_Tot_71_03",      "P4_Full_1371_1403", df30, "30_Prov", "GDP_HendOptW_Tot_Comb_83_01_PC",   1371, 1403, "Henderson_OptW", "Total",  "Dataset B Total GDP Robustness 1371-1403 (10km, 30 prov)"),
        ("P4_31_Full_LessPure_NO_71_03_Tr01",  "P4_Full_1371_1403", df31, "31_Prov", "GDP_LessPure_NO_Comb_83_01_PC",    1371, 1403, "Lessmann_Pure",  "NonOil", "31-Province Exploratory Backcast/Forecast 1371-1403 (Lessmann Pure, Non-Oil)"),
        ("P4_31_Full_LessPure_NO_71_03_Tr02",  "P4_Full_1371_1403", df31, "31_Prov", "GDP_LessPure_NO_Comb_83_02_PC",    1371, 1403, "Lessmann_Pure",  "NonOil", "31-Province Exploratory Backcast/Forecast 1371-1403 (Tr 83-02 unbal., Non-Oil)"),
        ("P4_31_Full_LessPure_Tot_71_03",      "P4_Full_1371_1403", df31, "31_Prov", "GDP_LessPure_Tot_Comb_83_01_PC",   1371, 1403, "Lessmann_Pure",  "Total",  "31-Province Exploratory Backcast/Forecast 1371-1403 (Lessmann Pure, Total)"),
    ]

    rows = []
    for tid, grp, dsrc, glbl, col_pc, y0, y1, mfam, gtype, desc in catalog_specs:
        sub = dsrc[(dsrc["Year_SH"] >= y0) & (dsrc["Year_SH"] <= y1)]
        for yr, g_yr in sub.groupby("Year_SH"):
            if g_yr[col_pc].isna().any():
                continue
            res = compute_ge_and_gini(g_yr[col_pc].values, g_yr["Population"].values)
            if res is not None:
                res.update({
                    "Trend_ID": tid,
                    "Group": grp,
                    "Geography": glbl,
                    "Method_Family": mfam,
                    "GDP_Target": gtype,
                    "Window_SH": f"{y0}-{y1}",
                    "Year_SH": int(yr),
                    "Year_Gregorian": int(yr + 621),
                    "Description": desc,
                })
                rows.append(res)

    prov_ineq = pd.DataFrame(rows).merge(hies_df, on="Year_SH", how="left")

    # Also add Regression-Free Direct 50-50 Index Blend (0.5 * Gini(GDP) + 0.5 * Gini(NTL)) for 1383-1402 & 1391-1402!
    def add_direct_index_blend(id_new, grp_new, id_gdp, id_ntl, y0, y1, glbl, desc_new):
        g_df = prov_ineq[prov_ineq["Trend_ID"] == id_gdp].set_index("Year_SH")
        n_df = prov_ineq[prov_ineq["Trend_ID"] == id_ntl].set_index("Year_SH")
        common_yrs = [y for y in range(y0, y1 + 1) if y in g_df.index and y in n_df.index]
        blend_rows = []
        idx_cols = ["Weighted_Gini", "Unweighted_Gini", "GE_m1", "GE_0_MLD", "GE_0p5", "GE_1_Theil", "GE_2", "Weighted_CV", "Weighted_P90_P10"]
        for yr in common_yrs:
            rec = {
                "Trend_ID": id_new, "Group": grp_new, "Geography": glbl,
                "Method_Family": "Direct_IndexBlend", "GDP_Target": "NonOil",
                "Window_SH": f"{y0}-{y1}", "Year_SH": int(yr), "Year_Gregorian": int(yr + 621),
                "Description": desc_new, "Weighted_Mean": np.nan,
                "N_Units": int(g_df.loc[yr, "N_Units"]),
                "HIES_Gini": float(g_df.loc[yr, "HIES_Gini"]),
                "HIES_Gini_Status": g_df.loc[yr, "HIES_Gini_Status"],
            }
            for ic in idx_cols:
                rec[ic] = 0.50 * float(g_df.loc[yr, ic]) + 0.50 * float(n_df.loc[yr, ic])
            blend_rows.append(rec)
        return pd.DataFrame(blend_rows)

    b1 = add_direct_index_blend(
        "P1_30_VIIRS_DirectIdxBlend50_91_02", "P1_VIIRS_Overlap",
        "P0_30_Obs_Official_NO_90_02", "P0_30_NTL_VIIRS10km_91_03", 1391, 1402, "30_Prov",
        "Regression-Free 50-50 Index Blend: 0.5*Ineq(Official GDP) + 0.5*Ineq(VIIRS NTL) (30 prov, 1391-1402)",
    )
    b2 = add_direct_index_blend(
        "P3_30_Comb_DirectIdxBlend50_83_02", "P3_Observed_1383_1402",
        "P0_30_Obs_Spliced_NO_83_02", "P0_30_NTL_Comb10km_71_03", 1383, 1402, "30_Prov",
        "Regression-Free 50-50 Index Blend: 0.5*Ineq(Spliced GDP) + 0.5*Ineq(Combined NTL) (30 prov, 1383-1402)",
    )
    prov_ineq = pd.concat([prov_ineq, b1, b2], ignore_index=True)

    # Add explicit sub-window membership flags for multi-horizon analysis
    prov_ineq["In_1375_1403_CensusWeightedEra"] = (prov_ineq["Year_SH"] >= 1375).astype(int)
    prov_ineq["In_1379_1403_RegAccountsEra"] = (prov_ineq["Year_SH"] >= 1379).astype(int)
    prov_ineq["In_1383_1403_30ProvObsEra"] = (prov_ineq["Year_SH"] >= 1383).astype(int)
    prov_ineq["In_1392_1403_CleanVIIRSEra"] = (prov_ineq["Year_SH"] >= 1392).astype(int)
    return prov_ineq


def run_trend_evaluation_audit(prov_ineq, chk28):
    """
    Quantitative evaluation of all provincial trends against observed real Non-Oil GDP inequality,
    seam continuity at 1382->1383 and 1402->1403, and 28-unit 1379-1382 historical SCI accounts.
    """
    piv_g = prov_ineq.pivot(index="Year_SH", columns="Trend_ID", values="Weighted_Gini")
    obs30 = piv_g["P0_30_Obs_Spliced_NO_83_02"].dropna()

    eval_rows = []
    meta = prov_ineq.drop_duplicates("Trend_ID").set_index("Trend_ID")
    for tid in piv_g.columns:
        s = piv_g[tid].dropna()
        common = s.index.intersection(obs30.index)
        if len(common) >= 5:
            r_lvl = float(np.corrcoef(s.loc[common], obs30.loc[common])[0, 1])
            mae_lvl = float(np.mean(np.abs(s.loc[common] - obs30.loc[common])))
            ds = s.loc[common].diff().dropna()
            do = obs30.loc[common].diff().dropna()
            r_diff = float(np.corrcoef(ds, do)[0, 1]) if len(ds) >= 4 else np.nan
        else:
            r_lvl, mae_lvl, r_diff = np.nan, np.nan, np.nan

        # Seam jump diagnostic at 1382->1383 (backcast boundary) vs average normal |dGini|
        normal_step = float(s.diff().abs().median()) if len(s) >= 5 else np.nan
        seam_82_83 = float(abs(s.loc[1383] - s.loc[1382])) if (1382 in s.index and 1383 in s.index) else np.nan
        seam_02_03 = float(abs(s.loc[1403] - s.loc[1402])) if (1402 in s.index and 1403 in s.index) else np.nan

        eval_rows.append({
            "Trend_ID": tid,
            "Group": meta.loc[tid, "Group"],
            "Geography": meta.loc[tid, "Geography"],
            "Method_Family": meta.loc[tid, "Method_Family"],
            "GDP_Target": meta.loc[tid, "GDP_Target"],
            "Window_SH": meta.loc[tid, "Window_SH"],
            "N_Years": int(len(s)),
            "Mean_Gini": float(s.mean()),
            "Gini_Start": float(s.iloc[0]),
            "Gini_End": float(s.iloc[-1]),
            "Change_Start_to_End": float(s.iloc[-1] - s.iloc[0]),
            "Corr_with_ObsNonOil_83_02": r_lvl,
            "FirstDiff_Corr_with_ObsNonOil": r_diff,
            "MAE_vs_ObsNonOil_83_02": mae_lvl,
            "Median_Annual_AbsStep": normal_step,
            "Seam_AbsJump_1382_1383": seam_82_83,
            "Seam_AbsJump_1402_1403": seam_02_03,
        })
    eval_df = pd.DataFrame(eval_rows)

    # Also evaluate 28-unit 1379-1382 historical Gini accuracy!
    g28_rows = []
    for yr, grp in chk28.groupby("Year_SH"):
        r_obs = compute_ge_and_gini((grp["GDP_Spliced28_NonOil_1400"] * 1e6 / grp["Population"]).values, grp["Population"].values)
        r_pur = compute_ge_and_gini((grp["GDP_LessPure_NO_Comb_83_01"] * 1e6 / grp["Population"]).values, grp["Population"].values)
        r_eq1 = compute_ge_and_gini((grp["GDP_LessPure_NO_LessEq1_83_01"] * 1e6 / grp["Population"]).values, grp["Population"].values)
        r_chn = compute_ge_and_gini((grp["GDP_LessChain_NO_Comb_83_01"] * 1e6 / grp["Population"]).values, grp["Population"].values)
        g28_rows.append({
            "Year_SH": int(yr),
            "In_Backcast_Test_1379_1382": int(yr <= 1382),
            "Gini28_Actual_SCI": r_obs["Weighted_Gini"],
            "Gini28_Lessmann_TotalFE": r_pur["Weighted_Gini"],
            "Gini28_Lessmann_ExactEq1": r_eq1["Weighted_Gini"],
            "Gini28_Lessmann_Chain": r_chn["Weighted_Gini"],
            "Theil28_Actual_SCI": r_obs["GE_1_Theil"],
            "Theil28_Lessmann_TotalFE": r_pur["GE_1_Theil"],
            "Theil28_Lessmann_ExactEq1": r_eq1["GE_1_Theil"],
            "Theil28_Lessmann_Chain": r_chn["GE_1_Theil"],
        })
    g28_df = pd.DataFrame(g28_rows)
    return eval_df, g28_df


def build_selected_master_time_series(prov_ineq, urb_ineq, hies_df):
    """
    Assemble the clean wide time-series table (1371-1403 SH, 33 rows) of SELECTED MASTER TRENDS
    across Gini, GE(0)=MLD, GE(1)=Theil, and GE(-1) for Stata regressions & co-movement charts with HIES Gini!
    """
    ts = hies_df[hies_df["Year_SH"].between(1371, 1403)].copy().sort_values("Year_SH").reset_index(drop=True)
    ts["Year_Gregorian"] = ts["Year_SH"] + 621
    ts["HIES_Is_Weighted"] = (ts["HIES_Gini_Status"] == "weighted").astype(int)

    # Selected Provincial Trends (both Gini, Theil GE(1), MLD GE(0), GE(-1)):
    selected_prov_map = {
        # 1. Primary 33-Year Long-Run Reconstructed Series (Dataset A: Lessmann Total-Level FE, 30-Prov Non-Oil 10km)
        "P4_30_Full_LessPure_NO_71_03_Tr01": "Prov30_LessPure_NO",
        # 2. Lessmann Exact Eq.1 33-Year Series (ln GDPpc on ln NTL_mean, zero shared denom, CRS pop-scaled)
        "P4_30_Full_LessEq1_NO_71_03_Tr01": "Prov30_LessEq1_NO",
        # 3. Primary Composite 33-Year Series (Dataset B: Henderson Optimal Composite w=0.820 + Total-FE / ExactEq1)
        "P4_30_Full_HendOptW_NO_71_03_Tr01": "Prov30_HendOptW_NO",
        "P4_30_Full_HendEq1_NO_71_03_Tr01": "Prov30_HendEq1_NO",
        # 4. Chain-Linked Observed + Lessmann Growth Extension (1383-1402 actual + smooth growth backcast/forecast)
        "P4_30_Full_LessChain_NO_71_03_Tr02": "Prov30_LessChain_NO",
        # 4. Pure Observed/Spliced Non-Oil GDP Benchmark (1383-1402, zero NTL modeling!)
        "P0_30_Obs_Spliced_NO_83_02": "Prov30_ObsSpliced_NO",
        # 5. Pure Official Base-1400 Non-Oil GDP (30-Prov & 31-Prov, 1390-1402)
        "P0_30_Obs_Official_NO_90_02": "Prov30_ObsOff_NO",
        "P0_31_Obs_Official_NO_90_02": "Prov31_ObsOff_NO",
        # 6. Modern 31-Province VIIRS-Calibrated Forward Series (1391-1403: Pure & Chain)
        "P2_31_VIIRS_LessPure_NO_91_03_Tr02": "Prov31_VIIRSLess_NO",
        "P2_31_VIIRS_LessChain_NO_91_03_Tr02": "Prov31_VIIRSChain_NO",
        # 7. 31-Province Exploratory Full Backcast/Forecast (1371-1403)
        "P4_31_Full_LessPure_NO_71_03_Tr01": "Prov31_LessPure_NO",
        # 8. Total GDP Robustness (Dataset A 30-Prov Total GDP)
        "P4_30_Full_LessPure_Tot_71_03": "Prov30_LessPure_Tot",
        # 9. Pure Provincial NTL Benchmarks (30-Prov Combined 1371-1403 & 31-Prov VIIRS 1391-1403)
        "P0_30_NTL_Comb10km_71_03": "Prov30_PureNTL_10km",
        "P0_31_NTL_VIIRS10km_91_03": "Prov31_PureVIIRS_10km",
    }

    for tid, short in selected_prov_map.items():
        sub = prov_ineq[prov_ineq["Trend_ID"] == tid].set_index("Year_SH")
        ts[f"Gini_{short}"] = ts["Year_SH"].map(sub["Weighted_Gini"])
        ts[f"Theil_{short}"] = ts["Year_SH"].map(sub["GE_1_Theil"])
        ts[f"MLD_{short}"] = ts["Year_SH"].map(sub["GE_0_MLD"])
        ts[f"GEm1_{short}"] = ts["Year_SH"].map(sub["GE_m1"])

    # Selected Urban Satellite-City Trends (1391-1403 / 2012-2024; clean analysis uses Year_SH >= 1392 [2013-2024])
    selected_urb_map = [
        ("mask10km",     "Fixed_2018", 5, "Urb_FixT5_10km"),
        ("mask10km_dyn", "Fixed_2018", 5, "Urb_FixT5_10kmDyn"),
        ("mask10km",     "Fixed_2018", 3, "Urb_FixT3_10km"),
        ("mask10km",     "Dynamic",    5, "Urb_DynT5_10km"),
        ("mask10km",     "Dynamic",    3, "Urb_DynT3_10km"),
        ("unmasked",     "Fixed_2018", 5, "Urb_FixT5_Unmask"),
    ]
    for mreg, bmod, thr, short in selected_urb_map:
        sub = urb_ineq[(urb_ineq["Mask_Regime"] == mreg) & (urb_ineq["Boundary_Model"] == bmod) & (urb_ineq["Threshold"] == thr)].set_index("Year_SH")
        ts[f"Gini_{short}"] = ts["Year_SH"].map(sub["Weighted_Gini"])
        ts[f"Theil_{short}"] = ts["Year_SH"].map(sub["GE_1_Theil"])
        ts[f"MLD_{short}"] = ts["Year_SH"].map(sub["GE_0_MLD"])
        ts[f"GEm1_{short}"] = ts["Year_SH"].map(sub["GE_m1"])
        ts[f"GE2_{short}"] = ts["Year_SH"].map(sub["GE_2"])

    return ts


def main():
    df30 = pd.read_csv(OUT_DATA / "Provincial_Panel_30provs_1371_1403.csv")
    df31 = pd.read_csv(OUT_DATA / "Provincial_Panel_31provs_1371_1403.csv")
    chk28 = pd.read_csv(OUT_DATA / "Historical_28Units_Backcast_Check_1379_1402.csv")
    hies_df = df30[["Year_SH", "HIES_Gini", "HIES_Gini_Status"]].drop_duplicates().sort_values("Year_SH")

    print("[1/4] Computing full GE(alpha) & Gini suite for all 20 Urban satellite-city variants...")
    urb_ineq = build_urban_inequality_complete(hies_df)
    urb_ineq.to_csv(OUT_DATA / "Urban_Inequality_AllVariants_GE_1391_1403.csv", index=False, encoding="utf-8-sig")
    urb_ineq.to_stata(OUT_DATA / "Urban_Inequality_AllVariants_GE_1391_1403.dta", write_index=False, version=118)

    print("[2/4] Computing full GE(alpha) & Gini suite for all 51 Provincial dataset/window/geography variants...")
    prov_ineq = build_provincial_inequality_catalog(df30, df31, hies_df)
    prov_ineq.to_csv(OUT_DATA / "Provincial_Inequality_AllTrends_GE_1371_1403.csv", index=False, encoding="utf-8-sig")
    prov_st = prov_ineq.drop(columns=["Description"]).copy()
    prov_st.to_stata(OUT_DATA / "Provincial_Inequality_AllTrends_GE_1371_1403.dta", write_index=False, version=118)

    print("[3/4] Running quantitative Trend Diagnostics & Selection Audit (incl. 28-unit 1379-1382 check & seam jumps)...")
    eval_df, g28_df = run_trend_evaluation_audit(prov_ineq, chk28)
    eval_df.to_csv(OUT_DATA / "Provincial_Trends_Evaluation_Matrix.csv", index=False, encoding="utf-8-sig")
    g28_df.to_csv(OUT_DATA / "Historical_28Units_Inequality_Check_1379_1402.csv", index=False, encoding="utf-8-sig")

    print("[4/4] Assembling Selected Master Trends vs. HIES Gini time-series (.csv & Stata .dta)...")
    ts_master = build_selected_master_time_series(prov_ineq, urb_ineq, hies_df)
    ts_master.to_csv(OUT_DATA / "Selected_Trends_vs_HIES_Master_1371_1403.csv", index=False, encoding="utf-8-sig")
    ts_st = ts_master.copy()
    for c in ts_st.columns:
        assert len(c) <= 32, f"Column too long for Stata: {c}"
    ts_st.to_stata(OUT_DATA / "Selected_Trends_vs_HIES_Master_1371_1403.dta", write_index=False, version=118)

    print("\n=== HISTORICAL 28-UNIT 1379-1382 OUT-OF-SAMPLE GINI & THEIL CHECK ===")
    print(g28_df[g28_df["Year_SH"] <= 1385].round(4).to_string(index=False))

    print("\n=== KEY PROVINCIAL TRENDS EVALUATION SNAPSHOT ===")
    key_ids = [
        "P0_30_Obs_Spliced_NO_83_02",
        "P4_30_Full_LessPure_NO_71_03_Tr01",
        "P4_30_Full_HendOptW_NO_71_03_Tr01",
        "P4_30_Full_LessChain_NO_71_03_Tr02",
        "P4_30_Full_LessHyb_NO_71_03_Tr02",
        "P4_31_Full_LessPure_NO_71_03_Tr01",
        "P2_30_VIIRS_LessPure_NO_91_03_Tr02",
        "P2_31_VIIRS_LessPure_NO_91_03_Tr02",
        "P2_30_Comb_LessPure_NO_91_03_Tr01",
        "P1_30_VIIRS_DirectShare50_91_02",
        "P3_30_Comb_DirectIdxBlend50_83_02",
        "P0_30_NTL_Comb10km_71_03",
    ]
    cols_ev = ["Trend_ID", "Window_SH", "Mean_Gini", "Gini_Start", "Gini_End", "Corr_with_ObsNonOil_83_02", "FirstDiff_Corr_with_ObsNonOil", "Seam_AbsJump_1382_1383", "Seam_AbsJump_1402_1403"]
    print(eval_df[eval_df["Trend_ID"].isin(key_ids)][cols_ev].round(4).to_string(index=False))
    print("\nStep 3 complete!")


if __name__ == "__main__":
    main()
