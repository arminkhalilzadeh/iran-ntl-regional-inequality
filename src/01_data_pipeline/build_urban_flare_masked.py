"""
Reproducible Pixel-Level Flare-Masked Urban NTL Pipeline (2012-2024 / 1391-1403 SH)
===================================================================================
Applies pixel-level gas-flare masking (exact same 5km & 10km circular buffers around
the 545 World Bank GFMR / VIIRS Nightfire sites with GHS-SMOD 2020 >= 21 urban pixel
protection used in the provincial script) directly to all 13 annual 500m VIIRS rasters
PRIOR to urban cluster delineation.

For each flare-masking regime (mask10km [primary], mask5km [sensitivity], unmasked [v1.0 comparison]):
  - Delineates NTL-defined cities on the 500m equal-area EPSG:6933 grid:
      * 4-neighbor connectivity, 3x3 cross morphological opening, min area 2 km^2 (8 pixels)
      * Thresholds: T=5 and T=3 nW/cm^2/sr on Band 1 (average_masked)
      * Boundary models: Fixed (2018 reference) and Dynamic (annual)
  - Joins area-conserving reprojected & geometrically interpolated GHSL population
    (GHS_POP 2010, 2015, 2020, 2025 -> annual 2012-2024).
  - Computes population-weighted and unweighted urban inequality indices
    (Gini, MLD, Theil T, GE(-1), CV, P90/P10) on NTL per capita (sum_radiance / pop)
    and on mean/sum radiance, for both 2012-2024 and 2013-2024 (excluding provisional 2012).

Outputs written to: My_thesis/Data/Urban_NTL/Flare_Masked_v2/
  - Urban_Cluster_Panel_{mask}_{model}_T{thr}_2012_2024.csv (for mask10km primary)
  - Urban_Inequality_Indices_FlareMasked_2012_2024.csv
  - Urban_Annual_Summary_FlareMasked_2012_2024.csv
  - Urban_FlareMasked_Results.xlsx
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
from scipy.ndimage import binary_opening, label

ROOT = Path(os.environ.get("THESIS_ROOT", r"c:\Users\ars\Desktop\Econ\Thesis")) / "My_thesis"
DATA = ROOT / "Data"
OUT = DATA / "Urban_NTL" / "Flare_Masked_v2"
OUT.mkdir(parents=True, exist_ok=True)

VIIRS_FILES = sorted(glob.glob(str(DATA / "Urban_NTL/Iran_Urban_Panel/rasters/VIIRS_Iran_*_500m.tif"))) \
    + [str(DATA / "Urban_NTL/Iran_Urban_2018/VIIRS_Iran_2018_500m.tif")]
FLARES_CSV = DATA / "Gas_Flares" / "Iran_Gas_Flares_UniqueSites_2012_2025.csv"
FLARES_PANEL_CSV = DATA / "Gas_Flares" / "Iran_Gas_Flares_Panel_2012_2025.csv"
SMOD_TIF = DATA / "GHSL" / "Iran_GHS_SMOD_E2020_GLOBE_R2023A_4326_30ss.tif"
POP_TIFS = {
    yr: DATA / "GHSL" / f"Iran_GHS_POP_E{yr}_GLOBE_R2023A_4326_30ss.tif"
    for yr in (2010, 2015, 2020, 2025)
}

BUFFERS_KM = [10, 5]
SMOD_URBAN_MIN = 21
THRESHOLDS = [5, 3]
MIN_PIXELS = 8  # 8 * 0.25 km^2 = 2.0 km^2
CROSS_STRUCT = np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]], dtype=bool)  # 4-neighbor cross


def pixel_area_km2_4326(transform, height, width):
    """Exact spherical-band area (km^2) per row for a regular lat/lon grid."""
    R = 6371.0088
    dlon = np.deg2rad(abs(transform.a))
    rows = np.arange(height)
    lat_top = np.deg2rad(transform.f + rows * transform.e)
    lat_bot = np.deg2rad(transform.f + (rows + 1) * transform.e)
    row_area = (R ** 2) * dlon * np.abs(np.sin(lat_top) - np.sin(lat_bot))
    return np.broadcast_to(row_area[:, None], (height, width))


def reproject_ghsl_pop_to_500m(pop_path, dst_shape, dst_transform, dst_crs):
    """Mass-conserving reprojection of GHS_POP count raster to 500m EPSG:6933."""
    with rasterio.open(pop_path) as src:
        raw = src.read(1).astype("float64")
        if src.nodata is not None:
            raw[raw == src.nodata] = 0.0
        raw = np.clip(raw, 0.0, None)
        area_km2 = pixel_area_km2_4326(src.transform, src.height, src.width)
        density = raw / area_km2  # persons per km^2

        dst_dens = np.zeros(dst_shape, dtype="float32")
        reproject(
            density.astype("float32"), dst_dens,
            src_transform=src.transform, src_crs=src.crs,
            dst_transform=dst_transform, dst_crs=dst_crs,
            resampling=Resampling.bilinear,
        )
        dst_pop = np.clip(dst_dens, 0.0, None) * 0.25  # 500m x 500m = 0.25 km^2
        raw_sum = float(raw.sum())
        dst_sum = float(dst_pop.sum())
        return dst_pop, raw_sum, dst_sum


def delineate_clusters(rad, threshold):
    """Threshold -> 3x3 cross opening -> 4-neighbor labeling -> filter >= MIN_PIXELS."""
    binary = rad >= threshold
    opened = binary_opening(binary, structure=CROSS_STRUCT)
    lbl, n_feat = label(opened, structure=CROSS_STRUCT)
    if n_feat == 0:
        return np.zeros_like(lbl, dtype=np.int32), 0
    counts = np.bincount(lbl.ravel())
    keep = counts >= MIN_PIXELS
    keep[0] = False
    # Re-index surviving clusters cleanly 1..K
    remap = np.zeros(len(counts), dtype=np.int32)
    n_keep = int(keep.sum())
    remap[keep] = np.arange(1, n_keep + 1, dtype=np.int32)
    return remap[lbl], n_keep


def compute_ineq(values, weights=None):
    v = np.asarray(values, dtype=float)
    if weights is None:
        w = np.ones_like(v)
    else:
        w = np.asarray(weights, dtype=float)
    mask = np.isfinite(v) & np.isfinite(w) & (v > 0) & (w > 0)
    v, w = v[mask], w[mask]
    if len(v) < 2:
        return {}
    wn = w / w.sum()
    mu = float(np.sum(wn * v))
    order = np.argsort(v)
    vs, ws = v[order], wn[order]
    cum_w = np.cumsum(ws)
    cum_wv = np.cumsum(ws * vs)
    cum_wv_prev = np.concatenate(([0.0], cum_wv[:-1]))
    w_gini = 1.0 - 2.0 * float(np.sum(ws * (cum_wv_prev + cum_wv) / (2.0 * mu)))

    n = len(vs)
    u_gini = float((2.0 * np.sum(np.arange(1, n + 1) * vs) / (n * np.sum(vs))) - (n + 1.0) / n)
    mld = float(np.sum(ws * np.log(mu / vs)))
    theil_t = float(np.sum(ws * (vs / mu) * np.log(vs / mu)))
    ge_m1 = float(0.5 * np.sum(ws * ((mu / vs) - 1.0)))
    w_cv = float(np.sqrt(np.sum(ws * ((vs - mu) ** 2))) / mu)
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
        "N_Clusters_Valid": int(len(v)),
    }


def extract_cluster_stats(lbl, n_clusters, rad, pop, year, model, thr, mask_name):
    """Fast vectorized cluster aggregation using np.bincount."""
    if n_clusters == 0:
        return pd.DataFrame()
    flat_l = lbl.ravel()
    nz = flat_l > 0
    l_nz = flat_l[nz]
    r_nz = rad.ravel()[nz]
    p_nz = pop.ravel()[nz]

    px_cnt = np.bincount(l_nz, minlength=n_clusters + 1)[1:]
    rad_sum = np.bincount(l_nz, weights=r_nz, minlength=n_clusters + 1)[1:]
    pop_sum = np.bincount(l_nz, weights=p_nz, minlength=n_clusters + 1)[1:]

    df = pd.DataFrame({
        "cluster_id": np.arange(1, n_clusters + 1),
        "year": year,
        "year_sh": year - 621,
        "mask_regime": mask_name,
        "boundary_model": model,
        "threshold": thr,
        "pixel_count": px_cnt,
        "area_km2": px_cnt * 0.25,
        "sum_radiance": rad_sum,
        "mean_radiance": rad_sum / px_cnt,
        "ghsl_pop": pop_sum,
    })
    # NTL per capita (only meaningful for clusters with positive population >= 100)
    df["ntl_per_capita"] = np.where(df["ghsl_pop"] >= 100.0, df["sum_radiance"] / df["ghsl_pop"], np.nan)
    return df


def main():
    # Map year -> raster path
    year_paths = {}
    for p in VIIRS_FILES:
        yr = int([tok for tok in Path(p).stem.split("_") if tok.isdigit() and len(tok) == 4][0])
        year_paths[yr] = p
    years = sorted(year_paths.keys())
    assert years == list(range(2012, 2025)), f"Unexpected years: {years}"

    # Read reference grid metadata from 2018
    with rasterio.open(year_paths[2018]) as ref:
        dst_crs, dst_transform, dst_shape = ref.crs, ref.transform, ref.shape

    print("[1/4] Building urban-protected gas-flare masks on 500m EPSG:6933 grid...")
    smod = np.zeros(dst_shape, dtype="uint8")
    with rasterio.open(SMOD_TIF) as s:
        reproject(
            s.read(1), smod,
            src_transform=s.transform, src_crs=s.crs,
            dst_transform=dst_transform, dst_crs=dst_crs,
            resampling=Resampling.nearest,
        )
    urban_protect = smod >= SMOD_URBAN_MIN

    fl = pd.read_csv(FLARES_CSV)
    pts = gpd.GeoDataFrame(fl, geometry=gpd.points_from_xy(fl["lon"], fl["lat"]), crs="EPSG:4326").to_crs(dst_crs)
    static_masks = {"unmasked": None}
    for km in BUFFERS_KM:
        buf = pts.geometry.buffer(km * 1000.0)
        m = rasterize(((g, 1) for g in buf), out_shape=dst_shape, transform=dst_transform, fill=0, dtype="uint8").astype(bool)
        static_masks[f"mask{km}km"] = m & ~urban_protect
        print(f"  Static flare mask {km}km: {int(m.sum()):,} raw px -> {int(static_masks[f'mask{km}km'].sum()):,} masked px (after GHS-SMOD>=21 protection)")

    # Dynamic year-by-year flare masks (only sites with BCM > 0 in year t, GHS-SMOD>=21 protected)
    fl_pan = pd.read_csv(FLARES_PANEL_CSV)
    fl_pan = fl_pan[(fl_pan["BCM"] > 0) & (fl_pan["Year"].isin(years))].copy()
    fl_pan["Year"] = fl_pan["Year"].astype(int)
    pts_pan = gpd.GeoDataFrame(fl_pan, geometry=gpd.points_from_xy(fl_pan["lon"], fl_pan["lat"]), crs="EPSG:4326").to_crs(dst_crs)

    dyn_masks = {f"mask{km}km_dyn": {} for km in BUFFERS_KM}
    for yr in years:
        sub_pts = pts_pan[pts_pan["Year"] == yr]
        for km in BUFFERS_KM:
            buf = sub_pts.geometry.buffer(km * 1000.0)
            m = rasterize(((g, 1) for g in buf), out_shape=dst_shape, transform=dst_transform, fill=0, dtype="uint8").astype(bool)
            dyn_masks[f"mask{km}km_dyn"][yr] = m & ~urban_protect
    print(f"  Dynamic flare masks built for 2012-2024 (active sites: {pts_pan.groupby('Year').size().min()}..{pts_pan.groupby('Year').size().max()})")

    all_regimes = ["unmasked", "mask10km", "mask5km", "mask10km_dyn", "mask5km_dyn"]

    def get_mask(mname, yr):
        if mname in static_masks:
            return static_masks[mname]
        return dyn_masks[mname][yr]

    print("[2/4] Reprojecting GHSL population (2010, 2015, 2020, 2025) with mass conservation...")
    pop_epochs = {}
    for yr, ppath in POP_TIFS.items():
        arr, s_raw, s_dst = reproject_ghsl_pop_to_500m(ppath, dst_shape, dst_transform, dst_crs)
        pop_epochs[yr] = arr
        print(f"  GHSL {yr}: raw={s_raw/1e6:.2f}M -> 500m grid={s_dst/1e6:.2f}M (ratio={s_dst/s_raw:.4f})")

    def get_pop_year(yr):
        """Log-linear (geometric) interpolation between 5-year GHSL epochs."""
        if yr in pop_epochs:
            return pop_epochs[yr]
        y0 = (yr // 5) * 5
        y1 = y0 + 5
        frac = (yr - y0) / 5.0
        p0, p1 = pop_epochs[y0], pop_epochs[y1]
        # Geometric where both > 0, linear fallback where either is 0
        both = (p0 > 0) & (p1 > 0)
        out = (1.0 - frac) * p0 + frac * p1
        out[both] = p0[both] * ((p1[both] / p0[both]) ** frac)
        return out

    # Pre-load 2018 radiance to build Fixed-2018 city labels for each (mask_regime, threshold)
    print("[3/4] Delineating Fixed-2018 reference cities & processing all 13 years (2012-2024)...")
    with rasterio.open(year_paths[2018]) as r18:
        rad18_raw = r18.read(1).astype("float32")
        if r18.nodata is not None:
            rad18_raw[rad18_raw == r18.nodata] = 0.0
        rad18_raw = np.clip(np.nan_to_num(rad18_raw), 0.0, None)

    fixed_labels = {}
    for mname in all_regimes:
        fmask18 = get_mask(mname, 2018)
        r18 = np.where(fmask18, 0.0, rad18_raw) if fmask18 is not None else rad18_raw
        for thr in THRESHOLDS:
            lbl18, n18 = delineate_clusters(r18, thr)
            fixed_labels[(mname, thr)] = (lbl18, n18)
            print(f"  Fixed 2018 [{mname}, T={thr}]: {n18} clusters")

    ineq_rows = []
    summary_rows = []
    saved_panels = {}  # Store full cluster panels for mask10km (static) and mask10km_dyn (dynamic)

    for yr in years:
        with rasterio.open(year_paths[yr]) as r:
            rad_raw = r.read(1).astype("float32")
            if r.nodata is not None:
                rad_raw[rad_raw == r.nodata] = 0.0
            rad_raw = np.clip(np.nan_to_num(rad_raw), 0.0, None)
        pop_yr = get_pop_year(yr)

        for mname in all_regimes:
            fmask = get_mask(mname, yr)
            rad = np.where(fmask, 0.0, rad_raw) if fmask is not None else rad_raw
            for thr in THRESHOLDS:
                # A. Fixed-2018 boundaries
                lbl_fix, n_fix = fixed_labels[(mname, thr)]
                df_fix = extract_cluster_stats(lbl_fix, n_fix, rad, pop_yr, yr, "Fixed_2018", thr, mname)

                # B. Dynamic annual boundaries
                lbl_dyn, n_dyn = delineate_clusters(rad, thr)
                df_dyn = extract_cluster_stats(lbl_dyn, n_dyn, rad, pop_yr, yr, "Dynamic", thr, mname)

                for model_name, df_c in [("Fixed_2018", df_fix), ("Dynamic", df_dyn)]:
                    if mname in ("mask10km", "mask10km_dyn"):
                        saved_panels.setdefault((mname, model_name, thr), []).append(df_c)

                    valid_pop = df_c[df_c["ghsl_pop"] >= 100.0]
                    summary_rows.append({
                        "Year": yr, "Year_SH": yr - 621, "Mask_Regime": mname,
                        "Boundary_Model": model_name, "Threshold": thr,
                        "N_Clusters_All": int(len(df_c)),
                        "N_Clusters_PopGe100": int(len(valid_pop)),
                        "Total_Urban_Area_km2": float(df_c["area_km2"].sum()),
                        "Total_Urban_Pop_M": float(df_c["ghsl_pop"].sum() / 1e6),
                        "Total_Urban_Radiance": float(df_c["sum_radiance"].sum()),
                    })

                    # Population-weighted inequality on NTL per capita (clusters with pop >= 100)
                    res_pc = compute_ineq(valid_pop["ntl_per_capita"].values, valid_pop["ghsl_pop"].values)
                    if res_pc:
                        res_pc.update({
                            "Year": yr, "Year_SH": yr - 621, "Mask_Regime": mname,
                            "Boundary_Model": model_name, "Threshold": thr,
                            "Metric": "NTL_Per_Capita_PopWeighted",
                            "Is_Provisional_2012": int(yr == 2012),
                        })
                        ineq_rows.append(res_pc)

                    # Also unweighted inequality on sum_radiance (all clusters, comparable to v1.0)
                    res_sum = compute_ineq(df_c["sum_radiance"].values, weights=None)
                    if res_sum:
                        res_sum.update({
                            "Year": yr, "Year_SH": yr - 621, "Mask_Regime": mname,
                            "Boundary_Model": model_name, "Threshold": thr,
                            "Metric": "Sum_Radiance_Unweighted",
                            "Is_Provisional_2012": int(yr == 2012),
                        })
                        ineq_rows.append(res_sum)
        print(f"  Processed year {yr} (1391+{yr-2012})", flush=True)

    print("[4/4] Saving flare-masked urban panels, inequality tables, and Excel summary...")
    df_ineq = pd.DataFrame(ineq_rows)
    df_sum = pd.DataFrame(summary_rows)

    df_ineq.to_csv(OUT / "Urban_Inequality_Indices_FlareMasked_2012_2024.csv", index=False, encoding="utf-8-sig")
    df_sum.to_csv(OUT / "Urban_Annual_Summary_FlareMasked_2012_2024.csv", index=False, encoding="utf-8-sig")

    for (mname, model_name, thr), dfs in saved_panels.items():
        full_c = pd.concat(dfs, ignore_index=True)
        full_c.to_csv(OUT / f"Urban_Clusters_{mname}_{model_name}_T{thr}_2012_2024.csv", index=False, encoding="utf-8-sig")

    # Summary comparison: 2013 vs 2024 (excluding provisional 2012)
    pc = df_ineq[df_ineq["Metric"] == "NTL_Per_Capita_PopWeighted"].copy()
    piv_g = pc.pivot_table(index="Year", columns=["Mask_Regime", "Boundary_Model", "Threshold"], values="Weighted_Gini")

    with pd.ExcelWriter(OUT / "Urban_FlareMasked_Results.xlsx", engine="openpyxl") as xw:
        df_sum.to_excel(xw, sheet_name="Annual_Summary", index=False)
        df_ineq.to_excel(xw, sheet_name="Inequality_Long", index=False)
        piv_g.to_excel(xw, sheet_name="Gini_PopWeighted_Wide")

    print("\n=== URBAN POP-WEIGHTED GINI (NTL PER CAPITA): UNMASKED vs STATIC vs DYNAMIC (Fixed_2018, T=5 & T=3) ===")
    cols = [
        ("unmasked", "Fixed_2018", 5), ("mask10km", "Fixed_2018", 5), ("mask10km_dyn", "Fixed_2018", 5),
        ("mask10km", "Fixed_2018", 3), ("mask10km_dyn", "Fixed_2018", 3),
    ]
    print(piv_g.loc[[2012, 2013, 2016, 2018, 2020, 2022, 2024], cols].round(4).to_string())
    print("\nDONE! All urban flare-masked outputs written to:", OUT)


if __name__ == "__main__":
    main()
