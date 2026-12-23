"""
Reproducible End-to-End Provincial Master Pipeline (1371-1403 SH / 1992-2024)
===========================================================================
Rebuilds the entire provincial dataset directly from raw sources on disk:
  1. Primary 30-unit panel (1371-1403 SH, Tehran+Alborz merged)
  2. Sensitivity 31-unit panel (1390-1403 SH, Tehran & Alborz separate)
  3. Strictly separated GDP columns:
       - GDP_Official_*_1400 (1390-1402 SH, SCI constant 1400)
       - GDP_Spliced_*_1400  (1383-1402 SH, deflated & backward-spliced)
       - GDP_A_*             (1371-1403 SH, Lessmann & Seidel 2017 FE + trend + smearing)
       - GDP_B_*             (1371-1403 SH, error-variance-weighted composite)
     for both Non-Oil GDP (primary) and Total GDP (robustness).
  4. Native-linked provincial NTL (DMSP_cal 1992-2013 + VIIRS_native 2012-2024)
     with 10km flare mask (primary, GHS-SMOD>=21 protected), 5km mask, and unmasked.
  5. Automated out-of-sample backcast (1390-1394) & holdout (1402) validation.
  6. Population-weighted & unweighted inequality indices (Gini, MLD, Theil T, GE(-1), CV, P90/P10)
     merged with national HIES household expenditure Gini (1371-1403 SH).

Outputs written to: My_thesis/Data/Master_Panel/
  - Provincial_Master_30units_1371_1403.csv / .dta
  - Provincial_Sensitivity_31units_1390_1403.csv / .dta
  - Provincial_Inequality_Indices_30units.csv
  - Provincial_Inequality_Indices_31units.csv
  - Provincial_Master_Pipeline_Outputs.xlsx
"""
import os
from pathlib import Path
import warnings
import numpy as np
import pandas as pd
import openpyxl

warnings.filterwarnings("ignore", category=UserWarning)

ROOT = Path(os.environ.get("THESIS_ROOT", r"c:\Users\ars\Desktop\Econ\Thesis")) / "My_thesis"
DATA = ROOT / "Data"
OUT = DATA / "Master_Panel"
OUT.mkdir(parents=True, exist_ok=True)


def norm_fa(s):
    """Normalize Arabic/Persian characters and whitespace for reliable merges."""
    if pd.isna(s):
        return ""
    s = str(s).strip()
    for a, b in [
        ("\u064a", "\u06cc"),  # Arabic yeh -> Persian yeh
        ("\u0643", "\u06a9"),  # Arabic kaf -> Persian kaf
        ("\u200c", " "),       # ZWNJ -> space
        ("\u200f", ""),
        ("\u00a0", " "),
    ]:
        s = s.replace(a, b)
    return " ".join(s.split())


# Canonical 31-province Persian -> English mapping
FA_TO_EN_31 = {
    "آذربایجان شرقی": "East Azerbaijan",
    "آذربایجان غربی": "West Azerbaijan",
    "اردبیل": "Ardabil",
    "اصفهان": "Isfahan",
    "البرز": "Alborz",
    "ایلام": "Ilam",
    "بوشهر": "Bushehr",
    "تهران": "Tehran",
    "چهارمحال و بختیاری": "Chaharmahal and Bakhtiari",
    "چهارمحال وبختیاری": "Chaharmahal and Bakhtiari",
    "خراسان جنوبی": "South Khorasan",
    "خراسان رضوی": "Razavi Khorasan",
    "خراسان شمالی": "North Khorasan",
    "خوزستان": "Khuzestan",
    "زنجان": "Zanjan",
    "سمنان": "Semnan",
    "سیستان و بلوچستان": "Sistan and Baluchestan",
    "سیستان وبلوچستان": "Sistan and Baluchestan",
    "فارس": "Fars",
    "قزوین": "Qazvin",
    "قم": "Qom",
    "کردستان": "Kurdistan",
    "کرمان": "Kerman",
    "کرمانشاه": "Kermanshah",
    "کهگیلویه و بویراحمد": "Kohgiluyeh & Boyerahmad",
    "کهکیلویه و بویراحمد": "Kohgiluyeh & Boyerahmad",
    "کهگیلویه وبویراحمد": "Kohgiluyeh & Boyerahmad",
    "گلستان": "Golestan",
    "گیلان": "Gilan",
    "لرستان": "Lorestan",
    "مازندران": "Mazandaran",
    "مرکزی": "Markazi",
    "هرمزگان": "Hormozgan",
    "همدان": "Hamadan",
    "یزد": "Yazd",
}

EN_ALIASES = {
    "Esfahan": "Isfahan",
    "Hamedan": "Hamadan",
    "East Azarbaijan": "East Azerbaijan",
    "West Azarbaijan": "West Azerbaijan",
    "Chahar Mahaal and Bakhtiari": "Chaharmahal and Bakhtiari",
    "Chahar Mahal and Bakhtiari": "Chaharmahal and Bakhtiari",
    "Chaharmahal & Bakhtiari": "Chaharmahal and Bakhtiari",
    "Kohgiluyeh and Boyer-Ahmad": "Kohgiluyeh & Boyerahmad",
    "Kohgiluyeh and Boyerahmad": "Kohgiluyeh & Boyerahmad",
    "Kohgiluyeh and Buyer Ahmad": "Kohgiluyeh & Boyerahmad",
    "Kohgiluyeh & Boyer-Ahmad": "Kohgiluyeh & Boyerahmad",
    "Sistan and Baluchistan": "Sistan and Baluchestan",
    "Sistan & Baluchestan": "Sistan and Baluchestan",
    "Khorasan-e Razavi": "Razavi Khorasan",
    "Khorasan Razavi": "Razavi Khorasan",
    "Khorasan-e Jonoubi": "South Khorasan",
    "Khorasan Jonoubi": "South Khorasan",
    "Khorasan-e Shomali": "North Khorasan",
    "Khorasan Shomali": "North Khorasan",
    "fars": "Fars",
}


def to_en31(name):
    s = norm_fa(name)
    if s in FA_TO_EN_31:
        return FA_TO_EN_31[s]
    # Handle "آذربایجان شرقی (East Azerbaijan)"
    if "(" in s and ")" in s:
        fa_part = norm_fa(s.split("(")[0])
        if fa_part in FA_TO_EN_31:
            return FA_TO_EN_31[fa_part]
        en_part = s.split("(")[1].split(")")[0].strip()
        return EN_ALIASES.get(en_part, en_part)
    return EN_ALIASES.get(s, s)


def to_en30(en31):
    return "Tehran_Alborz" if en31 in ("Tehran", "Alborz") else en31


PROVINCES_31 = sorted(set(FA_TO_EN_31.values()))
PROVINCES_30 = sorted(set(to_en30(p) for p in PROVINCES_31))
assert len(PROVINCES_31) == 31 and len(PROVINCES_30) == 30


# =============================================================================
# 1. POPULATION (1371-1403 SH, 30-unit & 31-unit)
# =============================================================================
def build_population():
    # A. Read (f)1379-1393.xlsx -> جمعیت sheet (verified cell-aligned, no shift)
    wb = openpyxl.load_workbook(DATA / "GDP" / "(f)1379-1393.xlsx", read_only=True, data_only=True)
    ws = wb["جمعیت"]
    rows = list(ws.iter_rows(values_only=True))
    wb.close()

    hdr = rows[3]
    col_map = {}
    for j, h in enumerate(hdr):
        if j >= 2 and h is not None:
            en = to_en31(h)
            if en in PROVINCES_31:
                col_map[j] = en
    assert len(col_map) == 31, f"Expected 31 columns in جمعیت, got {len(col_map)}"

    pop_hist = []
    for r in rows[4:]:
        yr = r[0]
        if yr is None or not str(yr).strip().isdigit():
            continue
        yr = int(yr)
        if 1379 <= yr <= 1389:
            rec = {"Year_SH": yr}
            for j, en in col_map.items():
                val = r[j]
                rec[en] = float(val) if isinstance(val, (int, float)) else np.nan
            pop_hist.append(rec)
    df_hist = pd.DataFrame(pop_hist).set_index("Year_SH")

    # Collapse to 30 units (sum Tehran + Alborz where both exist; pre-1385 Alborz is NaN)
    df30 = pd.DataFrame(index=df_hist.index)
    for p30 in PROVINCES_30:
        if p30 == "Tehran_Alborz":
            df30[p30] = df_hist["Tehran"].fillna(0) + df_hist["Alborz"].fillna(0)
        else:
            df30[p30] = df_hist[p30]

    # Split unified Khorasan (1379-1382, sitting under Razavi Khorasan) using 1383 shares
    khor_cols = ["North Khorasan", "Razavi Khorasan", "South Khorasan"]
    khor_1383 = df30.loc[1383, khor_cols]
    khor_shares = khor_1383 / khor_1383.sum()
    for yr in [1379, 1380, 1381, 1382]:
        tot_k = df30.loc[yr, "Razavi Khorasan"]
        for c in khor_cols:
            df30.loc[yr, c] = tot_k * khor_shares[c]

    # B. Read 1375 Census from Urban-and-Rural-Pop.-1355-1390-1.xlsx
    u75 = pd.read_excel(DATA / "Pop" / "Urban-and-Rural-Pop.-1355-1390-1.xlsx", sheet_name=0)
    u75["en31"] = u75.iloc[:, 0].apply(to_en31)
    c_urb75 = [c for c in u75.columns if "1375" in str(c) and "urban" in str(c).lower()][0]
    c_rur75 = [c for c in u75.columns if "1375" in str(c) and "rural" in str(c).lower()][0]
    u75["pop_1375"] = pd.to_numeric(u75[c_urb75], errors="coerce").fillna(0) + pd.to_numeric(u75[c_rur75], errors="coerce").fillna(0)
    # Collapse to 30 units
    u75["en30"] = u75["en31"].apply(to_en30)
    pop75 = u75.groupby("en30")["pop_1375"].sum().reindex(PROVINCES_30)

    # Handle provinces that were not yet separated in 1375 census (North/South Khorasan, Qazvin, Golestan)
    # Split Khorasan 1375 using 1383 shares
    if pop75["North Khorasan"] == 0 and pop75["South Khorasan"] == 0:
        tot_k75 = pop75["Razavi Khorasan"]
        for c in khor_cols:
            pop75[c] = tot_k75 * khor_shares[c]
    # Split Qazvin (was part of Zanjan/Tehran in 1375) using 1379 share if zero
    if pop75["Qazvin"] == 0:
        s_qaz = df30.loc[1379, "Qazvin"] / (df30.loc[1379, "Qazvin"] + df30.loc[1379, "Zanjan"])
        tot_qz = pop75["Zanjan"]
        pop75["Qazvin"] = tot_qz * s_qaz
        pop75["Zanjan"] = tot_qz * (1 - s_qaz)
    # Split Golestan (was part of Mazandaran in 1375) using 1379 share if zero
    if pop75["Golestan"] == 0:
        s_gol = df30.loc[1379, "Golestan"] / (df30.loc[1379, "Golestan"] + df30.loc[1379, "Mazandaran"])
        tot_gm = pop75["Mazandaran"]
        pop75["Golestan"] = tot_gm * s_gol
        pop75["Mazandaran"] = tot_gm * (1 - s_gol)
    assert (pop75 > 0).all(), f"Missing 1375 pop: {pop75[pop75 <= 0]}"

    # C. Read 1390-1404 Official Population (31 provinces)
    p90 = pd.read_excel(DATA / "Pop" / "Province_Population_1390_1404.xlsx")
    p90["en31"] = p90["Province"].apply(to_en31)
    p90 = p90[p90["en31"].isin(PROVINCES_31)].copy()
    assert len(p90) == 31
    yr_cols = [y for y in range(1390, 1404)]
    pop31_90_03 = p90.set_index("en31")[yr_cols].T
    pop31_90_03.index.name = "Year_SH"

    # Collapse 1390-1403 to 30 units
    pop30_90_03 = pd.DataFrame(index=pop31_90_03.index)
    for p30 in PROVINCES_30:
        if p30 == "Tehran_Alborz":
            pop30_90_03[p30] = pop31_90_03["Tehran"] + pop31_90_03["Alborz"]
        else:
            pop30_90_03[p30] = pop31_90_03[p30]

    # D. Assemble full 1371-1403 30-unit population table
    full30 = pd.DataFrame(index=range(1371, 1404), columns=PROVINCES_30, dtype=float)
    full30.index.name = "Year_SH"
    full30.loc[1375] = pop75
    full30.loc[1379:1389] = df30.loc[1379:1389]
    full30.loc[1390:1403] = pop30_90_03.loc[1390:1403]

    # Geometric interpolation for 1376-1378 between 1375 and 1379
    for yr in [1376, 1377, 1378]:
        frac = (yr - 1375) / 4.0
        full30.loc[yr] = full30.loc[1375] * ((full30.loc[1379] / full30.loc[1375]) ** frac)

    # Geometric backcast for 1371-1374 using province 1375-1383 CAGR
    cagr = (full30.loc[1383] / full30.loc[1375]) ** (1.0 / 8.0)
    for yr in [1374, 1373, 1372, 1371]:
        full30.loc[yr] = full30.loc[1375] / (cagr ** (1375 - yr))

    assert full30.notna().all().all() and (full30 > 0).all().all()

    def pop_status(yr):
        if yr <= 1374:
            return "backcast_CAGR_1375_1383"
        if yr == 1375:
            return "census_1375"
        if yr <= 1378:
            return "interp_geom_1375_1379"
        if yr <= 1389:
            return "gdp_workbook_aligned"
        if yr <= 1395:
            return "official_pop_series"
        return "official_projection_post1395"

    pop30_long = full30.reset_index().melt(id_vars="Year_SH", var_name="Province", value_name="Population")
    pop30_long["Population_Status"] = pop30_long["Year_SH"].map(pop_status)

    pop31_long = pop31_90_03.reset_index().melt(id_vars="Year_SH", var_name="Province", value_name="Population")
    pop31_long["Population_Status"] = pop31_long["Year_SH"].map(pop_status)
    return pop30_long, pop31_long


# =============================================================================
# 2. PROVINCIAL GDP (1383-1402 SH, Constant 1400 million Rials)
# =============================================================================
def build_gdp():
    # A. Official 1390-1402 SCI (Current & Constant 1400)
    sci_const = pd.read_excel(DATA / "GDP" / "GDPRbase1400_1390-1402_SCI.xlsx", sheet_name="ارزش افزوده به قیمت ثابت", header=1)
    sci_curr = pd.read_excel(DATA / "GDP" / "GDPRbase1400_1390-1402_SCI.xlsx", sheet_name="ارزش افزوده به قیمت جاری", header=1)

    for df in (sci_const, sci_curr):
        df.columns = [int(c) if str(c).strip().isdigit() else c for c in df.columns]
        df["prov_fa"] = df["نام استان"].apply(norm_fa)
        df["en31"] = df["prov_fa"].map(lambda x: "National" if x == "کل کشور" else ("ExtraRegional" if "فرامنطقه" in x else to_en31(x)))

    yrs_off = list(range(1390, 1403))

    # Extract Official 31-unit & 30-unit Total (Y40) and Non-Oil (Z50)
    def extract_sci(df, code, col_name):
        sub = df[(df["act_code"] == code) & (df["en31"].isin(PROVINCES_31))].copy()
        assert len(sub) == 31
        m = sub.melt(id_vars="en31", value_vars=yrs_off, var_name="Year_SH", value_name=col_name)
        m["Year_SH"] = m["Year_SH"].astype(int)
        return m.rename(columns={"en31": "Province"})

    off31_tot = extract_sci(sci_const, "Y40", "GDP_Official_Total_1400")
    off31_no = extract_sci(sci_const, "Z50", "GDP_Official_NonOil_1400")
    off31 = off31_tot.merge(off31_no, on=["Province", "Year_SH"])

    off30 = off31.copy()
    off30["Province"] = off30["Province"].apply(to_en30)
    off30 = off30.groupby(["Province", "Year_SH"], as_index=False)[["GDP_Official_Total_1400", "GDP_Official_NonOil_1400"]].sum()

    # National implicit GDP deflators (1390-1402) for Total, Non-Oil, and 6 major sectors
    nat_c = sci_const[sci_const["en31"] == "National"].set_index("act_code")[yrs_off]
    nat_j = sci_curr[sci_curr["en31"] == "National"].set_index("act_code")[yrs_off]

    sector_groups = {
        "Ag": ["A01"],
        "Mining": ["B02"],
        "Mfg": ["C03"],
        "Util": ["D04", "E05"],
        "Const": ["F06"],
        "Serv": ["G07", "H09", "I08", "J10", "K11", "L12", "M13", "N14", "O15", "P16", "Q17", "R18"],
        "Total": ["Y40"],
        "NonOil": ["Z50"],
    }
    defl = pd.DataFrame(index=range(1383, 1403), columns=list(sector_groups.keys()), dtype=float)
    for g, codes in sector_groups.items():
        j_sum = nat_j.loc[codes].sum(axis=0)
        c_sum = nat_c.loc[codes].sum(axis=0)
        defl.loc[yrs_off, g] = (j_sum / c_sum).values

    # Backcast deflators 1383-1389 using National CPI + 1391-1393 avg growth wedge
    cpi_raw = pd.read_excel(DATA / "CPI" / "iran-cpi-d-learn.ir_.xlsx")
    cpi_raw.columns = ["Year_Greg", "CPI_2010", "Inflation"]
    cpi_raw["Year_SH"] = pd.to_numeric(cpi_raw["Year_Greg"], errors="coerce") - 621
    cpi_nat = cpi_raw.dropna(subset=["Year_SH"]).set_index("Year_SH")["CPI_2010"].astype(float)
    cpi_growth = cpi_nat.pct_change()

    for g in sector_groups.keys():
        # Average log-growth wedge over 1391-1393
        wedges = []
        for yr in [1391, 1392, 1393]:
            g_def = np.log(defl.loc[yr, g] / defl.loc[yr - 1, g])
            g_cpi = np.log(cpi_nat.loc[yr] / cpi_nat.loc[yr - 1])
            wedges.append(g_def - g_cpi)
        avg_wedge = float(np.mean(wedges))
        for yr in range(1389, 1382, -1):
            g_cpi_next = np.log(cpi_nat.loc[yr + 1] / cpi_nat.loc[yr])
            defl.loc[yr, g] = defl.loc[yr + 1, g] / np.exp(g_cpi_next + avg_wedge)

    # B. Historical Nominal Provincial GDP (1383-1393) from (f)1379-1393.xlsx
    wb = openpyxl.load_workbook(DATA / "GDP" / "(f)1379-1393.xlsx", read_only=True, data_only=True)

    def read_hist_sheet(sheet_name):
        ws = wb[sheet_name]
        rows = list(ws.iter_rows(values_only=True))
        hdr = rows[3]
        cmap = {}
        for j, h in enumerate(hdr):
            if j >= 2 and h is not None:
                en = to_en31(h)
                if en in PROVINCES_31:
                    cmap[j] = en
        recs = []
        for r in rows[4:]:
            yr = r[0]
            if yr is None or not str(yr).strip().isdigit():
                continue
            yr = int(yr)
            if 1383 <= yr <= 1393:
                d = {"Year_SH": yr}
                for j, en in cmap.items():
                    v = r[j]
                    d[en] = float(v) if isinstance(v, (int, float)) else np.nan
                recs.append(d)
        df31 = pd.DataFrame(recs).set_index("Year_SH")
        df30 = pd.DataFrame(index=df31.index)
        for p30 in PROVINCES_30:
            if p30 == "Tehran_Alborz":
                df30[p30] = df31["Tehran"].fillna(0) + df31["Alborz"].fillna(0)
            else:
                df30[p30] = df31[p30]
        return df30

    # Read 6 sectoral sheets + Total + Non-Oil (all 1383-1393!)
    hist_tot_nom = read_hist_sheet("محصول ناخالص داخلی")
    hist_no_nom = read_hist_sheet(" محصول ناخالص داخلی(بدون نفت )")
    sec_sheets = {
        "Ag": "بخش کشاورزی",
        "Mining": " معدن",
        "Mfg": " صنعت",
        "Const": " ساختمان",
        "Util": " آب وبرق و گاز",
        "Serv": "بخش خدمات",
    }
    sec_nom = {k: read_hist_sheet(sh) for k, sh in sec_sheets.items()}
    wb.close()

    # Sector-specific deflation for Total GDP (1383-1393):
    # Deflate each of the 6 sectors by its national implicit deflator,
    # and deflate residual (net taxes on imports = Total - sum(6 sectors)) by Total deflator.
    sec_sum_nom = sum(sec_nom.values())
    resid_nom = hist_tot_nom - sec_sum_nom
    hist_tot_real = pd.DataFrame(0.0, index=hist_tot_nom.index, columns=PROVINCES_30)
    for k, df_s in sec_nom.items():
        hist_tot_real += df_s.div(defl.loc[hist_tot_nom.index, k], axis=0)
    hist_tot_real += resid_nom.div(defl.loc[hist_tot_nom.index, "Total"], axis=0)

    # Deflate Non-Oil GDP (1383-1393) using national Non-Oil implicit deflator
    hist_no_real = hist_no_nom.div(defl.loc[hist_no_nom.index, "NonOil"], axis=0)

    # Backward splice to Official Constant-1400 via geometric-mean ratio over 1390-1393 overlap
    off30_tot_w = off30.pivot(index="Year_SH", columns="Province", values="GDP_Official_Total_1400")
    off30_no_w = off30.pivot(index="Year_SH", columns="Province", values="GDP_Official_NonOil_1400")

    overlap = [1390, 1391, 1392, 1393]
    splice_rows = []
    spliced_tot = pd.DataFrame(index=range(1383, 1403), columns=PROVINCES_30, dtype=float)
    spliced_no = pd.DataFrame(index=range(1383, 1403), columns=PROVINCES_30, dtype=float)

    log_resid_tot, log_resid_no = [], []
    for p in PROVINCES_30:
        r_tot = (off30_tot_w.loc[overlap, p] / hist_tot_real.loc[overlap, p]).values
        r_no = (off30_no_w.loc[overlap, p] / hist_no_real.loc[overlap, p]).values
        f_tot = float(np.exp(np.mean(np.log(r_tot))))
        f_no = float(np.exp(np.mean(np.log(r_no))))

        # Track splice overlap residuals for Dataset B operational sigma^2_GDP
        log_resid_tot.extend(np.log(r_tot) - np.log(f_tot))
        log_resid_no.extend(np.log(r_no) - np.log(f_no))

        spliced_tot.loc[1383:1389, p] = hist_tot_real.loc[1383:1389, p] * f_tot
        spliced_tot.loc[1390:1402, p] = off30_tot_w.loc[1390:1402, p]
        spliced_no.loc[1383:1389, p] = hist_no_real.loc[1383:1389, p] * f_no
        spliced_no.loc[1390:1402, p] = off30_no_w.loc[1390:1402, p]

        splice_rows.append({
            "Province": p,
            "Splice_Factor_NonOil": f_no,
            "Splice_Flag_NonOil": "large_adjustment" if (f_no < 0.8 or f_no > 1.25) else "within_band",
            "Splice_Factor_Total": f_tot,
            "Splice_Flag_Total": "large_adjustment" if (f_tot < 0.8 or f_tot > 1.25) else "within_band",
            "Overlap_SD_LogRatio_NonOil": float(np.std(np.log(r_no), ddof=1)),
            "Overlap_SD_LogRatio_Total": float(np.std(np.log(r_tot), ddof=1)),
        })

    splice_qa = pd.DataFrame(splice_rows)
    sigma2_gdp_no = float(np.var(log_resid_no, ddof=1))
    sigma2_gdp_tot = float(np.var(log_resid_tot, ddof=1))

    spliced_tot.index.name = "Year_SH"
    spliced_no.index.name = "Year_SH"
    sp30 = spliced_no.reset_index().melt(id_vars="Year_SH", var_name="Province", value_name="GDP_Spliced_NonOil_1400").merge(
        spliced_tot.reset_index().melt(id_vars="Year_SH", var_name="Province", value_name="GDP_Spliced_Total_1400"),
        on=["Province", "Year_SH"],
    )
    gdp30 = sp30.merge(off30, on=["Province", "Year_SH"], how="left")
    return gdp30, off31, splice_qa, {"NonOil": sigma2_gdp_no, "Total": sigma2_gdp_tot}


# =============================================================================
# 3. PROVINCIAL NTL (Native-linked with 10km/5km/unmasked + Legacy diagnostic)
# =============================================================================
def build_ntl():
    raw = pd.read_csv(DATA / "Provincial_NTL" / "Iran_Province_NTL_1992_2024.csv")
    raw["Province"] = raw["Province_EN"].apply(lambda x: EN_ALIASES.get(x, x))
    assert set(raw["Province"]) == set(PROVINCES_30)

    dmsp = raw[raw["Source"] == "DMSP_cal"].copy()
    viirs = raw[raw["Source"] == "VIIRS_native"].copy()
    sim = raw[raw["Source"] == "VIIRS_simDMSP"].copy()

    # Build Native-linked series for static (mask10km, mask5km), dynamic (mask10km_dyn, mask5km_dyn), and unmasked
    out = pd.DataFrame([(p, yr) for p in PROVINCES_30 for yr in range(1371, 1404)], columns=["Province", "Year_SH"])
    out["Year_Gregorian"] = out["Year_SH"] + 621

    ntl_pairs = [
        ("Sum_mask10km", "NTL_mask10km"),
        ("Sum_mask5km", "NTL_mask5km"),
        ("Sum_mask10km_dyn", "NTL_mask10km_dyn"),
        ("Sum_mask5km_dyn", "NTL_mask5km_dyn"),
        ("Sum", "NTL_unmasked"),
    ]
    for col, short in ntl_pairs:
        if col not in dmsp.columns:
            continue
        d_w = dmsp.pivot(index="Year_SH", columns="Province", values=col)
        v_w = viirs.pivot(index="Year_SH", columns="Province", values=col)
        linked = pd.DataFrame(index=range(1371, 1404), columns=PROVINCES_30, dtype=float)
        # Clean official overlap year: 1392 SH (2013), where BOTH calibrated DMSP (1992-2013)
        # and official EOG Annual VNL V2.1 `average_masked` VIIRS (2013-2024) exist.
        # Note: 1391 SH (2012) is intentionally excluded from the link factor because 2012 VIIRS
        # lacks EOG's background-zeroed `average_masked` band (uses Apr-Dec unmasked VCMCFG monthly
        # median, which integrates low-level desert background noise in large arid provinces).
        for p in PROVINCES_30:
            lf = float(d_w.loc[1392, p] / v_w.loc[1392, p])
            linked.loc[1371:1392, p] = d_w.loc[1371:1392, p]
            linked.loc[1393:1403, p] = v_w.loc[1393:1403, p] * lf
        linked.index.name = "Year_SH"
        m = linked.reset_index().melt(id_vars="Year_SH", var_name="Province", value_name=short)
        out = out.merge(m, on=["Province", "Year_SH"], how="left")

    # Also include Legacy-SimDMSP (unmasked) as diagnostic-only comparison
    d_w = dmsp.pivot(index="Year_SH", columns="Province", values="Sum")
    s_w = sim.pivot(index="Year_SH", columns="Province", values="Sum")
    leg = pd.DataFrame(index=range(1371, 1404), columns=PROVINCES_30, dtype=float)
    leg.loc[1371:1392] = d_w.loc[1371:1392]
    leg.loc[1393:1403] = s_w.loc[1393:1403]
    leg.index.name = "Year_SH"
    out = out.merge(
        leg.reset_index().melt(id_vars="Year_SH", var_name="Province", value_name="NTL_Legacy_SimDMSP_Diag"),
        on=["Province", "Year_SH"],
        how="left",
    )
    out["NTL_Sensor"] = np.where(out["Year_SH"] <= 1392, "DMSP_cal", "VIIRS_native_linked")

    # 31-unit VIIRS NTL (1391-1403 SH) for sensitivity:
    # Other 29 provinces are identical to 30-unit; Tehran & Alborz have zero gas flares,
    # so split Tehran_Alborz using exact VIIRS shares from Iran_Annual_NTL_Master_2012_2024.csv.
    v31_raw = pd.read_csv(DATA / "Iran_Province_NTL_Annual" / "Iran_Annual_NTL_Master_2012_2024.csv")
    v31_raw = v31_raw[v31_raw["Type"] == "Province"].copy()
    v31_raw["Province"] = v31_raw["Area"].apply(to_en31)
    v31_raw["Year_SH"] = v31_raw["Year"].astype(int) - 621
    ta = v31_raw[v31_raw["Province"].isin(["Tehran", "Alborz"])].pivot(index="Year_SH", columns="Province", values="Annual_Sum")
    ta_share_teh = ta["Tehran"] / (ta["Tehran"] + ta["Alborz"])

    v_nat = viirs[["Province", "Year_SH", "Sum", "Sum_mask5km", "Sum_mask10km"]].copy()
    v31_rows = []
    for _, r in v_nat.iterrows():
        if r["Province"] == "Tehran_Alborz":
            sh = float(ta_share_teh.loc[int(r["Year_SH"])])
            for p_name, w in [("Tehran", sh), ("Alborz", 1.0 - sh)]:
                v31_rows.append({
                    "Province": p_name, "Year_SH": int(r["Year_SH"]),
                    "VIIRS_unmasked": r["Sum"] * w,
                    "VIIRS_mask5km": r["Sum_mask5km"] * w,
                    "VIIRS_mask10km": r["Sum_mask10km"] * w,
                })
        else:
            v31_rows.append({
                "Province": r["Province"], "Year_SH": int(r["Year_SH"]),
                "VIIRS_unmasked": r["Sum"],
                "VIIRS_mask5km": r["Sum_mask5km"],
                "VIIRS_mask10km": r["Sum_mask10km"],
            })
    ntl31 = pd.DataFrame(v31_rows)
    return out, ntl31


# =============================================================================
# 4. NATIONAL HIES GINI (1371-1403 SH)
# =============================================================================
def load_hies_gini():
    g = pd.read_excel(DATA / "Gini" / "Gini_1363_1403_Country.xlsx")
    yrs_row = g.iloc[0, 1:].tolist()
    val_row = g.iloc[1, 1:].tolist()
    recs = []
    for y_raw, v in zip(yrs_row, val_row):
        s = str(y_raw).strip()
        unw = s.startswith("*")
        yr = int(float(s.lstrip("*")))
        recs.append({
            "Year_SH": yr,
            "HIES_Gini": float(v),
            "HIES_Gini_Status": "unweighted_source_flag" if unw else "weighted",
        })
    return pd.DataFrame(recs)


# =============================================================================
# 5. ECONOMETRIC CALIBRATION (FE + Linear Trend + Clustered SE + Smearing)
# =============================================================================
def fit_fe_trend(df, y_col, x_col, train_mask):
    """Fit ln(GDP) = alpha_i + beta*ln(NTL) + gamma*(Year_SH - 1383) with province-clustered SEs."""
    sub = df.loc[train_mask, ["Province", "Year_SH", y_col, x_col]].dropna().copy()
    sub["ly"] = np.log(sub[y_col].values)
    sub["lx"] = np.log(sub[x_col].values)
    sub["t"] = sub["Year_SH"].values - 1383.0

    provs = sorted(sub["Province"].unique())
    n = len(sub)
    k_fe = len(provs)
    # Design matrix: [lx, t, province dummies (no intercept)]
    X = np.zeros((n, 2 + k_fe))
    X[:, 0] = sub["lx"].values
    X[:, 1] = sub["t"].values
    p_idx = {p: i for i, p in enumerate(provs)}
    for row_i, p in enumerate(sub["Province"].values):
        X[row_i, 2 + p_idx[p]] = 1.0
    y = sub["ly"].values

    XtX_inv = np.linalg.inv(X.T @ X)
    b = XtX_inv @ (X.T @ y)
    resid = y - X @ b

    # Liang-Zeger province-clustered variance-covariance with finite-sample correction
    G = k_fe
    k_tot = X.shape[1]
    meat = np.zeros((k_tot, k_tot))
    for p in provs:
        m = (sub["Province"].values == p)
        s_g = X[m].T @ resid[m]
        meat += np.outer(s_g, s_g)
    dof_corr = (G / (G - 1)) * ((n - 1) / (n - k_tot))
    vcov = dof_corr * (XtX_inv @ meat @ XtX_inv)
    se = np.sqrt(np.diag(vcov))

    # Within R^2 (demeaned by province)
    ly_dm = sub["ly"] - sub.groupby("Province")["ly"].transform("mean")
    r2_within = 1.0 - np.sum(resid ** 2) / np.sum(ly_dm.values ** 2)
    r2_overall = 1.0 - np.sum(resid ** 2) / np.sum((y - y.mean()) ** 2)
    smearing = float(np.mean(np.exp(resid)))

    fe_map = {p: float(b[2 + p_idx[p]]) for p in provs}
    return {
        "beta": float(b[0]),
        "se_beta": float(se[0]),
        "gamma": float(b[1]),
        "se_gamma": float(se[1]),
        "smearing": smearing,
        "r2_within": float(r2_within),
        "r2_overall": float(r2_overall),
        "n_obs": int(n),
        "fe": fe_map,
    }


def predict_fe_trend(df, x_col, model):
    ly_hat = df["Province"].map(model["fe"]).values + model["beta"] * np.log(df[x_col].values) + model["gamma"] * (df["Year_SH"].values - 1383.0)
    return np.exp(ly_hat) * model["smearing"], ly_hat


# =============================================================================
# 6. INEQUALITY INDICES (Levels, Population-Weighted & Unweighted)
# =============================================================================
def compute_ineq(values, weights):
    v = np.asarray(values, dtype=float)
    w = np.asarray(weights, dtype=float)
    mask = np.isfinite(v) & np.isfinite(w) & (v > 0) & (w > 0)
    v, w = v[mask], w[mask]
    if len(v) < 2:
        return {}
    wn = w / w.sum()
    mu = float(np.sum(wn * v))

    # Weighted Gini (exact sorted formula)
    order = np.argsort(v)
    vs, ws = v[order], wn[order]
    cum_w = np.cumsum(ws)
    cum_wv = np.cumsum(ws * vs)
    cum_wv_prev = np.concatenate(([0.0], cum_wv[:-1]))
    # Area under Lorenz curve = sum(ws * (cum_wv_prev + cum_wv) / (2 * mu))
    lorenz_area = float(np.sum(ws * (cum_wv_prev + cum_wv) / (2.0 * mu)))
    w_gini = 1.0 - 2.0 * lorenz_area

    # Unweighted Gini
    n = len(vs)
    u_gini = float((2.0 * np.sum(np.arange(1, n + 1) * vs) / (n * np.sum(vs))) - (n + 1.0) / n)

    # Generalized Entropy: MLD = GE(0), Theil T = GE(1), GE(-1) (using sorted weights ws with sorted values vs)
    mld = float(np.sum(ws * np.log(mu / vs)))
    theil_t = float(np.sum(ws * (vs / mu) * np.log(vs / mu)))
    ge_m1 = float(0.5 * np.sum(ws * ((mu / vs) - 1.0)))

    # Weighted CV
    w_var = float(np.sum(ws * ((vs - mu) ** 2)))
    w_cv = float(np.sqrt(w_var) / mu)

    # Weighted P90 / P10
    p10 = float(vs[np.searchsorted(cum_w, 0.10)])
    p90 = float(vs[np.searchsorted(cum_w, 0.90)])
    return {
        "Weighted_Gini": w_gini,
        "Unweighted_Gini": u_gini,
        "Weighted_MLD": mld,
        "Weighted_Theil_T": theil_t,
        "Weighted_GE_m1": ge_m1,
        "Weighted_CV": w_cv,
        "Weighted_P90_P10": p90 / p10 if p10 > 0 else np.nan,
        "Mean_Weighted": mu,
        "N_Provinces": int(len(v)),
    }


# =============================================================================
# MAIN PIPELINE
# =============================================================================
def main():
    print("[1/6] Building population (30-unit 1371-1403 & 31-unit 1390-1403)...")
    pop30, pop31 = build_population()

    print("[2/6] Building provincial GDP (Official 1390-1402 + Deflated/Spliced 1383-1402)...")
    gdp30, gdp31_off, splice_qa, sigma2_gdp = build_gdp()

    print("[3/6] Building Native-linked provincial NTL (10km/5km/unmasked + Legacy diagnostic)...")
    ntl30, ntl31 = build_ntl()

    print("[4/6] Merging 30-unit master panel & estimating Dataset A / B + OOS validation...")
    hies = load_hies_gini()
    df30 = ntl30.merge(pop30, on=["Province", "Year_SH"], how="left") \
                .merge(gdp30, on=["Province", "Year_SH"], how="left") \
                .merge(hies, on="Year_SH", how="left")
    df30 = df30.sort_values(["Province", "Year_SH"]).reset_index(drop=True)
    assert len(df30) == 30 * 33 == 990

    # Per-capita NTL (Annual_Sum / Population)
    for c in ["NTL_mask10km", "NTL_mask5km", "NTL_mask10km_dyn", "NTL_mask5km_dyn", "NTL_unmasked", "NTL_Legacy_SimDMSP_Diag"]:
        if c in df30.columns:
            df30[f"{c}_PC"] = df30[c] / df30["Population"]

    # Calibration specifications: (name, gdp_col, ntl_col, gdp_type)
    specs = [
        ("Primary_NonOil_mask10km",     "GDP_Spliced_NonOil_1400", "NTL_mask10km",     "NonOil"),
        ("Robust_NonOil_mask10km_dyn",  "GDP_Spliced_NonOil_1400", "NTL_mask10km_dyn", "NonOil"),
        ("Robust_Total_mask10km",       "GDP_Spliced_Total_1400",  "NTL_mask10km",     "Total"),
        ("Robust_NonOil_mask5km",       "GDP_Spliced_NonOil_1400", "NTL_mask5km",      "NonOil"),
        ("Robust_NonOil_unmasked",      "GDP_Spliced_NonOil_1400", "NTL_unmasked",     "NonOil"),
        ("Robust_Total_unmasked",       "GDP_Spliced_Total_1400",  "NTL_unmasked",     "Total"),
    ]

    model_rows, valid_rows, weight_rows = [], [], []
    train_main = (df30["Year_SH"] >= 1383) & (df30["Year_SH"] <= 1401)
    train_bc = (df30["Year_SH"] >= 1395) & (df30["Year_SH"] <= 1401)
    test_bc = (df30["Year_SH"] >= 1390) & (df30["Year_SH"] <= 1394)
    test_ho = (df30["Year_SH"] == 1402)

    for spec_name, y_col, x_col, gtype in specs:
        m_main = fit_fe_trend(df30, y_col, x_col, train_main)
        pred_lvl, pred_log = predict_fe_trend(df30, x_col, m_main)

        # Out-of-sample Backcast (train 1395-1401, predict 1390-1394)
        m_bc = fit_fe_trend(df30, y_col, x_col, train_bc)
        _, bc_log = predict_fe_trend(df30, x_col, m_bc)
        err_bc = bc_log[test_bc] - np.log(df30.loc[test_bc, y_col].values)
        rmse_bc = float(np.sqrt(np.mean(err_bc ** 2)))
        bias_bc = float(np.mean(err_bc))
        sigma2_ntl = float(np.mean(err_bc ** 2))

        # Out-of-sample Holdout (train 1383-1401, predict 1402)
        err_ho = pred_log[test_ho] - np.log(df30.loc[test_ho, y_col].values)
        rmse_ho = float(np.sqrt(np.mean(err_ho ** 2)))
        bias_ho = float(np.mean(err_ho))

        # Dataset B operational weight: w = sigma2_NTL / (sigma2_GDP + sigma2_NTL)
        s2_g = sigma2_gdp[gtype]
        w_gdp = sigma2_ntl / (s2_g + sigma2_ntl)

        # Save predictions for primary and key robustness specs
        tag = spec_name.replace("Primary_", "").replace("Robust_", "")
        col_a = f"GDP_A_{tag}"
        col_b = f"GDP_B_{tag}"
        df30[col_a] = pred_lvl
        obs = df30[y_col].values
        df30[col_b] = np.where(
            np.isfinite(obs),
            np.exp(w_gdp * np.log(np.where(np.isfinite(obs), obs, 1.0)) + (1.0 - w_gdp) * np.log(pred_lvl)),
            pred_lvl,
        )

        model_rows.append({
            "Spec": spec_name, "GDP_Target": gtype, "NTL_Series": x_col,
            "Train_Window": "1383-1401", "N_obs": m_main["n_obs"],
            "Beta_logNTL": m_main["beta"], "SE_Beta_Clustered": m_main["se_beta"],
            "Gamma_Trend": m_main["gamma"], "SE_Gamma_Clustered": m_main["se_gamma"],
            "Smearing_Factor": m_main["smearing"],
            "R2_Within": m_main["r2_within"], "R2_Overall": m_main["r2_overall"],
        })
        valid_rows.append({
            "Spec": spec_name,
            "Backcast_1390_1394_LogRMSE": rmse_bc, "Backcast_1390_1394_LogBias": bias_bc,
            "Holdout_1402_LogRMSE": rmse_ho, "Holdout_1402_LogBias": bias_ho,
        })
        weight_rows.append({
            "Spec": spec_name, "GDP_Target": gtype,
            "Sigma2_GDP_SpliceProxy": s2_g, "Sigma2_NTL_BackcastMSE": sigma2_ntl,
            "Weight_Official_GDP_w": w_gdp, "Weight_NTL_Model_1minusw": 1.0 - w_gdp,
        })

    # Per-capita GDP columns (million Rials / person -> Rials per capita = * 1e6; keep million Rials/cap & Rials/cap clear)
    for col in [
        "GDP_Official_NonOil_1400", "GDP_Official_Total_1400",
        "GDP_Spliced_NonOil_1400", "GDP_Spliced_Total_1400",
        "GDP_A_NonOil_mask10km", "GDP_B_NonOil_mask10km",
        "GDP_A_Total_mask10km", "GDP_B_Total_mask10km",
    ]:
        df30[f"{col}_PC"] = (df30[col] * 1e6) / df30["Population"]  # Rials per capita (constant 1400)

    # 31-unit sensitivity panel (1390-1403 SH)
    df31 = pop31.merge(gdp31_off, on=["Province", "Year_SH"], how="left") \
                .merge(ntl31, on=["Province", "Year_SH"], how="left") \
                .merge(hies, on="Year_SH", how="left")
    df31["Year_Gregorian"] = df31["Year_SH"] + 621
    df31["Is_Provisional_2012"] = (df31["Year_SH"] == 1391).astype(int)
    for c in ["GDP_Official_NonOil_1400", "GDP_Official_Total_1400"]:
        df31[f"{c}_PC"] = (df31[c] * 1e6) / df31["Population"]
    for c in ["VIIRS_mask10km", "VIIRS_mask5km", "VIIRS_unmasked"]:
        df31[f"{c}_PC"] = df31[c] / df31["Population"]

    print("[5/6] Computing population-weighted & unweighted inequality indices...")
    ineq30_rows = []
    series30 = [
        "GDP_Official_NonOil_1400_PC", "GDP_Official_Total_1400_PC",
        "GDP_Spliced_NonOil_1400_PC", "GDP_Spliced_Total_1400_PC",
        "GDP_A_NonOil_mask10km_PC", "GDP_B_NonOil_mask10km_PC",
        "GDP_A_Total_mask10km_PC", "GDP_B_Total_mask10km_PC",
        "NTL_mask10km_PC", "NTL_mask5km_PC", "NTL_unmasked_PC", "NTL_Legacy_SimDMSP_Diag_PC",
    ]
    for yr, grp in df30.groupby("Year_SH"):
        hg = grp["HIES_Gini"].iloc[0]
        for s in series30:
            res = compute_ineq(grp[s].values, grp["Population"].values)
            if res:
                res.update({"Year_SH": int(yr), "Year_Gregorian": int(yr + 621), "Series": s, "HIES_Gini": hg})
                ineq30_rows.append(res)
    ineq30 = pd.DataFrame(ineq30_rows)

    ineq31_rows = []
    series31 = [
        "GDP_Official_NonOil_1400_PC", "GDP_Official_Total_1400_PC",
        "VIIRS_mask10km_PC", "VIIRS_mask5km_PC", "VIIRS_unmasked_PC",
    ]
    for yr, grp in df31.groupby("Year_SH"):
        hg = grp["HIES_Gini"].iloc[0]
        for s in series31:
            res = compute_ineq(grp[s].values, grp["Population"].values)
            if res:
                res.update({"Year_SH": int(yr), "Year_Gregorian": int(yr + 621), "Series": s, "HIES_Gini": hg})
                ineq31_rows.append(res)
    ineq31 = pd.DataFrame(ineq31_rows)

    print("[6/6] Exporting CSV, Stata (.dta), and Excel outputs...")
    df30.to_csv(OUT / "Provincial_Master_30units_1371_1403.csv", index=False, encoding="utf-8-sig")
    df31.to_csv(OUT / "Provincial_Sensitivity_31units_1390_1403.csv", index=False, encoding="utf-8-sig")
    ineq30.to_csv(OUT / "Provincial_Inequality_Indices_30units.csv", index=False, encoding="utf-8-sig")
    ineq31.to_csv(OUT / "Provincial_Inequality_Indices_31units.csv", index=False, encoding="utf-8-sig")

    # Stata .dta export (Stata variable names <= 32 chars)
    df30_st = df30.copy()
    df30_st.columns = [c[:32] for c in df30_st.columns]
    df30_st.to_stata(OUT / "Provincial_Master_30units_1371_1403.dta", write_index=False, version=118)
    df31_st = df31.copy()
    df31_st.columns = [c[:32] for c in df31_st.columns]
    df31_st.to_stata(OUT / "Provincial_Sensitivity_31units_1390_1403.dta", write_index=False, version=118)

    df_models = pd.DataFrame(model_rows)
    df_valid = pd.DataFrame(valid_rows)
    df_weights = pd.DataFrame(weight_rows)

    with pd.ExcelWriter(OUT / "Provincial_Master_Pipeline_Outputs.xlsx", engine="openpyxl") as xw:
        df30.to_excel(xw, sheet_name="Master_30units", index=False)
        df31.to_excel(xw, sheet_name="Sensitivity_31units", index=False)
        ineq30.to_excel(xw, sheet_name="Inequality_30units", index=False)
        ineq31.to_excel(xw, sheet_name="Inequality_31units", index=False)
        df_models.to_excel(xw, sheet_name="Model_Coefs", index=False)
        df_valid.to_excel(xw, sheet_name="Validation_OOS", index=False)
        df_weights.to_excel(xw, sheet_name="DatasetB_Weights", index=False)
        splice_qa.to_excel(xw, sheet_name="GDP_Splice_QA", index=False)

    print("\n=== MODEL CALIBRATION SUMMARY (1383-1401) ===")
    print(df_models[["Spec", "N_obs", "Beta_logNTL", "SE_Beta_Clustered", "Gamma_Trend", "R2_Within"]].to_string(index=False))
    print("\n=== OUT-OF-SAMPLE VALIDATION ===")
    print(df_valid.to_string(index=False))
    print("\n=== DATASET B OPERATIONAL WEIGHTS ===")
    print(df_weights[["Spec", "Weight_Official_GDP_w", "Weight_NTL_Model_1minusw"]].to_string(index=False))
    print("\n=== WEIGHTED GINI SNAPSHOT (1371, 1383, 1390, 1395, 1400, 1402, 1403) ===")
    piv = ineq30.pivot(index="Year_SH", columns="Series", values="Weighted_Gini")
    cols_show = ["GDP_Official_NonOil_1400_PC", "GDP_Spliced_NonOil_1400_PC", "GDP_A_NonOil_mask10km_PC", "GDP_B_NonOil_mask10km_PC", "NTL_mask10km_PC"]
    print(piv.loc[[1371, 1383, 1390, 1395, 1400, 1402, 1403], cols_show].round(4).to_string())
    print("\nDONE! All outputs written to:", OUT)


if __name__ == "__main__":
    main()
