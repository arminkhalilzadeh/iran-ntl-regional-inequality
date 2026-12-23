"""
Step 2 (Carbon Pipeline): Provincial GDP Panels, Lessmann & Henderson Models (30 & 31 Provinces)
================================================================================================
Builds the complete 30-province (Primary, Tehran+Alborz merged) and 31-province (Tehran & Alborz
separate) panels for 1371-1403 SH (1992-2024), strictly separating observed/spliced GDP from
every Lessmann (2017) and Henderson (2012) specification requested:

  A. Geographic Tracks:
     1. 30 Provinces (`Tehran_Alborz` merged): Boundary-consistent across 1371-1403 SH (Primary).
     2. 31 Provinces (`Tehran` & `Alborz` separate): Official separate GDP 1390-1402, official
        separate population 1385-1403 (exploratory share backcast 1371-1384), true polygon-level
        satellite NTL 1371-1403. Zero fabricated pre-1390 official Alborz GDP.

  B. Sensor & Time-Window Model Families (for both Non-Oil GDP [Primary] & Total GDP [Robustness]):
     - M1 (`Comb_83_01`): Combined NTL (DMSP_cal + VIIRS_native, 10km masked), calibrated 1383-1401
       (1402 held out for OOS forecast test), predicting 1371-1403:
         * `GDP_Less_Pure_83_01`    (Dataset A: pure Lessmann prediction across all years)
         * `GDP_Less_Hybrid_83_01`  (Observed 1383-1401 + Lessmann backcast 1371-1382 & forecast 1402-1403)
         * `GDP_Less_Chain_83_01`   (Observed 1383-1401 + chain-linked Lessmann growth rates outside)
         * `GDP_Hend_OptW_83_01`    (Dataset B: error-variance-weighted composite on 1383-1401/02)
         * `GDP_Hend_5050_83_01`    (Henderson et al. 2012 Table 6 Iran weight lambda_b = 0.484)
     - M2 (`Comb_83_02`): Combined NTL, calibrated on full observed GDP 1383-1402, forecasting 1403
       and backcasting 1371-1382 (`Pure`, `Hybrid`, `Chain`, `Hend_OptW`).
     - M3a (`VIIRS_91_01`): Pure Native VIIRS (10km masked), calibrated on 1391-1401 (testing 1402 OOS
       holdout!), forecasting 1402-1403 (`Pure`, `Hybrid`, `Chain`, `Hend_OptW`).
     - M3b (`VIIRS_91_02`): Pure Native VIIRS (10km masked), calibrated on full overlap 1391-1402,
       forecasting 1403 (`Pure`, `Hybrid`, `Chain`, `Hend_OptW`).
     - M4 (`Less_Cens_83_01`): Lessmann & Seidel (2017, Eq. 1) diagnostic controlling for
       `ln(TopCoded_Pixels + 1)` and `ln(LowCoded_Pixels + 1)`.
     - Flare-masking & robustness variants (`mask10km_dyn`, `mask5km`, `unmasked`).

  C. Multi-Horizon Out-of-Sample Validation Suite:
     1. Forward Holdout 1402 SH: Comb_83_01 vs VIIRS_91_01 on 30-prov & 31-prov (predicting official 1402).
     2. Mid-Sample Backcast 1390-1394 SH: Train 1395-1401, predict 1390-1394.
     3. Deep Historical Backcast Check 1379-1382 SH (28-Unit Pre-Khorasan-Split SCI Accounts!):
        Tests how accurately the 1383-1401 Lessmann model predicts actual 1379-1382 deflated/spliced
        SCI regional accounts across Iran's 28 pre-1383 provincial units!
"""
import os
from pathlib import Path
import warnings
import numpy as np
import pandas as pd
import openpyxl

warnings.filterwarnings("ignore", category=UserWarning)

THESIS_ROOT = Path(os.environ.get("THESIS_ROOT", r"c:\Users\ars\Desktop\Econ\Thesis"))
MT_DATA = THESIS_ROOT / "My_thesis" / "Data"
CARBON_DIR = THESIS_ROOT / "Carbon"
OUT_DATA = CARBON_DIR / "Data"
OUT_DATA.mkdir(parents=True, exist_ok=True)


def norm_fa(s):
    if pd.isna(s):
        return ""
    s = str(s).strip()
    for a, b in [
        ("\u064a", "\u06cc"),
        ("\u0643", "\u06a9"),
        ("\u200c", " "),
        ("\u200f", ""),
        ("\u00a0", " "),
    ]:
        s = s.replace(a, b)
    return " ".join(s.split())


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
    "fars": "Fars",
}


def to_en31(name):
    s = norm_fa(name)
    if s in FA_TO_EN_31:
        return FA_TO_EN_31[s]
    if "(" in s and ")" in s:
        fa_part = norm_fa(s.split("(")[0])
        if fa_part in FA_TO_EN_31:
            return FA_TO_EN_31[fa_part]
        en_part = s.split("(")[1].split(")")[0].strip()
        return EN_ALIASES.get(en_part, en_part)
    return EN_ALIASES.get(s, s)


def to_en30(en31):
    return "Tehran_Alborz" if en31 in ("Tehran", "Alborz") else en31


def to_en28(en30):
    if en30 in ("North Khorasan", "Razavi Khorasan", "South Khorasan"):
        return "Unified_Khorasan"
    return en30


PROVINCES_31 = sorted(set(FA_TO_EN_31.values()))
PROVINCES_30 = sorted(set(to_en30(p) for p in PROVINCES_31))
PROVINCES_28 = sorted(set(to_en28(p) for p in PROVINCES_30))
assert len(PROVINCES_31) == 31 and len(PROVINCES_30) == 30 and len(PROVINCES_28) == 28


# =============================================================================
# 1. POPULATION (1371-1403 SH, both 30-Province Primary & 31-Province Track)
# =============================================================================
def build_population_30_and_31():
    wb = openpyxl.load_workbook(MT_DATA / "GDP" / "(f)1379-1393.xlsx", read_only=True, data_only=True)
    ws = wb["جمعیت"]
    rows = list(ws.iter_rows(values_only=True))
    wb.close()

    hdr = rows[3]
    col_map = {j: to_en31(h) for j, h in enumerate(hdr) if j >= 2 and h is not None and to_en31(h) in PROVINCES_31}
    assert len(col_map) == 31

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
    df_hist31 = pd.DataFrame(pop_hist).set_index("Year_SH")

    # Collapse 1379-1389 to 30 units
    df30_hist = pd.DataFrame(index=df_hist31.index)
    for p30 in PROVINCES_30:
        if p30 == "Tehran_Alborz":
            df30_hist[p30] = df_hist31["Tehran"].fillna(0.0) + df_hist31["Alborz"].fillna(0.0)
        else:
            df30_hist[p30] = df_hist31[p30]

    # Split unified Khorasan (1379-1382) via 1383 shares
    khor_cols = ["North Khorasan", "Razavi Khorasan", "South Khorasan"]
    khor_shares = df30_hist.loc[1383, khor_cols] / df30_hist.loc[1383, khor_cols].sum()
    for yr in [1379, 1380, 1381, 1382]:
        tot_k = df30_hist.loc[yr, "Razavi Khorasan"]
        for c in khor_cols:
            df30_hist.loc[yr, c] = tot_k * khor_shares[c]

    # 1375 Census
    u75 = pd.read_excel(MT_DATA / "Pop" / "Urban-and-Rural-Pop.-1355-1390-1.xlsx", sheet_name=0)
    u75["en31"] = u75.iloc[:, 0].apply(to_en31)
    c_urb75 = [c for c in u75.columns if "1375" in str(c) and "urban" in str(c).lower()][0]
    c_rur75 = [c for c in u75.columns if "1375" in str(c) and "rural" in str(c).lower()][0]
    u75["pop_1375"] = pd.to_numeric(u75[c_urb75], errors="coerce").fillna(0.0) + pd.to_numeric(u75[c_rur75], errors="coerce").fillna(0.0)
    u75["en30"] = u75["en31"].apply(to_en30)
    pop75 = u75.groupby("en30")["pop_1375"].sum().reindex(PROVINCES_30)

    if pop75["North Khorasan"] == 0 and pop75["South Khorasan"] == 0:
        tot_k75 = pop75["Razavi Khorasan"]
        for c in khor_cols:
            pop75[c] = tot_k75 * khor_shares[c]
    if pop75["Qazvin"] == 0:
        s_qaz = df30_hist.loc[1379, "Qazvin"] / (df30_hist.loc[1379, "Qazvin"] + df30_hist.loc[1379, "Zanjan"])
        tot_qz = pop75["Zanjan"]
        pop75["Qazvin"], pop75["Zanjan"] = tot_qz * s_qaz, tot_qz * (1.0 - s_qaz)
    if pop75["Golestan"] == 0:
        s_gol = df30_hist.loc[1379, "Golestan"] / (df30_hist.loc[1379, "Golestan"] + df30_hist.loc[1379, "Mazandaran"])
        tot_gm = pop75["Mazandaran"]
        pop75["Golestan"], pop75["Mazandaran"] = tot_gm * s_gol, tot_gm * (1.0 - s_gol)

    # 1390-1403 Official 31-province population
    p90 = pd.read_excel(MT_DATA / "Pop" / "Province_Population_1390_1404.xlsx")
    p90["en31"] = p90["Province"].apply(to_en31)
    p90 = p90[p90["en31"].isin(PROVINCES_31)].copy()
    assert len(p90) == 31
    yr_cols = list(range(1390, 1404))
    pop31_90_03 = p90.set_index("en31")[yr_cols].T
    pop31_90_03.index.name = "Year_SH"

    pop30_90_03 = pd.DataFrame(index=pop31_90_03.index)
    for p30 in PROVINCES_30:
        if p30 == "Tehran_Alborz":
            pop30_90_03[p30] = pop31_90_03["Tehran"] + pop31_90_03["Alborz"]
        else:
            pop30_90_03[p30] = pop31_90_03[p30]

    # Full 30-unit table (1371-1403)
    full30 = pd.DataFrame(index=range(1371, 1404), columns=PROVINCES_30, dtype=float)
    full30.index.name = "Year_SH"
    full30.loc[1375] = pop75
    full30.loc[1379:1389] = df30_hist.loc[1379:1389]
    full30.loc[1390:1403] = pop30_90_03.loc[1390:1403]
    for yr in [1376, 1377, 1378]:
        frac = (yr - 1375) / 4.0
        full30.loc[yr] = full30.loc[1375] * ((full30.loc[1379] / full30.loc[1375]) ** frac)
    cagr = (full30.loc[1383] / full30.loc[1375]) ** (1.0 / 8.0)
    for yr in [1374, 1373, 1372, 1371]:
        full30.loc[yr] = full30.loc[1375] / (cagr ** (1375 - yr))

    # Full 31-unit table (1371-1403):
    # - 29 non-Tehran/Alborz provinces are identical to full30 across 1371-1403.
    # - Tehran & Alborz are officially observed separately for 1385-1389 in (f)1379-1393.xlsx
    #   and for 1390-1403 in Province_Population_1390_1404.xlsx (19 observed years: 1385-1403!).
    # - For 1371-1384 (exploratory 31-province backcast), allocate Tehran_Alborz total between
    #   Tehran and Alborz using the smooth 1385-1390 logit-share slope (preserving exact sum!).
    full31 = pd.DataFrame(index=range(1371, 1404), columns=PROVINCES_31, dtype=float)
    full31.index.name = "Year_SH"
    for p31 in PROVINCES_31:
        if p31 not in ("Tehran", "Alborz"):
            full31[p31] = full30[p31]

    # Observed Tehran & Alborz 1385-1403
    for yr in range(1385, 1390):
        full31.loc[yr, "Tehran"] = df_hist31.loc[yr, "Tehran"]
        full31.loc[yr, "Alborz"] = df_hist31.loc[yr, "Alborz"]
    for yr in range(1390, 1404):
        full31.loc[yr, "Tehran"] = pop31_90_03.loc[yr, "Tehran"]
        full31.loc[yr, "Alborz"] = pop31_90_03.loc[yr, "Alborz"]

    # Smooth logit-share backcast for Alborz share of (Tehran + Alborz) over 1371-1384
    sh85 = full31.loc[1385, "Alborz"] / full30.loc[1385, "Tehran_Alborz"]
    sh90 = full31.loc[1390, "Alborz"] / full30.loc[1390, "Tehran_Alborz"]
    logit85 = np.log(sh85 / (1.0 - sh85))
    logit90 = np.log(sh90 / (1.0 - sh90))
    d_logit_per_yr = (logit90 - logit85) / 5.0
    for yr in range(1371, 1385):
        lg = logit85 - d_logit_per_yr * (1385 - yr)
        sh_alb = 1.0 / (1.0 + np.exp(-lg))
        tot_ta = full30.loc[yr, "Tehran_Alborz"]
        full31.loc[yr, "Alborz"] = tot_ta * sh_alb
        full31.loc[yr, "Tehran"] = tot_ta * (1.0 - sh_alb)

    assert np.allclose(full31["Tehran"] + full31["Alborz"], full30["Tehran_Alborz"])

    def status30(yr):
        if yr <= 1374: return "backcast_CAGR_1375_1383"
        if yr == 1375: return "census_1375"
        if yr <= 1378: return "interp_geom_1375_1379"
        if yr <= 1389: return "gdp_workbook_aligned"
        if yr <= 1395: return "official_pop_series"
        return "official_projection_post1395"

    def status31(row):
        yr, p = int(row["Year_SH"]), row["Province"]
        if p in ("Tehran", "Alborz") and yr < 1385:
            return "exploratory_alborz_logit_share_pre1385"
        return status30(yr)

    pop30_long = full30.reset_index().melt(id_vars="Year_SH", var_name="Province", value_name="Population")
    pop30_long["Population_Status"] = pop30_long["Year_SH"].map(status30)

    pop31_long = full31.reset_index().melt(id_vars="Year_SH", var_name="Province", value_name="Population")
    pop31_long["Population_Status"] = pop31_long.apply(status31, axis=1)
    return pop30_long, pop31_long


# =============================================================================
# 2. REAL PROVINCIAL GDP (30-unit 1383-1402, 31-unit 1390-1402, + 28-unit 1379-1402 check)
# =============================================================================
def build_gdp_all_tracks():
    sci_const = pd.read_excel(MT_DATA / "GDP" / "GDPRbase1400_1390-1402_SCI.xlsx", sheet_name="ارزش افزوده به قیمت ثابت", header=1)
    sci_curr = pd.read_excel(MT_DATA / "GDP" / "GDPRbase1400_1390-1402_SCI.xlsx", sheet_name="ارزش افزوده به قیمت جاری", header=1)
    for df in (sci_const, sci_curr):
        df.columns = [int(c) if str(c).strip().isdigit() else c for c in df.columns]
        df["prov_fa"] = df["نام استان"].apply(norm_fa)
        df["en31"] = df["prov_fa"].map(lambda x: "National" if x == "کل کشور" else ("ExtraRegional" if "فرامنطقه" in x else to_en31(x)))

    yrs_off = list(range(1390, 1403))

    def extract_sci(df, code, col_name):
        sub = df[(df["act_code"] == code) & (df["en31"].isin(PROVINCES_31))].copy()
        assert len(sub) == 31
        m = sub.melt(id_vars="en31", value_vars=yrs_off, var_name="Year_SH", value_name=col_name)
        m["Year_SH"] = m["Year_SH"].astype(int)
        return m.rename(columns={"en31": "Province"})

    off31 = extract_sci(sci_const, "Y40", "GDP_Official_Total_1400").merge(
        extract_sci(sci_const, "Z50", "GDP_Official_NonOil_1400"),
        on=["Province", "Year_SH"],
    )
    off30 = off31.copy()
    off30["Province"] = off30["Province"].map(to_en30)
    off30 = off30.groupby(["Province", "Year_SH"], as_index=False)[["GDP_Official_Total_1400", "GDP_Official_NonOil_1400"]].sum()

    # National implicit GDP deflators (1390-1402), backcast to 1379-1389 via National CPI + 1391-1393 wedge
    nat_c = sci_const[sci_const["en31"] == "National"].set_index("act_code")[yrs_off]
    nat_j = sci_curr[sci_curr["en31"] == "National"].set_index("act_code")[yrs_off]
    sector_groups = {
        "Ag": ["A01"], "Mining": ["B02"], "Mfg": ["C03"], "Util": ["D04", "E05"], "Const": ["F06"],
        "Serv": ["G07", "H09", "I08", "J10", "K11", "L12", "M13", "N14", "O15", "P16", "Q17", "R18"],
        "Total": ["Y40"], "NonOil": ["Z50"],
    }
    defl = pd.DataFrame(index=range(1379, 1403), columns=list(sector_groups.keys()), dtype=float)
    for g, codes in sector_groups.items():
        defl.loc[yrs_off, g] = (nat_j.loc[codes].sum(axis=0) / nat_c.loc[codes].sum(axis=0)).values

    cpi_raw = pd.read_excel(MT_DATA / "CPI" / "iran-cpi-d-learn.ir_.xlsx")
    cpi_raw.columns = ["Year_Greg", "CPI_2010", "Inflation"]
    cpi_raw["Year_SH"] = pd.to_numeric(cpi_raw["Year_Greg"], errors="coerce") - 621
    cpi_nat = cpi_raw.dropna(subset=["Year_SH"]).set_index("Year_SH")["CPI_2010"].astype(float)

    for g in sector_groups.keys():
        wedges = [
            np.log(defl.loc[yr, g] / defl.loc[yr - 1, g]) - np.log(cpi_nat.loc[yr] / cpi_nat.loc[yr - 1])
            for yr in [1391, 1392, 1393]
        ]
        avg_wedge = float(np.mean(wedges))
        for yr in range(1389, 1378, -1):
            g_cpi_next = np.log(cpi_nat.loc[yr + 1] / cpi_nat.loc[yr])
            defl.loc[yr, g] = defl.loc[yr + 1, g] / np.exp(g_cpi_next + avg_wedge)

    # Read historical nominal sheets (1379-1393)
    wb = openpyxl.load_workbook(MT_DATA / "GDP" / "(f)1379-1393.xlsx", read_only=True, data_only=True)

    def read_hist(sheet_name, start_yr=1379):
        ws = wb[sheet_name]
        rows = list(ws.iter_rows(values_only=True))
        hdr = rows[3]
        cmap = {j: to_en31(h) for j, h in enumerate(hdr) if j >= 2 and h is not None and to_en31(h) in PROVINCES_31}
        recs = []
        for r in rows[4:]:
            yr = r[0]
            if yr is None or not str(yr).strip().isdigit():
                continue
            yr = int(yr)
            if start_yr <= yr <= 1393:
                d = {"Year_SH": yr}
                for j, en in cmap.items():
                    v = r[j]
                    d[en] = float(v) if isinstance(v, (int, float)) else np.nan
                recs.append(d)
        df31 = pd.DataFrame(recs).set_index("Year_SH")
        df30 = pd.DataFrame(index=df31.index)
        for p30 in PROVINCES_30:
            if p30 == "Tehran_Alborz":
                df30[p30] = df31["Tehran"].fillna(0.0) + df31["Alborz"].fillna(0.0)
            else:
                df30[p30] = df31[p30]
        return df30

    hist_tot_nom_all = read_hist("محصول ناخالص داخلی", start_yr=1379)
    hist_no_nom_all = read_hist(" محصول ناخالص داخلی(بدون نفت )", start_yr=1379)
    sec_sheets = {
        "Ag": "بخش کشاورزی", "Mining": " معدن", "Mfg": " صنعت",
        "Const": " ساختمان", "Util": " آب وبرق و گاز", "Serv": "بخش خدمات",
    }
    sec_nom_all = {k: read_hist(sh, start_yr=1379) for k, sh in sec_sheets.items()}
    wb.close()

    # A. 30-unit spliced GDP (1383-1402)
    idx83 = range(1383, 1394)
    sec_sum_83 = sum(df.loc[idx83] for df in sec_nom_all.values())
    resid_83 = hist_tot_nom_all.loc[idx83] - sec_sum_83
    hist_tot_real83 = pd.DataFrame(0.0, index=idx83, columns=PROVINCES_30)
    for k, df_s in sec_nom_all.items():
        hist_tot_real83 += df_s.loc[idx83].div(defl.loc[idx83, k], axis=0)
    hist_tot_real83 += resid_83.div(defl.loc[idx83, "Total"], axis=0)
    hist_no_real83 = hist_no_nom_all.loc[idx83].div(defl.loc[idx83, "NonOil"], axis=0)

    off30_tot_w = off30.pivot(index="Year_SH", columns="Province", values="GDP_Official_Total_1400")
    off30_no_w = off30.pivot(index="Year_SH", columns="Province", values="GDP_Official_NonOil_1400")
    overlap = [1390, 1391, 1392, 1393]

    spliced_tot = pd.DataFrame(index=range(1383, 1403), columns=PROVINCES_30, dtype=float)
    spliced_no = pd.DataFrame(index=range(1383, 1403), columns=PROVINCES_30, dtype=float)
    log_resid_tot, log_resid_no = [], []
    for p in PROVINCES_30:
        r_tot = (off30_tot_w.loc[overlap, p] / hist_tot_real83.loc[overlap, p]).values
        r_no = (off30_no_w.loc[overlap, p] / hist_no_real83.loc[overlap, p]).values
        f_tot = float(np.exp(np.mean(np.log(r_tot))))
        f_no = float(np.exp(np.mean(np.log(r_no))))
        log_resid_tot.extend(np.log(r_tot) - np.log(f_tot))
        log_resid_no.extend(np.log(r_no) - np.log(f_no))
        spliced_tot.loc[1383:1389, p] = hist_tot_real83.loc[1383:1389, p] * f_tot
        spliced_tot.loc[1390:1402, p] = off30_tot_w.loc[1390:1402, p]
        spliced_no.loc[1383:1389, p] = hist_no_real83.loc[1383:1389, p] * f_no
        spliced_no.loc[1390:1402, p] = off30_no_w.loc[1390:1402, p]

    sigma2_gdp = {
        "NonOil": float(np.var(log_resid_no, ddof=1)),
        "Total": float(np.var(log_resid_tot, ddof=1)),
    }

    spliced_tot.index.name = "Year_SH"
    spliced_no.index.name = "Year_SH"
    gdp30 = spliced_no.reset_index().melt(id_vars="Year_SH", var_name="Province", value_name="GDP_Spliced_NonOil_1400").merge(
        spliced_tot.reset_index().melt(id_vars="Year_SH", var_name="Province", value_name="GDP_Spliced_Total_1400"),
        on=["Province", "Year_SH"],
    ).merge(off30, on=["Province", "Year_SH"], how="left")

    # B. 31-unit observed GDP:
    #    - Official 1390-1402 for all 31 provinces
    #    - Unbalanced Spliced/Official (`GDP_ObsUnbal_*_1400`): 1383-1402 for the 29 unchanging provinces,
    #      and 1390-1402 ONLY for Tehran & Alborz (ZERO fabricated pre-1390 Alborz values!)
    sp29 = gdp30[gdp30["Province"] != "Tehran_Alborz"][["Province", "Year_SH", "GDP_Spliced_NonOil_1400", "GDP_Spliced_Total_1400"]].copy()
    sp29 = sp29.rename(columns={
        "GDP_Spliced_NonOil_1400": "GDP_ObsUnbal_NonOil_1400",
        "GDP_Spliced_Total_1400": "GDP_ObsUnbal_Total_1400",
    })
    ta_off = off31[off31["Province"].isin(["Tehran", "Alborz"])].copy()
    ta_off["GDP_ObsUnbal_NonOil_1400"] = ta_off["GDP_Official_NonOil_1400"]
    ta_off["GDP_ObsUnbal_Total_1400"] = ta_off["GDP_Official_Total_1400"]
    unbal31 = pd.concat([sp29, ta_off[["Province", "Year_SH", "GDP_ObsUnbal_NonOil_1400", "GDP_ObsUnbal_Total_1400"]]], ignore_index=True)
    gdp31 = unbal31.merge(off31, on=["Province", "Year_SH"], how="outer")

    # C. 28-unit pre-Khorasan-split GDP (1379-1402) for out-of-sample deep backcast validation on 1379-1382!
    def collapse28(df_wide):
        out28 = pd.DataFrame(index=df_wide.index, columns=PROVINCES_28, dtype=float)
        for p28 in PROVINCES_28:
            if p28 == "Unified_Khorasan":
                out28[p28] = df_wide[["North Khorasan", "Razavi Khorasan", "South Khorasan"]].fillna(0.0).sum(axis=1)
            else:
                out28[p28] = df_wide[p28]
        return out28

    no28_nom = collapse28(hist_no_nom_all)
    no28_real = no28_nom.div(defl.loc[no28_nom.index, "NonOil"], axis=0)
    off28_no = collapse28(off30_no_w)
    sp28_no = pd.DataFrame(index=range(1379, 1403), columns=PROVINCES_28, dtype=float)
    for p28 in PROVINCES_28:
        r_ov = (off28_no.loc[overlap, p28] / no28_real.loc[overlap, p28]).values
        f28 = float(np.exp(np.mean(np.log(r_ov))))
        sp28_no.loc[1379:1389, p28] = no28_real.loc[1379:1389, p28] * f28
        sp28_no.loc[1390:1402, p28] = off28_no.loc[1390:1402, p28]
    sp28_no.index.name = "Year_SH"
    gdp28_hist_check = sp28_no.reset_index().melt(id_vars="Year_SH", var_name="Province_28", value_name="GDP_Spliced28_NonOil_1400")

    return gdp30, gdp31, gdp28_hist_check, sigma2_gdp


def load_hies_gini():
    g = pd.read_excel(MT_DATA / "Gini" / "Gini_1363_1403_Country.xlsx")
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
# 3. LESSMANN & HENDERSON ECONOMETRIC ENGINE
# =============================================================================
def fit_lessmann_fe(df, y_col, x_col, train_mask, base_yr=1383.0, add_censoring=False, dep_per_capita=False):
    """
    Estimate Lessmann & Seidel (2017)-adapted single-country regional income prediction equation:
      - If dep_per_capita=False (Settled Dataset A Total-Level):
          ln(GDP_it) = alpha_i + beta * ln(NTL_Sum_it) + gamma * (Year_SH - base_yr) + e_it
      - If dep_per_capita=True (Lessmann & Seidel 2017 Exact Eq. [1], ZERO shared denominator):
          ln(GDP_it / Pop_it) = alpha_i + beta * ln(NTL_Sum_it / Area_i) + gamma * (Year_SH - base_yr) + e_it
          (Note: -beta*ln(Area_i) is time-invariant and absorbed identically by province FE alpha_i,
           while Population_it never enters the RHS -> zero shared-denominator bias and exact CRS population scaling!)
    with Liang-Zeger province-clustered standard errors and Duan (1983) smearing retransformation.
    """
    cols = ["Province", "Year_SH", "Population", y_col, x_col]
    if add_censoring:
        cols += ["TopCoded_Pixels", "LowCoded_Pixels"]
    sub = df.loc[train_mask, cols].dropna().copy()
    if dep_per_capita:
        sub["ly"] = np.log(sub[y_col].values / sub["Population"].values)
    else:
        sub["ly"] = np.log(sub[y_col].values)
    sub["lx"] = np.log(sub[x_col].values)
    sub["t"] = sub["Year_SH"].values - base_yr

    provs = sorted(sub["Province"].unique())
    G = len(provs)
    n = len(sub)
    p_idx = {p: i for i, p in enumerate(provs)}

    extra_k = 2 if add_censoring else 0
    k_tot = 2 + extra_k + G
    X = np.zeros((n, k_tot))
    X[:, 0] = sub["lx"].values
    X[:, 1] = sub["t"].values
    if add_censoring:
        X[:, 2] = np.log(sub["TopCoded_Pixels"].values + 1.0)
        X[:, 3] = np.log(sub["LowCoded_Pixels"].values + 1.0)
    for r_i, p in enumerate(sub["Province"].values):
        X[r_i, 2 + extra_k + p_idx[p]] = 1.0

    y = sub["ly"].values
    XtX_inv = np.linalg.inv(X.T @ X)
    b = XtX_inv @ (X.T @ y)
    resid = y - X @ b

    meat = np.zeros((k_tot, k_tot))
    for p in provs:
        m = (sub["Province"].values == p)
        s_g = X[m].T @ resid[m]
        meat += np.outer(s_g, s_g)
    dof = (G / (G - 1.0)) * ((n - 1.0) / (n - k_tot))
    vcov = dof * (XtX_inv @ meat @ XtX_inv)
    se = np.sqrt(np.diag(vcov))

    ly_dm = sub["ly"] - sub.groupby("Province")["ly"].transform("mean")
    r2_within = 1.0 - np.sum(resid ** 2) / np.sum(ly_dm.values ** 2)
    r2_overall = 1.0 - np.sum(resid ** 2) / np.sum((y - y.mean()) ** 2)
    smearing = float(np.mean(np.exp(resid)))
    in_sample_mse = float(np.mean(resid ** 2))

    fe_map = {p: float(b[2 + extra_k + p_idx[p]]) for p in provs}
    return {
        "beta": float(b[0]),
        "se_beta": float(se[0]),
        "gamma": float(b[1]),
        "se_gamma": float(se[1]),
        "delta_top": float(b[2]) if add_censoring else np.nan,
        "se_top": float(se[2]) if add_censoring else np.nan,
        "zeta_low": float(b[3]) if add_censoring else np.nan,
        "se_low": float(se[3]) if add_censoring else np.nan,
        "smearing": smearing,
        "in_sample_mse": in_sample_mse,
        "r2_within": float(r2_within),
        "r2_overall": float(r2_overall),
        "n_obs": int(n),
        "n_provs": int(G),
        "base_yr": base_yr,
        "add_censoring": add_censoring,
        "dep_per_capita": dep_per_capita,
        "fe": fe_map,
    }


def predict_lessmann(df, x_col, model):
    valid_x = df[x_col].notna() & (df[x_col] > 0)
    ly_hat = np.full(len(df), np.nan, dtype=float)
    fe_vals = df["Province"].map(model["fe"]).values
    t_vals = df["Year_SH"].values - model["base_yr"]

    m = valid_x.values & np.isfinite(fe_vals)
    ly = fe_vals[m] + model["beta"] * np.log(df.loc[m, x_col].values) + model["gamma"] * t_vals[m]
    if model["add_censoring"]:
        ly += model["delta_top"] * np.log(df.loc[m, "TopCoded_Pixels"].values + 1.0)
        ly += model["zeta_low"] * np.log(df.loc[m, "LowCoded_Pixels"].values + 1.0)
    if model.get("dep_per_capita", False):
        # Convert predicted log(GDP / Pop) back to log(Total GDP) and Total GDP level (million Rials)
        ly_tot = ly + np.log(df.loc[m, "Population"].values)
        ly_hat[m] = ly_tot
        lvl_hat = np.exp(ly_hat) * model["smearing"]
    else:
        ly_hat[m] = ly
        lvl_hat = np.exp(ly_hat) * model["smearing"]
    return lvl_hat, ly_hat


def build_chain_linked_series(df, obs_col, pred_col):
    """
    Observed GDP where available, chain-linked backward from each province's earliest observed year
    and forward from each province's latest observed year using Lessmann predicted growth ratios.
    Eliminates any level/variance jump at the boundary between observed and predicted years!
    """
    out = df[obs_col].values.copy().astype(float)
    for p, grp in df.groupby("Province"):
        obs_sub = grp[grp[obs_col].notna()]
        if len(obs_sub) == 0:
            continue
        y_min = int(obs_sub["Year_SH"].min())
        y_max = int(obs_sub["Year_SH"].max())
        obs_first = float(obs_sub.loc[obs_sub["Year_SH"] == y_min, obs_col].iloc[0])
        obs_last = float(obs_sub.loc[obs_sub["Year_SH"] == y_max, obs_col].iloc[0])
        pred_first = float(grp.loc[grp["Year_SH"] == y_min, pred_col].iloc[0])
        pred_last = float(grp.loc[grp["Year_SH"] == y_max, pred_col].iloc[0])

        idx_back = grp.index[(grp["Year_SH"] < y_min) & grp[pred_col].notna()]
        if len(idx_back) > 0 and np.isfinite(pred_first) and pred_first > 0:
            out[idx_back] = obs_first * (df.loc[idx_back, pred_col].values / pred_first)

        idx_fwd = grp.index[(grp["Year_SH"] > y_max) & grp[pred_col].notna()]
        if len(idx_fwd) > 0 and np.isfinite(pred_last) and pred_last > 0:
            out[idx_fwd] = obs_last * (df.loc[idx_fwd, pred_col].values / pred_last)
    return out


def run_panel_models(df, geo_tag, y_no_col, y_tot_col, sigma2_gdp, sigma2_ntl_bc_no, sigma2_ntl_bc_tot):
    """Estimate all Lessmann & Henderson model families on a panel (30-prov or 31-prov)."""
    model_summary = []

    # Define specifications:
    # (short_tag, y_col, x_col, y0_train, y1_train, base_yr, gtype, add_cens, valid_predict_start, dep_pc)
    specs = [
        # --- Primary Non-Oil GDP ---
        ("NO_Comb_83_01",     y_no_col,  "NTL_mask10km",     1383, 1401, 1383.0, "NonOil", False, 1371, False),
        ("NO_Comb_83_02",     y_no_col,  "NTL_mask10km",     1383, 1402, 1383.0, "NonOil", False, 1371, False),
        ("NO_LessEq1_83_01",  y_no_col,  "NTL_mask10km",     1383, 1401, 1383.0, "NonOil", False, 1371, True),
        ("NO_LessEq1_83_02",  y_no_col,  "NTL_mask10km",     1383, 1402, 1383.0, "NonOil", False, 1371, True),
        ("NO_VIIRS_91_01",    "GDP_Official_NonOil_1400", "VIIRS_mask10km", 1391, 1401, 1391.0, "NonOil", False, 1391, False),
        ("NO_VIIRS_91_02",    "GDP_Official_NonOil_1400", "VIIRS_mask10km", 1391, 1402, 1391.0, "NonOil", False, 1391, False),
        ("NO_LessCens_83_01", y_no_col,  "NTL_mask10km",     1383, 1401, 1383.0, "NonOil", True,  1371, False),
        ("NO_Dyn10km_83_01",  y_no_col,  "NTL_mask10km_dyn", 1383, 1401, 1383.0, "NonOil", False, 1371, False),
        ("NO_Mask5km_83_01",  y_no_col,  "NTL_mask5km",      1383, 1401, 1383.0, "NonOil", False, 1371, False),
        ("NO_Unmask_83_01",   y_no_col,  "NTL_unmasked",     1383, 1401, 1383.0, "NonOil", False, 1371, False),
        # --- Robustness Total GDP ---
        ("Tot_Comb_83_01",    y_tot_col, "NTL_mask10km",     1383, 1401, 1383.0, "Total",  False, 1371, False),
        ("Tot_Comb_83_02",    y_tot_col, "NTL_mask10km",     1383, 1402, 1383.0, "Total",  False, 1371, False),
        ("Tot_VIIRS_91_01",   "GDP_Official_Total_1400",  "VIIRS_mask10km", 1391, 1401, 1391.0, "Total",  False, 1391, False),
        ("Tot_VIIRS_91_02",   "GDP_Official_Total_1400",  "VIIRS_mask10km", 1391, 1402, 1391.0, "Total",  False, 1391, False),
    ]

    new_cols = {}
    for tag, y_col, x_col, y0, y1, byr, gtype, cens, pred_start, dep_pc in specs:
        tr_mask = (df["Year_SH"] >= y0) & (df["Year_SH"] <= y1) & df[y_col].notna() & df[x_col].notna()
        m = fit_lessmann_fe(df, y_col, x_col, tr_mask, base_yr=byr, add_censoring=cens, dep_per_capita=dep_pc)
        pred_lvl, pred_log = predict_lessmann(df, x_col, m)
        pred_lvl = np.where(df["Year_SH"] >= pred_start, pred_lvl, np.nan)

        # Holdout 1402 test if y1 == 1401
        ho_mask = (df["Year_SH"] == 1402) & df["GDP_Official_" + gtype + "_1400"].notna() & np.isfinite(pred_log)
        if ho_mask.sum() > 0 and y1 == 1401:
            err_ho = pred_log[ho_mask] - np.log(df.loc[ho_mask, "GDP_Official_" + gtype + "_1400"].values)
            ho_rmse = float(np.sqrt(np.mean(err_ho ** 2)))
            ho_bias = float(np.mean(err_ho))
            ho_corr = float(np.corrcoef(pred_log[ho_mask], np.log(df.loc[ho_mask, "GDP_Official_" + gtype + "_1400"].values))[0, 1])
        else:
            ho_rmse, ho_bias, ho_corr = np.nan, np.nan, np.nan

        s2_g = sigma2_gdp[gtype]
        s2_n = sigma2_ntl_bc_no if gtype == "NonOil" else sigma2_ntl_bc_tot
        w_opt = s2_n / (s2_g + s2_n)
        w_hend_iran = 0.484

        new_cols[f"GDP_LessPure_{tag}"] = pred_lvl

        obs_window_mask = (df["Year_SH"] >= y0) & (df["Year_SH"] <= y1) & df[y_col].notna()
        obs_for_hybrid = np.where(obs_window_mask, df[y_col].values, np.nan)
        new_cols[f"GDP_LessHyb_{tag}"] = np.where(np.isfinite(obs_for_hybrid), obs_for_hybrid, pred_lvl)

        tmp_df = pd.DataFrame({
            "Province": df["Province"].values,
            "Year_SH": df["Year_SH"].values,
            "obs": obs_for_hybrid,
            "pred": pred_lvl,
        })
        new_cols[f"GDP_LessChain_{tag}"] = build_chain_linked_series(tmp_df, "obs", "pred")

        obs_all = np.where((df["Year_SH"] >= pred_start) & df[y_col].notna(), df[y_col].values, np.nan)
        new_cols[f"GDP_HendOptW_{tag}"] = np.where(
            np.isfinite(obs_all) & np.isfinite(pred_lvl),
            np.exp(w_opt * np.log(np.where(np.isfinite(obs_all), obs_all, 1.0)) + (1.0 - w_opt) * np.log(np.where(np.isfinite(pred_lvl), pred_lvl, 1.0))),
            pred_lvl,
        )

        if tag in ("NO_Comb_83_01", "NO_Comb_83_02", "NO_LessEq1_83_01", "NO_VIIRS_91_01", "NO_VIIRS_91_02"):
            new_cols[f"GDP_HendIran48_{tag}"] = np.where(
                np.isfinite(obs_all) & np.isfinite(pred_lvl),
                np.exp(w_hend_iran * np.log(np.where(np.isfinite(obs_all), obs_all, 1.0)) + (1.0 - w_hend_iran) * np.log(np.where(np.isfinite(pred_lvl), pred_lvl, 1.0))),
                pred_lvl,
            )

        if tag in ("NO_Comb_83_01", "NO_VIIRS_91_02"):
            dshare_vals = np.full(len(df), np.nan, dtype=float)
            for yr, g_yr in df.groupby("Year_SH"):
                if g_yr[y_col].notna().all() and g_yr[x_col].notna().all() and yr >= pred_start:
                    tot_gdp_yr = g_yr[y_col].sum()
                    sh_gdp = g_yr[y_col].values / tot_gdp_yr
                    sh_ntl = g_yr[x_col].values / g_yr[x_col].sum()
                    sh_blend = 0.50 * sh_gdp + 0.50 * sh_ntl
                    dshare_vals[g_yr.index] = sh_blend * tot_gdp_yr
            new_cols[f"GDP_DirectShare50_{tag}"] = dshare_vals

        model_summary.append({
            "Geography": geo_tag,
            "Model_Tag": tag,
            "Dep_Var_Form": "ln(GDP_pc)" if dep_pc else "ln(GDP_total)",
            "GDP_Target": gtype,
            "NTL_Variable": x_col,
            "Train_Window_SH": f"{y0}-{y1}",
            "N_Obs": m["n_obs"],
            "N_Provinces": m["n_provs"],
            "Beta_lnNTL": m["beta"],
            "SE_Beta_Clustered": m["se_beta"],
            "Gamma_Trend": m["gamma"],
            "SE_Gamma_Clustered": m["se_gamma"],
            "Delta_lnTopCod": m["delta_top"],
            "Zeta_lnLowCod": m["zeta_low"],
            "Duan_Smearing": m["smearing"],
            "R2_Within": m["r2_within"],
            "R2_Overall": m["r2_overall"],
            "Holdout_1402_LogRMSE": ho_rmse,
            "Holdout_1402_LogBias": ho_bias,
            "Holdout_1402_Corr": ho_corr,
            "Henderson_OptWeight_w": w_opt,
        })

    df = pd.concat([df, pd.DataFrame(new_cols, index=df.index)], axis=1)

    pc_cols = {}
    gdp_cols = [c for c in df.columns if c.startswith("GDP_") and not c.endswith("_PC")]
    for c in gdp_cols:
        pc_cols[f"{c}_PC"] = (df[c] * 1e6) / df["Population"]

    ntl_cols = [c for c in df.columns if (c.startswith("NTL_") or c.startswith("VIIRS_") or c.startswith("DMSP_")) and not c.endswith("_PC") and c != "NTL_Sensor"]
    for c in ntl_cols:
        pc_cols[f"{c}_PC"] = df[c] / df["Population"]

    df = pd.concat([df, pd.DataFrame(pc_cols, index=df.index)], axis=1)
    return df, pd.DataFrame(model_summary)


def main():
    print("[1/5] Building 30-province & 31-province population panels (1371-1403 SH)...")
    pop30, pop31 = build_population_30_and_31()

    print("[2/5] Building 30-province, 31-province, and 28-unit (1379-1402 check) real GDP panels...")
    gdp30, gdp31, gdp28_hist, sigma2_gdp = build_gdp_all_tracks()
    hies = load_hies_gini()

    ntl30 = pd.read_csv(OUT_DATA / "NTL_Panel_30provs_1371_1403.csv")
    ntl31 = pd.read_csv(OUT_DATA / "NTL_Panel_31provs_1371_1403.csv")

    df30 = ntl30.merge(pop30, on=["Province", "Year_SH"], how="left") \
                .merge(gdp30, on=["Province", "Year_SH"], how="left") \
                .merge(hies, on="Year_SH", how="left") \
                .sort_values(["Province", "Year_SH"]).reset_index(drop=True)
    assert len(df30) == 30 * 33 == 990

    df31 = ntl31.merge(pop31, on=["Province", "Year_SH"], how="left") \
                .merge(gdp31, on=["Province", "Year_SH"], how="left") \
                .merge(hies, on="Year_SH", how="left") \
                .sort_values(["Province", "Year_SH"]).reset_index(drop=True)
    assert len(df31) == 31 * 33 == 1023

    # Compute out-of-sample 1390-1394 backcast MSE (train 1395-1401) for Dataset B operational sigma^2_NTL
    tr_bc = (df30["Year_SH"] >= 1395) & (df30["Year_SH"] <= 1401)
    te_bc = (df30["Year_SH"] >= 1390) & (df30["Year_SH"] <= 1394)
    m_bc_no = fit_lessmann_fe(df30, "GDP_Spliced_NonOil_1400", "NTL_mask10km", tr_bc)
    _, bc_log_no = predict_lessmann(df30, "NTL_mask10km", m_bc_no)
    err_bc_no = bc_log_no[te_bc] - np.log(df30.loc[te_bc, "GDP_Spliced_NonOil_1400"].values)
    s2_ntl_no = float(np.mean(err_bc_no ** 2))

    m_bc_tot = fit_lessmann_fe(df30, "GDP_Spliced_Total_1400", "NTL_mask10km", tr_bc)
    _, bc_log_tot = predict_lessmann(df30, "NTL_mask10km", m_bc_tot)
    err_bc_tot = bc_log_tot[te_bc] - np.log(df30.loc[te_bc, "GDP_Spliced_Total_1400"].values)
    s2_ntl_tot = float(np.mean(err_bc_tot ** 2))

    print("[3/5] Estimating all Lessmann & Henderson specifications on 30-Province Primary Panel...")
    df30, sum30 = run_panel_models(df30, "30_Provinces", "GDP_Spliced_NonOil_1400", "GDP_Spliced_Total_1400", sigma2_gdp, s2_ntl_no, s2_ntl_tot)

    print("[4/5] Estimating all Lessmann & Henderson specifications on 31-Province Panel...")
    df31, sum31 = run_panel_models(df31, "31_Provinces", "GDP_ObsUnbal_NonOil_1400", "GDP_ObsUnbal_Total_1400", sigma2_gdp, s2_ntl_no, s2_ntl_tot)

    # Historical 1379-1382 Out-of-Sample Backcast Check against actual 28-Unit SCI Regional Accounts!
    print("[5/5] Running deep historical out-of-sample check on 1379-1382 SH (28 pre-Khorasan-split units)...")
    p28_pred = df30[df30["Year_SH"].between(1379, 1402)][[
        "Province", "Year_SH", "Population",
        "GDP_LessPure_NO_Comb_83_01", "GDP_LessChain_NO_Comb_83_01", "GDP_LessPure_NO_LessEq1_83_01"
    ]].copy()
    p28_pred["Province_28"] = p28_pred["Province"].map(to_en28)
    p28_agg = p28_pred.groupby(["Province_28", "Year_SH"], as_index=False)[[
        "Population", "GDP_LessPure_NO_Comb_83_01", "GDP_LessChain_NO_Comb_83_01", "GDP_LessPure_NO_LessEq1_83_01"
    ]].sum()
    chk28 = p28_agg.merge(gdp28_hist, on=["Province_28", "Year_SH"])
    oos_79_82 = chk28[chk28["Year_SH"].between(1379, 1382)].copy()
    err_pure_79_82 = np.log(oos_79_82["GDP_LessPure_NO_Comb_83_01"].values) - np.log(oos_79_82["GDP_Spliced28_NonOil_1400"].values)
    err_eq1_79_82 = np.log(oos_79_82["GDP_LessPure_NO_LessEq1_83_01"].values) - np.log(oos_79_82["GDP_Spliced28_NonOil_1400"].values)
    err_chain_79_82 = np.log(oos_79_82["GDP_LessChain_NO_Comb_83_01"].values) - np.log(oos_79_82["GDP_Spliced28_NonOil_1400"].values)
    corr_79_82 = float(np.corrcoef(np.log(oos_79_82["GDP_LessPure_NO_Comb_83_01"].values), np.log(oos_79_82["GDP_Spliced28_NonOil_1400"].values))[0, 1])

    hist_val_summary = pd.DataFrame([
        {
            "Validation_Test": "Forward Holdout 1402 SH (30-Prov, Combined NTL 1383-1401)",
            "N_Obs": 30,
            "LogRMSE": float(sum30.loc[sum30["Model_Tag"] == "NO_Comb_83_01", "Holdout_1402_LogRMSE"].iloc[0]),
            "LogBias": float(sum30.loc[sum30["Model_Tag"] == "NO_Comb_83_01", "Holdout_1402_LogBias"].iloc[0]),
            "LogCorr": float(sum30.loc[sum30["Model_Tag"] == "NO_Comb_83_01", "Holdout_1402_Corr"].iloc[0]),
        },
        {
            "Validation_Test": "Forward Holdout 1402 SH (30-Prov, VIIRS-Only 1391-1401)",
            "N_Obs": 30,
            "LogRMSE": float(sum30.loc[sum30["Model_Tag"] == "NO_VIIRS_91_01", "Holdout_1402_LogRMSE"].iloc[0]),
            "LogBias": float(sum30.loc[sum30["Model_Tag"] == "NO_VIIRS_91_01", "Holdout_1402_LogBias"].iloc[0]),
            "LogCorr": float(sum30.loc[sum30["Model_Tag"] == "NO_VIIRS_91_01", "Holdout_1402_Corr"].iloc[0]),
        },
        {
            "Validation_Test": "Forward Holdout 1402 SH (31-Prov, Combined NTL 1383-1401 unbal.)",
            "N_Obs": 31,
            "LogRMSE": float(sum31.loc[sum31["Model_Tag"] == "NO_Comb_83_01", "Holdout_1402_LogRMSE"].iloc[0]),
            "LogBias": float(sum31.loc[sum31["Model_Tag"] == "NO_Comb_83_01", "Holdout_1402_LogBias"].iloc[0]),
            "LogCorr": float(sum31.loc[sum31["Model_Tag"] == "NO_Comb_83_01", "Holdout_1402_Corr"].iloc[0]),
        },
        {
            "Validation_Test": "Forward Holdout 1402 SH (31-Prov, VIIRS-Only 1391-1401)",
            "N_Obs": 31,
            "LogRMSE": float(sum31.loc[sum31["Model_Tag"] == "NO_VIIRS_91_01", "Holdout_1402_LogRMSE"].iloc[0]),
            "LogBias": float(sum31.loc[sum31["Model_Tag"] == "NO_VIIRS_91_01", "Holdout_1402_LogBias"].iloc[0]),
            "LogCorr": float(sum31.loc[sum31["Model_Tag"] == "NO_VIIRS_91_01", "Holdout_1402_Corr"].iloc[0]),
        },
        {
            "Validation_Test": "Mid-Sample Backcast 1390-1394 SH (30-Prov, Train 1395-1401)",
            "N_Obs": int(te_bc.sum()),
            "LogRMSE": float(np.sqrt(np.mean(err_bc_no ** 2))),
            "LogBias": float(np.mean(err_bc_no)),
            "LogCorr": float(np.corrcoef(bc_log_no[te_bc], np.log(df30.loc[te_bc, "GDP_Spliced_NonOil_1400"].values))[0, 1]),
        },
        {
            "Validation_Test": "Deep Historical Backcast 1379-1382 SH (28-Prov SCI Accounts, Pure Lessmann)",
            "N_Obs": len(oos_79_82),
            "LogRMSE": float(np.sqrt(np.mean(err_pure_79_82 ** 2))),
            "LogBias": float(np.mean(err_pure_79_82)),
            "LogCorr": corr_79_82,
        },
        {
            "Validation_Test": "Deep Historical Backcast 1379-1382 SH (28-Prov SCI Accounts, Chain-Linked)",
            "N_Obs": len(oos_79_82),
            "LogRMSE": float(np.sqrt(np.mean(err_chain_79_82 ** 2))),
            "LogBias": float(np.mean(err_chain_79_82)),
            "LogCorr": float(np.corrcoef(np.log(oos_79_82["GDP_LessChain_NO_Comb_83_01"].values), np.log(oos_79_82["GDP_Spliced28_NonOil_1400"].values))[0, 1]),
        },
    ])

    all_models = pd.concat([sum30, sum31], ignore_index=True)

    # Save CSVs & Stata .dta files
    df30.to_csv(OUT_DATA / "Provincial_Panel_30provs_1371_1403.csv", index=False, encoding="utf-8-sig")
    df31.to_csv(OUT_DATA / "Provincial_Panel_31provs_1371_1403.csv", index=False, encoding="utf-8-sig")
    chk28.to_csv(OUT_DATA / "Historical_28Units_Backcast_Check_1379_1402.csv", index=False, encoding="utf-8-sig")
    all_models.to_csv(OUT_DATA / "Provincial_Calibration_Models_Summary.csv", index=False, encoding="utf-8-sig")
    hist_val_summary.to_csv(OUT_DATA / "Provincial_OOS_Validation_Suite.csv", index=False, encoding="utf-8-sig")

    # Export clean Stata .dta panels (ensuring unique <=32-char Stata column names)
    def save_stata_clean(df_in, path_dta):
        st = df_in.copy()
        new_cols = []
        seen = set()
        for c in st.columns:
            sc = c.replace("GDP_", "G_").replace("Official_", "Off_").replace("Spliced_", "Spl_") \
                  .replace("ObsUnbal_", "ObsU_").replace("LessPure_", "LP_").replace("LessHyb_", "LH_") \
                  .replace("LessChain_", "LC_").replace("HendOptW_", "HO_").replace("HendIran48_", "H48_") \
                  .replace("DirectShare50_", "DS50_")[:32]
            assert sc not in seen, f"Duplicate Stata col {sc} from {c}"
            seen.add(sc)
            new_cols.append(sc)
        col_map_df = pd.DataFrame({"Original_Column": list(st.columns), "Stata_Column": new_cols})
        st.columns = new_cols
        st.to_stata(path_dta, write_index=False, version=118)
        return col_map_df

    cmap30 = save_stata_clean(df30, OUT_DATA / "Provincial_Panel_30provs_1371_1403.dta")
    cmap31 = save_stata_clean(df31, OUT_DATA / "Provincial_Panel_31provs_1371_1403.dta")
    cmap30.to_csv(OUT_DATA / "Stata_Variable_Dictionary_Panels.csv", index=False, encoding="utf-8-sig")

    print("\n=== ALL CALIBRATION MODELS (30 & 31 PROVINCES) ===")
    print(all_models[["Geography", "Model_Tag", "Train_Window_SH", "N_Obs", "Beta_lnNTL", "SE_Beta_Clustered", "Gamma_Trend", "R2_Within", "Holdout_1402_LogRMSE"]].round(4).to_string(index=False))
    print("\n=== MULTI-HORIZON OUT-OF-SAMPLE VALIDATION SUITE ===")
    print(hist_val_summary.round(4).to_string(index=False))
    print("\nStep 2 complete!")


if __name__ == "__main__":
    main()
