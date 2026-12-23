# Data Sources & Directory Guide

Only small, redistributable boundary files are tracked in `data/`:

| Path | Description |
|---|---|
| `shapefile/iran.*` | Provincial boundaries of Iran (ESRI shapefile, 31 provinces) |

Large satellite GeoTIFFs, GHSL grids, and Statistical Center of Iran (SCI) Excel releases are excluded via `.gitignore`. To reproduce the full pipeline from scratch, place raw inputs in the `My_thesis/Data/` layout expected by `src/01_data_pipeline/`:

| Input Folder | Content | Source |
|---|---|---|
| `Harmonized_NTL_1992_2024/` | 34 annual harmonized DMSP/VIIRS GeoTIFFs (1992–2024) | Li et al. (2020) v10 (`10.6084/m9.figshare.9828827`) |
| `Urban_NTL/Iran_Urban_Panel/rasters/` & `Iran_Urban_2018/` | Annual 500 m VIIRS `average_masked` GeoTIFFs (`EPSG:6933`, 2012–2024) | Earth Observation Group (EOG) via Google Earth Engine |
| `GHSL/` | `GHS_SMOD` (2020) and `GHS_POP` (2010, 2015, 2020, 2025) clipped to Iran | European Commission JRC (R2023A) |
| `Gas_Flares/` | `Iran_Gas_Flares_UniqueSites_2012_2025.csv` & `Iran_Gas_Flares_Panel_2012_2025.csv` | World Bank GFMR / VIIRS Nightfire |
| `GDP/` | Provincial accounts (`1390–1402 SH` base 1400; archival `1379–1393 SH`) & Annual National Accounts (`1340–1402 SH` base 1400) | Statistical Center of Iran (SCI) |
| `Pop/` & `CPI/` | Provincial population series (`1379–1404 SH`) & national CPI | Statistical Center of Iran (SCI) |
| `Gini/` & `Validation/` | Official national household expenditure Gini (`1363–1403 SH`) & HIES microdata summaries | SCI / HIES (`hbsir`) |

Derived aggregate inequality indices, Stata 17 regression tables, logs, and publication figures are tracked directly in `output/` so every table and chart in the writing sample can be inspected without downloading raw rasters.
