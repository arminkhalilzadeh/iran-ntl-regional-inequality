"""
Provincial nighttime-light (NTL) panel for Iran on 30 stable units (Tehran + Alborz merged).

Sources (column `Source`):
  - "DMSP_cal"      : Li et al. (2020) harmonized product, calibrated DMSP layer, 1992-2013 (DN 0-63).
  - "VIIRS_native"  : annual 500 m VIIRS radiance rasters already built for the urban module
                      (Data/Urban_NTL), 2012-2024 (nW/cm2/sr, EPSG:6933). 2012 = provisional Apr-Dec median.
  - "VIIRS_simDMSP" : Li et al. simulated-DMSP layer from VIIRS, 2013-2024. Kept ONLY as a diagnostic:
                      its between-province distribution breaks in 2017 (province growth ratios 1.2-2.45 vs
                      0.85-1.32 in native VIIRS) and its 63-DN cap compresses bright cores (Tehran).
                      Do not use it for inequality indices.

Recommended provincial series: DMSP_cal for 1992-2013 and VIIRS_native for 2012-2024, linked through the
2012-2013 overlap (or reported as two segments with a marked sensor break at 1391/1392 SH).

Processing choices:
  - DMSP: pixels with DN <= 7 set to 0 (authors' recommendation). VIIRS: negative values set to 0.
  - Flare mask: circular buffers around the 545 World Bank / VIIRS Nightfire flare sites in Iran (2012-2025),
    applied as a static mask to all years (pre-2012 locations unobserved; static mask assumes flaring at the
    same oil/gas fields). Pixels classified as urban in GHS-SMOD 2020 (code >= 21) are NOT masked, so towns
    located on oil fields (Ahvaz, Gachsaran, ...) keep their light. GHS-SMOD is built from built-up area and
    population, not from NTL, so this protection is independent of the flares themselves.
    Baseline radius 10 km; 5 km as sensitivity.
  - Zonal rule: pixel centre inside polygon, no area weighting.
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

ROOT = Path(os.environ.get("THESIS_ROOT", r"c:\Users\ars\Desktop\Econ\Thesis")) / "My_thesis"
NTL_DIR = ROOT / "Data" / "Harmonized_NTL_1992_2024"
VIIRS_FILES = sorted(glob.glob(str(ROOT / "Data/Urban_NTL/Iran_Urban_Panel/rasters/VIIRS_Iran_*_500m.tif"))) \
    + [str(ROOT / "Data/Urban_NTL/Iran_Urban_2018/VIIRS_Iran_2018_500m.tif")]
SHP = ROOT / "Data" / "Province shape file" / "iran.shp"
FLARES = ROOT / "Data" / "Gas_Flares" / "Iran_Gas_Flares_UniqueSites_2012_2025.csv"
FLARES_PANEL = ROOT / "Data" / "Gas_Flares" / "Iran_Gas_Flares_Panel_2012_2025.csv"
SMOD = ROOT / "Data" / "GHSL" / "Iran_GHS_SMOD_E2020_GLOBE_R2023A_4326_30ss.tif"
OUT = ROOT / "Data" / "Provincial_NTL"
OUT.mkdir(parents=True, exist_ok=True)

DN_THRESHOLD = 7
BUFFERS_KM = [5, 10]
SMOD_URBAN_MIN = 21
FLARE_PROVINCES = ["Bushehr", "Khuzestan", "Ilam", "Kohgiluyeh & Boyerahmad"]

# Shapefile names -> names used in the existing master panel (hies_ntl_gdp_master)
NAME_MAP = {
    "Alborz": "Tehran_Alborz", "Tehran": "Tehran_Alborz",
    "Ardabil": "Ardabil", "Bushehr": "Bushehr",
    "Chahar Mahaal and Bakhtiari": "Chaharmahal and Bakhtiari",
    "East Azarbaijan": "East Azerbaijan", "West Azarbaijan": "West Azerbaijan",
    "fars": "Fars", "Gilan": "Gilan", "Golestan": "Golestan", "Hamedan": "Hamadan",
    "Hormozgan": "Hormozgan", "Ilam": "Ilam", "Isfahan": "Isfahan", "Kerman": "Kerman",
    "Kermanshah": "Kermanshah", "Khuzestan": "Khuzestan",
    "Kohgiluyeh and Boyer-Ahmad": "Kohgiluyeh & Boyerahmad", "Kurdistan": "Kurdistan",
    "Lorestan": "Lorestan", "Markazi": "Markazi", "Mazandaran": "Mazandaran",
    "North Khorasan": "North Khorasan", "Qazvin": "Qazvin", "Qom": "Qom",
    "Razavi Khorasan": "Razavi Khorasan", "Semnan": "Semnan",
    "Sistan and Baluchistan": "Sistan and Baluchestan", "South Khorasan": "South Khorasan",
    "Yazd": "Yazd", "Zanjan": "Zanjan",
}


def load_units():
    prov = gpd.read_file(SHP)[["name", "geometry"]]
    prov["Province_EN"] = prov["name"].map(NAME_MAP)
    assert prov["Province_EN"].notna().all()
    prov = prov.dissolve(by="Province_EN", as_index=False)
    assert len(prov) == 30
    prov["pid"] = np.arange(1, 31)
    return prov


class Grid:
    """Zones, flare masks and helpers for one raster grid."""

    def __init__(self, ref_path, prov, flare_pts, flare_panel_pts=None):
        with rasterio.open(ref_path) as r:
            self.crs, self.transform, self.shape = r.crs, r.transform, r.shape
        self.zone = rasterize(zip(prov.to_crs(self.crs).geometry, prov["pid"]), out_shape=self.shape,
                              transform=self.transform, fill=0, dtype="int16")
        self.pids = prov["pid"].to_numpy()
        # GHS-SMOD resampled (nearest) to this grid -> urban protection layer
        smod = np.zeros(self.shape, dtype="uint8")
        with rasterio.open(SMOD) as s:
            reproject(s.read(1), smod, src_transform=s.transform, src_crs=s.crs,
                      dst_transform=self.transform, dst_crs=self.crs, resampling=Resampling.nearest)
        self.urban = smod >= SMOD_URBAN_MIN
        self.masks = {}
        for km in BUFFERS_KM:
            buf = flare_pts.to_crs("EPSG:6933").buffer(km * 1000).to_crs(self.crs)
            m = rasterize(((g, 1) for g in buf), out_shape=self.shape, transform=self.transform,
                          fill=0, dtype="uint8").astype(bool)
            self.masks[km] = m & ~self.urban
        # Dynamic year-by-year masks (2012-2024 active sites with BCM > 0, GHS-SMOD>=21 protected)
        self.dyn_masks = {km: {} for km in BUFFERS_KM}
        if flare_panel_pts is not None:
            pts_eq = flare_panel_pts.to_crs("EPSG:6933")
            for yr in range(2012, 2025):
                sub = pts_eq[pts_eq["Year"] == yr]
                for km in BUFFERS_KM:
                    buf = sub.geometry.buffer(km * 1000).to_crs(self.crs)
                    m = rasterize(((g, 1) for g in buf), out_shape=self.shape, transform=self.transform,
                                  fill=0, dtype="uint8").astype(bool)
                    self.dyn_masks[km][yr] = m & ~self.urban
        self.n_px = self.zsum(np.ones(self.shape))

    def zsum(self, arr):
        return np.bincount(self.zone.ravel(), weights=arr.ravel(), minlength=31)[self.pids]

    def stats(self, arr, prov, year, source):
        rec = pd.DataFrame({"Province_EN": prov["Province_EN"], "Year": year, "Year_SH": year - 621,
                            "Source": source, "Sum": self.zsum(arr),
                            "Lit_pixels": self.zsum((arr > 0).astype(float))})
        for km in BUFFERS_KM:
            rec[f"Sum_mask{km}km"] = self.zsum(np.where(self.masks[km], 0.0, arr))
            dmask = self.dyn_masks[km].get(year, self.masks[km])
            rec[f"Sum_mask{km}km_dyn"] = self.zsum(np.where(dmask, 0.0, arr))
        rec["Mean"] = rec["Sum"] / self.n_px
        rec["N_pixels"] = self.n_px
        return rec


def main():
    prov = load_units()
    fl = pd.read_csv(FLARES)
    pts = gpd.GeoDataFrame(fl, geometry=gpd.points_from_xy(fl["lon"], fl["lat"]), crs="EPSG:4326")
    fl_p = pd.read_csv(FLARES_PANEL)
    fl_p = fl_p[(fl_p["BCM"] > 0) & (fl_p["Year"].between(2012, 2024))].copy()
    fl_p["Year"] = fl_p["Year"].astype(int)
    pts_panel = gpd.GeoDataFrame(fl_p, geometry=gpd.points_from_xy(fl_p["lon"], fl_p["lat"]), crs="EPSG:4326")
    recs = []

    # --- Li et al. harmonized product
    g = Grid(NTL_DIR / "Iran_Harmonized_DN_NTL_1992_calDMSP.tif", prov, pts, pts_panel)
    li_files = [(y, NTL_DIR / f"Iran_Harmonized_DN_NTL_{y}_calDMSP.tif", "DMSP_cal") for y in range(1992, 2014)]
    li_files += [(2013, NTL_DIR / "Iran_DN_NTL_2013_simVIIRS.tif", "VIIRS_simDMSP")]
    li_files += [(y, NTL_DIR / f"Iran_Harmonized_DN_NTL_{y}_simVIIRS.tif", "VIIRS_simDMSP") for y in range(2014, 2025)]
    for y, p, src in li_files:
        with rasterio.open(p) as r:
            dn = r.read(1).astype("float64")
        recs.append(g.stats(np.where(dn > DN_THRESHOLD, dn, 0.0), prov, y, src))

    # --- Native VIIRS (urban-module rasters)
    gv = Grid(VIIRS_FILES[0], prov, pts, pts_panel)
    for p in VIIRS_FILES:
        y = int([t for t in Path(p).stem.split("_") if t.isdigit() and len(t) == 4][0])
        with rasterio.open(p) as r:
            assert r.transform == gv.transform and r.shape == gv.shape
            a = r.read(1).astype("float64")
            if r.nodata is not None:
                a[a == r.nodata] = np.nan
        recs.append(gv.stats(np.nan_to_num(np.clip(a, 0, None)), prov, y, "VIIRS_native"))
        print("VIIRS", y, flush=True)

    panel = pd.concat(recs, ignore_index=True)
    panel["Flare_province"] = panel["Province_EN"].isin(FLARE_PROVINCES).astype(int)
    panel = panel.sort_values(["Source", "Province_EN", "Year"]).reset_index(drop=True)
    panel.to_csv(OUT / "Iran_Province_NTL_1992_2024.csv", index=False, encoding="utf-8-sig")

    # --- QA: share of light removed by the masks, per source and province
    def share(d, km):
        return 1 - d[f"Sum_mask{km}km"].sum() / d["Sum"].sum()
    qa = (panel[panel.Source != "VIIRS_simDMSP"]
          .groupby(["Province_EN", "Source"])
          .apply(lambda d: pd.Series({f"removed_{km}km": share(d, km) for km in BUFFERS_KM}), include_groups=False)
          .unstack("Source"))
    qa.columns = [f"{a}_{b}" for a, b in qa.columns]
    qa = qa.sort_values("removed_10km_VIIRS_native", ascending=False)
    qa.to_csv(OUT / "Iran_Province_NTL_Flare_QA.csv", encoding="utf-8-sig")
    print(qa.round(3).head(12).to_string())

    # --- Overlap check DMSP_cal vs VIIRS_native (2012-2013): province ranking agreement
    w = panel.pivot_table(index="Province_EN", columns=["Source", "Year"], values="Sum_mask10km")
    for y in (2012, 2013):
        a, b = np.log(w[("DMSP_cal", y)]), np.log(w[("VIIRS_native", y)])
        print(f"{y}: corr(log DMSP_cal, log VIIRS_native) = {np.corrcoef(a, b)[0, 1]:.3f}")

    # --- Figure: Tehran_Alborz share of national light by source (shows the simDMSP artifact)
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(1, 2, figsize=(12, 4.2))
    for src, st in [("DMSP_cal", "-"), ("VIIRS_native", "-"), ("VIIRS_simDMSP", ":")]:
        d = panel[panel.Source == src]
        tot = d.groupby("Year")["Sum_mask10km"].sum()
        teh = d[d.Province_EN == "Tehran_Alborz"].set_index("Year")["Sum_mask10km"]
        ax[0].plot(teh.index, teh / tot, ls=st, lw=2, label=src)
        fp = d[d.Flare_province == 1].groupby("Year")[["Sum", "Sum_mask10km"]].sum()
        ax[1].plot(fp.index, fp["Sum_mask10km"] / fp["Sum"], ls=st, lw=2, label=src)
    ax[0].set_title("Tehran+Alborz share of national light (masked)")
    ax[1].set_title("Flare provinces: masked / unmasked light")
    for a in ax:
        a.set_xlabel("Year"); a.legend()
    fig.tight_layout()
    fig.savefig(OUT / "Iran_Province_NTL_QA.png", dpi=150)
    print("done")


if __name__ == "__main__":
    main()
