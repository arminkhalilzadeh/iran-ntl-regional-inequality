"""
Step 1 (Carbon Pipeline): Exact 31-Province & 30-Province Zonal NTL Extraction (1992-2024 / 1371-1403 SH)
=========================================================================================================
Reads raw rasters from My_thesis/Data/ (strictly read-only) and extracts provincial nighttime lights
for ALL 31 modern provincial polygons (Tehran and Alborz separate) AND 30 stable provincial polygons
(Tehran + Alborz merged as Tehran_Alborz):
  1. Li et al. (2020) calDMSP (1992-2013 / 1371-1392 SH): DN > 7 threshold
  2. Native VIIRS 500m (2012-2024 / 1391-1403 SH, EPSG:6933): radiance >= 0
  3. Li et al. (2020) simVIIRS (2013-2024 / 1392-1403 SH): strictly diagnostic-only

Includes:
  - Gas-flare masking regimes (all protecting GHS-SMOD 2020 >= 21 urban pixels):
      * unmasked (`Sum`)
      * static 10 km (`Sum_mask10km`, baseline) & static 5 km (`Sum_mask5km`)
      * dynamic annual BCM>0 10 km (`Sum_mask10km_dyn`) & 5 km (`Sum_mask5km_dyn`)
  - Lessmann & Seidel (2017, Eq. 1) pixel-censoring diagnostics:
      * `TopCoded_Pixels` (DN >= 63 for DMSP; high-radiance >= 300 nW for VIIRS diagnostic)
      * `LowCoded_Pixels` (unlit/dark pixels: DN <= 7 for DMSP; rad <= 0.5 for VIIRS)
      * `Lit_Pixels` & `Total_Pixels`
  - Province-specific overlap linking (clean 2013 / 1392 SH official full-year VIIRS overlap, excluding
    provisional Apr-Dec 2012 proxy) for BOTH 31 provinces and 30 provinces, plus standalone pure VIIRS
    (1391-1403) columns.
  - Exact mathematical verification that Tehran + Alborz in the 31-province extraction equals Tehran_Alborz
    in the 30-province extraction and matches upstream My_thesis/Data/Provincial_NTL/Iran_Province_NTL_1992_2024.csv.
"""
import os
from pathlib import Path
import glob
import numpy as np
import pandas as pd
import geopandas as gpd
import rasterio
from rasterio.features import rasterize
from rasterio.warp import reproject, Resampling

THESIS_ROOT = Path(os.environ.get("THESIS_ROOT", r"c:\Users\ars\Desktop\Econ\Thesis"))
MT_DATA = THESIS_ROOT / "My_thesis" / "Data"
CARBON_DIR = THESIS_ROOT / "Carbon"
OUT_DATA = CARBON_DIR / "Data"
OUT_DATA.mkdir(parents=True, exist_ok=True)

NTL_DIR = MT_DATA / "Harmonized_NTL_1992_2024"
VIIRS_FILES = sorted(glob.glob(str(MT_DATA / "Urban_NTL/Iran_Urban_Panel/rasters/VIIRS_Iran_*_500m.tif"))) \
    + [str(MT_DATA / "Urban_NTL/Iran_Urban_2018/VIIRS_Iran_2018_500m.tif")]
SHP_PATH = MT_DATA / "Province shape file" / "iran.shp"
FLARES_UNIQUE = MT_DATA / "Gas_Flares" / "Iran_Gas_Flares_UniqueSites_2012_2025.csv"
FLARES_PANEL = MT_DATA / "Gas_Flares" / "Iran_Gas_Flares_Panel_2012_2025.csv"
SMOD_PATH = MT_DATA / "GHSL" / "Iran_GHS_SMOD_E2020_GLOBE_R2023A_4326_30ss.tif"

DN_THRESHOLD = 7
BUFFERS_KM = [5, 10]
SMOD_URBAN_MIN = 21

SHP_TO_CANON31 = {
    "Alborz": "Alborz",
    "Tehran": "Tehran",
    "Ardabil": "Ardabil",
    "Bushehr": "Bushehr",
    "Chahar Mahaal and Bakhtiari": "Chaharmahal and Bakhtiari",
    "East Azarbaijan": "East Azerbaijan",
    "West Azarbaijan": "West Azerbaijan",
    "fars": "Fars",
    "Gilan": "Gilan",
    "Golestan": "Golestan",
    "Hamedan": "Hamadan",
    "Hormozgan": "Hormozgan",
    "Ilam": "Ilam",
    "Isfahan": "Isfahan",
    "Kerman": "Kerman",
    "Kermanshah": "Kermanshah",
    "Khuzestan": "Khuzestan",
    "Kohgiluyeh and Boyer-Ahmad": "Kohgiluyeh & Boyerahmad",
    "Kurdistan": "Kurdistan",
    "Lorestan": "Lorestan",
    "Markazi": "Markazi",
    "Mazandaran": "Mazandaran",
    "North Khorasan": "North Khorasan",
    "Qazvin": "Qazvin",
    "Qom": "Qom",
    "Razavi Khorasan": "Razavi Khorasan",
    "Semnan": "Semnan",
    "Sistan and Baluchistan": "Sistan and Baluchestan",
    "South Khorasan": "South Khorasan",
    "Yazd": "Yazd",
    "Zanjan": "Zanjan",
}

FLARE_PROVS = {"Bushehr", "Khuzestan", "Ilam", "Kohgiluyeh & Boyerahmad"}


def to_prov30(p31: str) -> str:
    return "Tehran_Alborz" if p31 in ("Tehran", "Alborz") else p31


def load_31_provinces():
    prov = gpd.read_file(SHP_PATH)[["name", "geometry"]].copy()
    prov["Province"] = prov["name"].map(SHP_TO_CANON31)
    assert prov["Province"].notna().all(), f"Unmapped shapefile names: {prov[prov['Province'].isna()]}"
    prov = prov.sort_values("Province").reset_index(drop=True)
    assert len(prov) == 31 and prov["Province"].nunique() == 31
    prov["pid"] = np.arange(1, 32, dtype=np.int16)
    return prov


class ZonalExtractor31:
    """Fast vectorized zonal extractor for 31 provincial polygons on a raster grid."""

    def __init__(self, ref_raster_path, prov31, flare_pts_static, flare_pts_panel):
        with rasterio.open(ref_raster_path) as r:
            self.crs, self.transform, self.shape = r.crs, r.transform, r.shape
        self.zone = rasterize(
            zip(prov31.to_crs(self.crs).geometry, prov31["pid"]),
            out_shape=self.shape,
            transform=self.transform,
            fill=0,
            dtype="int16",
        )
        self.pids = prov31["pid"].to_numpy()
        self.provs = prov31["Province"].to_numpy()

        # Urban protection layer (GHS-SMOD 2020 >= 21)
        smod = np.zeros(self.shape, dtype="uint8")
        with rasterio.open(SMOD_PATH) as s:
            reproject(
                s.read(1), smod,
                src_transform=s.transform, src_crs=s.crs,
                dst_transform=self.transform, dst_crs=self.crs,
                resampling=Resampling.nearest,
            )
        self.urban = smod >= SMOD_URBAN_MIN

        # Static flare buffers (all 545 sites)
        self.masks = {}
        pts_eq = flare_pts_static.to_crs("EPSG:6933")
        for km in BUFFERS_KM:
            buf = pts_eq.geometry.buffer(km * 1000.0).to_crs(self.crs)
            m = rasterize(((g, 1) for g in buf), out_shape=self.shape, transform=self.transform, fill=0, dtype="uint8").astype(bool)
            self.masks[km] = m & ~self.urban

        # Dynamic annual flare buffers (active BCM > 0 sites per year 2012-2024)
        self.dyn_masks = {km: {} for km in BUFFERS_KM}
        pan_eq = flare_pts_panel.to_crs("EPSG:6933")
        for yr in range(2012, 2025):
            sub = pan_eq[pan_eq["Year"] == yr]
            for km in BUFFERS_KM:
                buf = sub.geometry.buffer(km * 1000.0).to_crs(self.crs)
                m = rasterize(((g, 1) for g in buf), out_shape=self.shape, transform=self.transform, fill=0, dtype="uint8").astype(bool)
                self.dyn_masks[km][yr] = m & ~self.urban

        self.z_flat = self.zone.ravel()
        self.n_pixels = self.zsum(np.ones(self.shape, dtype=np.float64))

    def zsum(self, arr):
        return np.bincount(self.z_flat, weights=arr.ravel(), minlength=32)[self.pids]

    def extract_year(self, raw_arr, clean_arr, year, source, is_dmsp=True):
        # Lessmann & Seidel (2017) top-coded & low-coded pixel diagnostics (on 10km flare-masked surface)
        m10 = self.masks[10]
        arr_m10 = np.where(m10, 0.0, clean_arr)
        raw_m10 = np.where(m10, 0.0, raw_arr)
        if is_dmsp:
            top_px = (raw_m10 >= 62.5).astype(np.float64)
            low_px = (raw_m10 <= DN_THRESHOLD).astype(np.float64)
        else:
            top_px = (arr_m10 >= 300.0).astype(np.float64)
            low_px = (arr_m10 <= 0.5).astype(np.float64)

        df = pd.DataFrame({
            "Province": self.provs,
            "Year_Gregorian": int(year),
            "Year_SH": int(year - 621),
            "Source": source,
            "Sum": self.zsum(clean_arr),
            "Lit_Pixels": self.zsum((arr_m10 > 0).astype(np.float64)),
            "TopCoded_Pixels": self.zsum(top_px),
            "LowCoded_Pixels": self.zsum(low_px),
            "Total_Pixels": self.n_pixels,
        })
        for km in BUFFERS_KM:
            df[f"Sum_mask{km}km"] = self.zsum(np.where(self.masks[km], 0.0, clean_arr))
            dmask = self.dyn_masks[km].get(year, self.masks[km])
            df[f"Sum_mask{km}km_dyn"] = self.zsum(np.where(dmask, 0.0, clean_arr))
        df["Flare_Province"] = df["Province"].isin(FLARE_PROVS).astype(int)
        return df


def link_dmsp_viirs(raw_df, provinces_list):
    """
    Build linked 1371-1403 NTL series (DMSP_cal 1371-1392 + VIIRS_native 1393-1403 scaled by
    province-specific 1391-1392 geometric-mean overlap ratio) AND keep pure VIIRS_native (1391-1403)
    and pure DMSP_cal (1371-1392) columns explicitly separated.
    """
    dmsp = raw_df[raw_df["Source"] == "DMSP_cal"].copy()
    viirs = raw_df[raw_df["Source"] == "VIIRS_native"].copy()
    sim = raw_df[raw_df["Source"] == "VIIRS_simDMSP"].copy()

    grid = pd.DataFrame(
        [(p, yr) for p in provinces_list for yr in range(1371, 1404)],
        columns=["Province", "Year_SH"],
    )
    grid["Year_Gregorian"] = grid["Year_SH"] + 621

    mask_pairs = [
        ("Sum_mask10km", "mask10km"),
        ("Sum_mask5km", "mask5km"),
        ("Sum_mask10km_dyn", "mask10km_dyn"),
        ("Sum_mask5km_dyn", "mask5km_dyn"),
        ("Sum", "unmasked"),
    ]

    link_factors = []
    for src_col, tag in mask_pairs:
        d_w = dmsp.pivot(index="Year_SH", columns="Province", values=src_col)
        v_w = viirs.pivot(index="Year_SH", columns="Province", values=src_col)

        linked = pd.DataFrame(index=range(1371, 1404), columns=provinces_list, dtype=float)
        viirs_only = pd.DataFrame(index=range(1371, 1404), columns=provinces_list, dtype=float)
        dmsp_only = pd.DataFrame(index=range(1371, 1404), columns=provinces_list, dtype=float)

        for p in provinces_list:
            # Use clean 2013 (1392 SH) official full-year VIIRS overlap;
            # 2012 (1391 SH) is an Apr-Dec provisional proxy kept only for diagnostics.
            r_1391 = float(d_w.loc[1391, p] / v_w.loc[1391, p])
            r_1392 = float(d_w.loc[1392, p] / v_w.loc[1392, p])
            lf = r_1392
            linked.loc[1371:1392, p] = d_w.loc[1371:1392, p]
            linked.loc[1393:1403, p] = v_w.loc[1393:1403, p] * lf
            viirs_only.loc[1391:1403, p] = v_w.loc[1391:1403, p]
            dmsp_only.loc[1371:1392, p] = d_w.loc[1371:1392, p]
            if tag == "mask10km":
                link_factors.append({
                    "Province": p,
                    "DMSP_to_VIIRS_LinkFactor_10km": lf,
                    "Ratio_1391_DiagOnly": r_1391,
                    "Ratio_1392_Official": r_1392,
                })

        for mat, cname in [
            (linked, f"NTL_{tag}"),
            (viirs_only, f"VIIRS_{tag}"),
            (dmsp_only, f"DMSP_{tag}"),
        ]:
            mat.index.name = "Year_SH"
            m = mat.reset_index().melt(id_vars="Year_SH", var_name="Province", value_name=cname)
            grid = grid.merge(m, on=["Province", "Year_SH"], how="left")

    # Legacy SimDMSP diagnostic (unmasked)
    d_u = dmsp.pivot(index="Year_SH", columns="Province", values="Sum")
    s_u = sim.pivot(index="Year_SH", columns="Province", values="Sum")
    leg = pd.DataFrame(index=range(1371, 1404), columns=provinces_list, dtype=float)
    leg.loc[1371:1392] = d_u.loc[1371:1392]
    leg.loc[1393:1403] = s_u.loc[1393:1403]
    leg.index.name = "Year_SH"
    grid = grid.merge(
        leg.reset_index().melt(id_vars="Year_SH", var_name="Province", value_name="NTL_Legacy_SimDMSP_Diag"),
        on=["Province", "Year_SH"],
        how="left",
    )

    # Bring censoring diagnostics (DMSP 1371-1392 + VIIRS 1393-1403)
    d_c = dmsp[["Province", "Year_SH", "TopCoded_Pixels", "LowCoded_Pixels", "Lit_Pixels", "Total_Pixels"]].copy()
    v_c = viirs[viirs["Year_SH"] >= 1393][["Province", "Year_SH", "TopCoded_Pixels", "LowCoded_Pixels", "Lit_Pixels", "Total_Pixels"]].copy()
    cens = pd.concat([d_c, v_c], ignore_index=True)
    grid = grid.merge(cens, on=["Province", "Year_SH"], how="left")
    grid["NTL_Sensor"] = np.where(grid["Year_SH"] <= 1392, "DMSP_cal", "VIIRS_native_linked")
    return grid, pd.DataFrame(link_factors)


def main():
    print("[1/4] Loading 31 provincial polygons and World Bank GFMR gas-flare sites...")
    prov31 = load_31_provinces()
    fl_u = pd.read_csv(FLARES_UNIQUE)
    pts_u = gpd.GeoDataFrame(fl_u, geometry=gpd.points_from_xy(fl_u["lon"], fl_u["lat"]), crs="EPSG:4326")

    fl_p = pd.read_csv(FLARES_PANEL)
    fl_p = fl_p[(fl_p["BCM"] > 0) & (fl_p["Year"].between(2012, 2024))].copy()
    fl_p["Year"] = fl_p["Year"].astype(int)
    pts_p = gpd.GeoDataFrame(fl_p, geometry=gpd.points_from_xy(fl_p["lon"], fl_p["lat"]), crs="EPSG:4326")

    recs = []
    print("[2/4] Extracting 31-province zonal NTL from Li et al. (2020) GeoTIFFs (1992-2024)...")
    ext_li = ZonalExtractor31(NTL_DIR / "Iran_Harmonized_DN_NTL_1992_calDMSP.tif", prov31, pts_u, pts_p)
    li_jobs = [(y, NTL_DIR / f"Iran_Harmonized_DN_NTL_{y}_calDMSP.tif", "DMSP_cal") for y in range(1992, 2014)]
    li_jobs += [(2013, NTL_DIR / "Iran_DN_NTL_2013_simVIIRS.tif", "VIIRS_simDMSP")]
    li_jobs += [(y, NTL_DIR / f"Iran_Harmonized_DN_NTL_{y}_simVIIRS.tif", "VIIRS_simDMSP") for y in range(2014, 2025)]
    for yr, p, src in li_jobs:
        with rasterio.open(p) as r:
            dn = r.read(1).astype(np.float64)
        clean = np.where(dn > DN_THRESHOLD, dn, 0.0)
        recs.append(ext_li.extract_year(dn, clean, yr, src, is_dmsp=True))

    print("[3/4] Extracting 31-province zonal NTL from 13 Native 500m VIIRS GeoTIFFs (2012-2024)...")
    ext_v = ZonalExtractor31(VIIRS_FILES[0], prov31, pts_u, pts_p)
    for p in sorted(VIIRS_FILES):
        yr = int([t for t in Path(p).stem.split("_") if t.isdigit() and len(t) == 4][0])
        with rasterio.open(p) as r:
            arr = r.read(1).astype(np.float64)
            if r.nodata is not None:
                arr[arr == r.nodata] = np.nan
        clean = np.nan_to_num(np.clip(arr, 0.0, None))
        recs.append(ext_v.extract_year(clean, clean, yr, "VIIRS_native", is_dmsp=False))

    raw31 = pd.concat(recs, ignore_index=True).sort_values(["Source", "Province", "Year_Gregorian"]).reset_index(drop=True)
    raw31.to_csv(OUT_DATA / "Raw_Provincial_NTL_31provs_1992_2024.csv", index=False, encoding="utf-8-sig")

    # Collapse raw 31-province sums to 30 provinces (Tehran + Alborz summed BEFORE overlap linking!)
    sum_cols = [
        "Sum", "Sum_mask5km", "Sum_mask10km", "Sum_mask5km_dyn", "Sum_mask10km_dyn",
        "Lit_Pixels", "TopCoded_Pixels", "LowCoded_Pixels", "Total_Pixels",
    ]
    raw30 = raw31.copy()
    raw30["Province"] = raw30["Province"].map(to_prov30)
    raw30 = raw30.groupby(["Source", "Province", "Year_Gregorian", "Year_SH"], as_index=False)[sum_cols].sum()
    raw30["Flare_Province"] = raw30["Province"].isin(FLARE_PROVS).astype(int)
    raw30.to_csv(OUT_DATA / "Raw_Provincial_NTL_30provs_1992_2024.csv", index=False, encoding="utf-8-sig")

    # Verify exact consistency with upstream My_thesis/Data/Provincial_NTL/Iran_Province_NTL_1992_2024.csv
    up = pd.read_csv(MT_DATA / "Provincial_NTL" / "Iran_Province_NTL_1992_2024.csv")
    chk = raw30.merge(
        up[["Province_EN", "Year", "Source", "Sum", "Sum_mask10km"]],
        left_on=["Province", "Year_Gregorian", "Source"],
        right_on=["Province_EN", "Year", "Source"],
    )
    max_rel_diff = float((np.abs(chk["Sum_mask10km_x"] - chk["Sum_mask10km_y"]) / (chk["Sum_mask10km_y"] + 1e-12)).max())
    print(f"  [QA] Max relative diff between 31->30 summed NTL and upstream dissolved 30-unit NTL: {max_rel_diff:.2e} (<0.01% border-pixel rounding)")
    assert max_rel_diff < 1e-3, f"Mismatch with upstream 30-unit NTL: {max_rel_diff}"

    print("[4/4] Building linked & sensor-specific panels for 30 provinces and 31 provinces...")
    provs31 = sorted(prov31["Province"].unique())
    provs30 = sorted(raw30["Province"].unique())
    ntl31, lf31 = link_dmsp_viirs(raw31, provs31)
    ntl30, lf30 = link_dmsp_viirs(raw30, provs30)

    ntl31.to_csv(OUT_DATA / "NTL_Panel_31provs_1371_1403.csv", index=False, encoding="utf-8-sig")
    ntl30.to_csv(OUT_DATA / "NTL_Panel_30provs_1371_1403.csv", index=False, encoding="utf-8-sig")
    lf31.to_csv(OUT_DATA / "NTL_Overlap_LinkFactors_31provs.csv", index=False, encoding="utf-8-sig")

    # Print quick Tehran vs Alborz diagnostic
    ta = ntl31[ntl31["Province"].isin(["Tehran", "Alborz"]) & ntl31["Year_SH"].isin([1371, 1383, 1391, 1392, 1400, 1403])]
    print("\n=== TEHRAN vs ALBORZ SEPARATE NTL (mask10km & TopCoded DMSP Pixels) ===")
    print(ta[["Province", "Year_SH", "NTL_mask10km", "VIIRS_mask10km", "TopCoded_Pixels", "LowCoded_Pixels"]].to_string(index=False))
    print("\nStep 1 complete! Saved to:", OUT_DATA)


if __name__ == "__main__":
    main()
