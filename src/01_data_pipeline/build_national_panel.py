"""
Build clean National Annual Accounts (1340-1402 SH, SCI base 1400)
and merged National NTL-GDP Validation Dataset (1371-1402 SH, N=32).

Inputs:
  - My_thesis/Data/GDP/National/annual_accounts_1340-1402_base1400-Publish_BL-14050816161937.xlsx
  - My_thesis/Data/Master_Panel/Provincial_Master_30units_1371_1403.csv

Outputs:
  - My_thesis/Data/GDP/National/SCI_National_Accounts_1340_1402_Base1400_Clean.csv
  - My_thesis/Data/Master_Panel/National_Annual_NTL_GDP_1371_1402.csv
  - My_thesis/Data/Master_Panel/National_Annual_NTL_GDP_1371_1402.dta
"""

import os
from pathlib import Path
import numpy as np
import pandas as pd
import openpyxl

ROOT = Path(os.environ.get("THESIS_ROOT", r"c:\Users\ars\Desktop\Econ\Thesis"))
NAT_XLSX = ROOT / "My_thesis/Data/GDP/National/annual_accounts_1340-1402_base1400-Publish_BL-14050816161937.xlsx"
PROV_CSV = ROOT / "My_thesis/Data/Master_Panel/Provincial_Master_30units_1371_1403.csv"

OUT_CLEAN_NAT = ROOT / "My_thesis/Data/GDP/National/SCI_National_Accounts_1340_1402_Base1400_Clean.csv"
OUT_PANEL_CSV = ROOT / "My_thesis/Data/Master_Panel/National_Annual_NTL_GDP_1371_1402.csv"
OUT_PANEL_DTA = ROOT / "My_thesis/Data/Master_Panel/National_Annual_NTL_GDP_1371_1402.dta"


def extract_table(wb, sheet_name):
    """Extract key macro aggregates from SCI Table1 (current) or Table2 (constant 1400)."""
    ws = wb[sheet_name]
    rows = list(ws.iter_rows(values_only=True))
    col_map = {
        int(v): idx
        for idx, v in enumerate(rows[1])
        if isinstance(v, (int, float)) and 1300 <= v <= 1410
    }
    records = []
    for y in sorted(col_map.keys()):
        c = col_map[y]
        agri = float(rows[2][c])        # Row 03: Agriculture
        mining = float(rows[3][c])      # Row 04: Mining (92-96% oil & gas extraction)
        manuf = float(rows[4][c])       # Row 05: Manufacturing
        util = float(rows[5][c])        # Row 06: Water, electricity, gas
        constr = float(rows[6][c])      # Row 07: Construction
        va_basic = float(rows[16][c])   # Row 17: Total Value Added at basic prices
        net_tax = float(rows[17][c])    # Row 18: Net taxes on products
        gdp_mkt = float(rows[20][c])    # Row 21: GDP at market prices
        services = va_basic - (agri + mining + manuf + util + constr)
        records.append({
            "Year_SH": y,
            "Year_AD": y + 621,
            "Agriculture": agri,
            "Mining_OilGas": mining,
            "Manufacturing": manuf,
            "Utilities": util,
            "Construction": constr,
            "Services": services,
            "VA_Basic": va_basic,
            "VA_NonMining": va_basic - mining,
            "Net_Taxes": net_tax,
            "GDP_Market": gdp_mkt,
            "GDP_NonMining_Mkt": gdp_mkt - mining,
        })
    return pd.DataFrame(records)


def main():
    wb = openpyxl.load_workbook(NAT_XLSX, read_only=True, data_only=True)
    df_cur = extract_table(wb, "Table1")
    df_real = extract_table(wb, "Table2")

    # Save clean 1340-1402 national accounts (constant 1400 + implicit GDP deflator)
    df_clean = df_real.copy()
    df_clean["GDP_Market_Current"] = df_cur["GDP_Market"]
    df_clean["VA_Basic_Current"] = df_cur["VA_Basic"]
    df_clean["Implicit_GDP_Deflator_1400"] = 100.0 * df_cur["GDP_Market"] / df_real["GDP_Market"]
    df_clean.to_csv(OUT_CLEAN_NAT, index=False)
    print(f"Saved clean national accounts (1340-1402, N={len(df_clean)}): {OUT_CLEAN_NAT}")

    # Aggregate provincial harmonized NTL & population to national level (1371-1403)
    df_prov = pd.read_csv(PROV_CSV)
    ycol = [c for c in df_prov.columns if c.lower() == "year_sh"][0]
    ntl_agg = df_prov.groupby(ycol, as_index=False).agg(
        NTL_mask10km=("NTL_mask10km", "sum"),
        NTL_mask5km=("NTL_mask5km", "sum"),
        NTL_unmasked=("NTL_unmasked", "sum"),
        NTL_Legacy_SimDMSP=("NTL_Legacy_SimDMSP_Diag", "sum"),
        Population=("Population", "sum"),
    ).rename(columns={ycol: "Year_SH"})

    # Merge national real GDP (1371-1402) with national NTL
    df_nat = df_clean[(df_clean["Year_SH"] >= 1371) & (df_clean["Year_SH"] <= 1402)].merge(
        ntl_agg, on="Year_SH", how="inner"
    ).sort_values("Year_SH").reset_index(drop=True)

    df_nat["NTL_Sensor"] = np.where(df_nat["Year_SH"] <= 1391, "DMSP_cal", "VIIRS_native")
    df_nat["t"] = df_nat["Year_SH"] - 1371

    # Add log variables for regressions
    for col, lname in [
        ("GDP_Market", "ln_gdp_mkt"),
        ("VA_Basic", "ln_va_basic"),
        ("VA_NonMining", "ln_va_nonmining"),
        ("NTL_mask10km", "ln_ntl_mask10km"),
        ("NTL_mask5km", "ln_ntl_mask5km"),
        ("NTL_unmasked", "ln_ntl_unmasked"),
    ]:
        df_nat[lname] = np.log(df_nat[col])

    df_nat.to_csv(OUT_PANEL_CSV, index=False)
    df_nat.to_stata(OUT_PANEL_DTA, write_index=False, version=118)
    print(f"Saved national NTL-GDP panel (1371-1402, N={len(df_nat)}): {OUT_PANEL_CSV}")
    print(f"Saved Stata dataset: {OUT_PANEL_DTA}")


if __name__ == "__main__":
    main()
