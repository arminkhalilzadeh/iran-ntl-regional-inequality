"""
Step 5 (Carbon Pipeline): Automated LaTeX Table Builder for Archive Working Paper & Writing Sample
==================================================================================================
Generates publication-ready booktabs LaTeX tables in Carbon/Tables/ directly from verified CSVs
in Carbon/Data/ so every single number in both manuscripts matches the Stata & Python outputs.
"""
import os
from pathlib import Path
import numpy as np
import pandas as pd

CARBON_DIR = Path(os.environ.get("THESIS_ROOT", r"c:\Users\ars\Desktop\Econ\Thesis")) / "Carbon"
DATA_DIR = CARBON_DIR / "Data"
TAB_DIR = CARBON_DIR / "Tables"
TAB_DIR.mkdir(parents=True, exist_ok=True)


def fmt(v, d=4):
    if pd.isna(v):
        return "--"
    return f"{float(v):.{d}f}"


def fmt_signed(v, d=4):
    if pd.isna(v):
        return "--"
    return f"${float(v):+.{d}f}$"


def main():
    ts = pd.read_csv(DATA_DIR / "Selected_Trends_vs_HIES_Master_1371_1403.csv")
    urb = pd.read_csv(DATA_DIR / "Urban_Inequality_AllVariants_GE_1391_1403.csv")
    prov_all = pd.read_csv(DATA_DIR / "Provincial_Inequality_AllTrends_GE_1371_1403.csv")
    eval_df = pd.read_csv(DATA_DIR / "Provincial_Trends_Evaluation_Matrix.csv")
    oos = pd.read_csv(DATA_DIR / "Provincial_OOS_Validation_Suite.csv")
    g28 = pd.read_csv(DATA_DIR / "Historical_28Units_Inequality_Check_1379_1402.csv")
    st_cal = pd.read_csv(DATA_DIR / "Stata_Calibration_Results.csv")
    st_comov = pd.read_csv(DATA_DIR / "Stata_HIES_Comovement_Results.csv")

    # 1. Appendix Table A: Full 33-Year Annual Provincial & HIES Gini Series (1371-1403 SH)
    lines_a = [
        r"\begin{table}[htbp]\centering\scriptsize",
        r"\caption{Annual Provincial Spatial Inequality (Selected 30- and 31-Province Series) and Official SCI HIES Gini, 1371--1403 SH}",
        r"\label{tab:app_annual_prov}",
        r"\setlength{\tabcolsep}{4pt}",
        r"\begin{tabular}{ccccccccc}",
        r"\toprule",
        r"SH & Greg. & Obs.\ Non-Oil & Hend.\ Comp. & Less.\ Chain & Less.\ Dataset A & Less.\ Eq.\,(1) & 31-Prov VIIRS & Official SCI \\",
        r"Year & Year & (30p, 83--02) & (Dataset B) & (30p, 71--03) & (Total-FE, 30p) & (CRS-FE, 30p) & Chain (91--03) & HIES Gini \\",
        r"\midrule",
    ]
    for _, r in ts.iterrows():
        sh = int(r["Year_SH"])
        gr = int(r["Year_Gregorian"])
        flag = "$^{*}$" if r["HIES_Is_Weighted"] == 0 else ""
        lines_a.append(
            f"{sh} & {gr} & {fmt(r['Gini_Prov30_ObsSpliced_NO'])} & {fmt(r['Gini_Prov30_HendOptW_NO'])} & "
            f"{fmt(r['Gini_Prov30_LessChain_NO'])} & {fmt(r['Gini_Prov30_LessPure_NO'])} & "
            f"{fmt(r['Gini_Prov30_LessEq1_NO'])} & {fmt(r['Gini_Prov31_VIIRSChain_NO'])} & "
            f"{fmt(r['HIES_Gini'])}{flag} \\\\"
        )
    lines_a += [
        r"\bottomrule",
        r"\end{tabular}",
        r"\par\vspace{3pt}\begin{minipage}{0.96\textwidth}\scriptsize \textit{Notes:} All spatial series report population-weighted Gini coefficients on per-capita levels. Asterisks ($^{*}$) in 1371 and 1373 denote years flagged as unweighted in SCI's official HIES summary table; all years from 1375 to 1403 SH are weighted.\end{minipage}",
        r"\end{table}",
    ]
    (TAB_DIR / "App_TableA_Annual_Provincial_33yr.tex").write_text("\n".join(lines_a), encoding="utf-8")

    # 2. Appendix Table B: Annual Urban GE(alpha) & Gini (Fixed 2018 T=5, 10km Static vs Dynamic vs Unmasked, 2012-2024)
    u_f5_10 = urb[(urb["Mask_Regime"] == "mask10km") & (urb["Boundary_Model"] == "Fixed_2018") & (urb["Threshold"] == 5)].sort_values("Year_SH")
    u_f5_dyn = urb[(urb["Mask_Regime"] == "mask10km_dyn") & (urb["Boundary_Model"] == "Fixed_2018") & (urb["Threshold"] == 5)].set_index("Year_SH")
    u_f3_10 = urb[(urb["Mask_Regime"] == "mask10km") & (urb["Boundary_Model"] == "Fixed_2018") & (urb["Threshold"] == 3)].set_index("Year_SH")
    u_unm = urb[(urb["Mask_Regime"] == "unmasked") & (urb["Boundary_Model"] == "Fixed_2018") & (urb["Threshold"] == 5)].set_index("Year_SH")

    lines_b = [
        r"\begin{table}[htbp]\centering\footnotesize",
        r"\caption{Annual Urban Satellite-City Spatial Inequality: Full $\text{GE}(\alpha)$ Suite and Mask Sensitivity, 1391--1403 SH (2012--2024)}",
        r"\label{tab:app_annual_urban}",
        r"\resizebox{\textwidth}{!}{%",
        r"\begin{tabular}{ccccccccccc}",
        r"\toprule",
        r"SH & Greg. & \multicolumn{6}{c}{Primary Urban Series: Fixed 2018, $T=5$, Static 10 km Mask} & Dyn.\ 10 km & Fixed $T=3$ & Unmasked \\",
        r"\cmidrule(lr){3-8}",
        r"Year & Year & Gini & $\text{GE}(-1)$ & $\text{GE}(0)$ (MLD) & $\text{GE}(0.5)$ & $\text{GE}(1)$ (Theil) & $\text{GE}(2)_{\text{p99}}$ & Gini ($T=5$) & Gini (10 km) & Gini ($T=5$) \\",
        r"\midrule",
    ]
    for _, r in u_f5_10.iterrows():
        sh = int(r["Year_SH"])
        gr = int(r["Year"])
        prov_tag = r"$^{\dagger}$" if gr == 2012 else ""
        lines_b.append(
            f"{sh}{prov_tag} & {gr} & {fmt(r['Weighted_Gini'])} & {fmt(r['GE_m1'])} & {fmt(r['GE_0_MLD'])} & "
            f"{fmt(r['GE_0p5'])} & {fmt(r['GE_1_Theil'])} & {fmt(r['GE_2_Winsor99'])} & "
            f"{fmt(u_f5_dyn.loc[sh, 'Weighted_Gini'])} & {fmt(u_f3_10.loc[sh, 'Weighted_Gini'])} & "
            f"{fmt(u_unm.loc[sh, 'Weighted_Gini'])} \\\\"
        )
    lines_b += [
        r"\bottomrule",
        r"\end{tabular}%",
        r"}",
        r"\par\vspace{3pt}\begin{minipage}{\textwidth}\scriptsize \textit{Notes:} Population-weighted indices of urban NTL per capita (sum radiance / mass-conserving GHSL population) across inhabited clusters ($\text{pop}\ge 100$). $^{\dagger}$Year 2012 (1391 SH) is a provisional April--December VIIRS composite; headline analyses use 2013--2024 (1392--1403 SH). $\text{GE}(2)_{\text{p99}}$ winsorizes per-capita radiance at the 99th percentile to control for a single industrial outlier cluster in 2022.\end{minipage}",
        r"\end{table}",
    ]
    (TAB_DIR / "App_TableB_Annual_Urban_13yr.tex").write_text("\n".join(lines_b), encoding="utf-8")

    # 3. Clean Summary Table of Urban Variants (2013-2024)
    u13 = urb[urb["Year_SH"] >= 1392]
    urb_rows = []
    for mreg, mlbl in [
        ("mask10km", "Static 10 km (Primary)"),
        ("mask10km_dyn", "Dynamic 10 km (BCM$>$0)"),
        ("mask5km", "Static 5 km"),
        ("unmasked", "Unmasked VIIRS (v1.0)"),
    ]:
        for bmod, thr in [("Fixed_2018", 5), ("Fixed_2018", 3), ("Dynamic", 5)]:
            if mreg in ("mask5km",) and (bmod, thr) == ("Dynamic", 5):
                continue
            s = u13[(u13["Mask_Regime"] == mreg) & (u13["Boundary_Model"] == bmod) & (u13["Threshold"] == thr)].sort_values("Year_SH")
            g92 = float(s.loc[s["Year_SH"] == 1392, "Weighted_Gini"].iloc[0])
            g01 = float(s.loc[s["Year_SH"] == 1401, "Weighted_Gini"].iloc[0])
            g03 = float(s.loc[s["Year_SH"] == 1403, "Weighted_Gini"].iloc[0])
            t92 = float(s.loc[s["Year_SH"] == 1392, "GE_1_Theil"].iloc[0])
            t03 = float(s.loc[s["Year_SH"] == 1403, "GE_1_Theil"].iloc[0])
            m92 = float(s.loc[s["Year_SH"] == 1392, "GE_0_MLD"].iloc[0])
            m03 = float(s.loc[s["Year_SH"] == 1403, "GE_0_MLD"].iloc[0])
            urb_rows.append((mlbl, bmod.replace("_", " "), thr, int(round(s["N_Units"].mean())), g92, g01, g03, g03 - g92, m92, m03, t92, t03))

    lines_u = [
        r"\begin{table}[htbp]\centering\footnotesize",
        r"\caption{Urban Spatial Inequality Across City Definitions, Flare Masks, and $\text{GE}(\alpha)$ Indices (1392--1403 SH / 2013--2024)}",
        r"\label{tab:urban_summary}",
        r"\resizebox{\textwidth}{!}{%",
        r"\begin{tabular}{llccccccccc}",
        r"\toprule",
        r"Flare-Mask Regime & Boundary & $T$ & Cities & Gini 1392 & Gini 1401 & Gini 1403 & $\Delta$ Gini & MLD 1392$\to$1403 & Theil 1392$\to$1403 \\",
        r"\midrule",
    ]
    for mlbl, bm, thr, nc, g92, g01, g03, dg, m92, m03, t92, t03 in urb_rows:
        lines_u.append(
            f"{mlbl} & {bm} & {thr} & {nc:,} & {g92:.4f} & {g01:.4f} & {g03:.4f} & ${dg:+.4f}$ & "
            f"{m92:.3f}$\\to${m03:.3f} & {t92:.3f}$\\to${t03:.3f} \\\\"
        )
    lines_u += [
        r"\bottomrule",
        r"\end{tabular}%",
        r"}",
        r"\par\vspace{3pt}\begin{minipage}{\textwidth}\scriptsize \textit{Notes:} Cities column reports average inhabited clusters ($\text{GHSL pop}\ge 100$) over 2013--2024 (excluding provisional 2012). Pixel-level buffers mask gas flares prior to clustering while protecting pixels classified as urban in \texttt{GHS-SMOD 2020} ($\ge 21$).\end{minipage}",
        r"\end{table}",
    ]
    (TAB_DIR / "Paper_Table_Urban_Summary.tex").write_text("\n".join(lines_u), encoding="utf-8")

    # Print key exact numbers for verification
    print("=== VERIFIED HEADLINE NUMBERS FOR PROSE ===")
    print("HIES Gini 1371, 1375, 1383, 1392, 1397, 1401, 1403:")
    print(ts[ts["Year_SH"].isin([1371, 1375, 1383, 1390, 1392, 1397, 1401, 1402, 1403])][
        ["Year_SH", "HIES_Gini", "Gini_Prov30_ObsSpliced_NO", "Gini_Prov30_HendOptW_NO",
         "Gini_Prov30_LessPure_NO", "Gini_Prov30_LessEq1_NO", "Gini_Prov31_VIIRSChain_NO", "Gini_Urb_FixT5_10km"]
    ].round(4).to_string(index=False))


if __name__ == "__main__":
    main()
