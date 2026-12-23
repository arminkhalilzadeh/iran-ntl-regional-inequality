* ==============================================================================
* Carbon Step 4B: Spatial vs. Interpersonal Inequality (HIES Gini) Regressions (Stata 17)
* Thesis: Places and People — Spatial Inequality in Iran (1371-1403 SH / 1992-2024)
* Author: Armin Khalilzadeh (Sharif University of Technology)
*
* Input Dataset (in Carbon/Data/):
*   - Selected_Trends_vs_HIES_Master_1371_1403.dta (Stata-ready annual time-series, 1371-1403 SH)
*
* Econometric Design (Descriptive Co-Movement — NOT Causal):
*   For each spatial inequality series X_t and window:
*     (1) Level Regression with Newey-West HAC SEs (lag 2):
*           HIES_Gini_t = a + b_lvl * X_t + u_t
*     (2) Linearly Detrended Regression with Newey-West HAC SEs (lag 2):
*           HIES_Gini_t = a + b_det * X_t + c * t + u_t
*         (Separates genuine cyclical/regime co-movement from shared secular decline!)
*     (3) First-Difference Regression with Newey-West HAC SEs (lag 1):
*           D.HIES_Gini_t = a + b_fd * D.X_t + v_t
*   Plus Standardized Multivariate Horse-Race in the VIIRS Era (Urban vs. Provincial).
*
* Outputs:
*   - Carbon/Tables/Stata_Log_02_HIES_Comovement.log
*   - Carbon/Data/Stata_HIES_Comovement_Results.csv
*   - Carbon/Tables/Stata_Table2_HIES_Comovement.tex
* ==============================================================================
version 17.0
clear all
set more off
capture log close

global carbon "c:\Users\ars\Desktop\Econ\Thesis\Carbon"
global cdata  "$carbon\Data"
global ctab   "$carbon\Tables"
capture mkdir "$ctab"

log using "$ctab\Stata_Log_02_HIES_Comovement.log", text replace

use "$cdata\Selected_Trends_vs_HIES_Master_1371_1403.dta", clear
tsset Year_SH
gen double t_trend = Year_SH - 1371

tempname mem2
tempfile comov_res
postfile `mem2' str42 Series_Label str28 Var_Name str12 Window int N_yrs ///
    double(r_pearson b_lvl se_lvl_hac p_lvl b_det se_det_hac p_det r_det b_fd se_fd_hac p_fd r_fd) ///
    using "`comov_res'", replace

global mem2_global `mem2'

capture program drop run_comov_pair
program define run_comov_pair
    args lbl xvar y0 y1
    preserve
    keep if inrange(Year_SH, `y0', `y1') & !missing(HIES_Gini) & !missing(`xvar')
    tsset Year_SH
    local N = _N

    * Pearson correlation in levels
    quietly correlate HIES_Gini `xvar'
    local r_lvl = r(rho)

    * (1) Levels with Newey-West HAC (lag 2 for T>=15, lag 1 for shorter VIIRS series)
    local nwlag = cond(`N' >= 15, 2, 1)
    di as txt _n "--- [`lbl'] (`y0'-`y1', N=`N') ---"
    newey HIES_Gini `xvar', lag(`nwlag')
    local bl = _b[`xvar']
    local sel = _se[`xvar']
    local pl = 2 * ttail(e(df_r), abs(`bl'/`sel'))

    * (2) Linearly Detrended (controlling for time trend) with Newey-West HAC
    newey HIES_Gini `xvar' t_trend, lag(`nwlag')
    local bd = _b[`xvar']
    local sed = _se[`xvar']
    local pd = 2 * ttail(e(df_r), abs(`bd'/`sed'))

    * Partial correlation after linear detrending
    quietly reg HIES_Gini t_trend
    tempvar ry rx
    quietly predict double `ry', resid
    quietly reg `xvar' t_trend
    quietly predict double `rx', resid
    quietly correlate `ry' `rx'
    local r_det = r(rho)

    * (3) First Differences (D.HIES_Gini on D.xvar) with Newey-West HAC (lag 1)
    newey D.HIES_Gini D.`xvar', lag(1)
    local bf = _b[D.`xvar']
    local sef = _se[D.`xvar']
    local pf = 2 * ttail(e(df_r), abs(`bf'/`sef'))
    tempvar dy dx
    quietly gen double `dy' = D.HIES_Gini
    quietly gen double `dx' = D.`xvar'
    quietly correlate `dy' `dx'
    local r_fd = r(rho)

    restore

    post $mem2_global ("`lbl'") ("`xvar'") ("`y0'-`y1'") (`N') ///
        (`r_lvl') (`bl') (`sel') (`pl') (`bd') (`sed') (`pd') (`r_det') (`bf') (`sef') (`pf') (`r_fd')
end

* ==============================================================================
* BLOCK A: PROVINCIAL SPATIAL INEQUALITY vs. HIES GINI (MULTI-HORIZON WINDOWS)
* ==============================================================================
* 1. Observed/Spliced Real Non-Oil GDP Gini (Zero NTL modeling, 1383-1402)
run_comov_pair "Prov30 Observed Non-Oil GDP (83-02)"       Gini_Prov30_ObsSpliced_NO 1383 1402

* 2. Henderson Optimal Composite (Dataset B, w=0.820) across sub-windows
run_comov_pair "Prov30 Henderson Composite (Full 71-03)"   Gini_Prov30_HendOptW_NO   1371 1403
run_comov_pair "Prov30 Henderson Composite (Census 75-03)" Gini_Prov30_HendOptW_NO   1375 1403
run_comov_pair "Prov30 Henderson Composite (ObsEra 83-03)" Gini_Prov30_HendOptW_NO   1383 1403

* 3. Chain-Linked Observed + Lessmann Growth Extension across sub-windows
run_comov_pair "Prov30 Lessmann Chain-Ext (Full 71-03)"    Gini_Prov30_LessChain_NO  1371 1403
run_comov_pair "Prov30 Lessmann Chain-Ext (RegAcc 79-03)"  Gini_Prov30_LessChain_NO  1379 1403

* 4. Pure Lessmann Reconstructed Series (Dataset A Total-FE vs Exact Eq.1 CRS)
run_comov_pair "Prov30 Lessmann Pure Dataset A (71-03)"    Gini_Prov30_LessPure_NO   1371 1403
run_comov_pair "Prov30 Lessmann Pure Dataset A (75-03)"    Gini_Prov30_LessPure_NO   1375 1403
run_comov_pair "Prov30 Lessmann Exact Eq.1 CRS (71-03)"    Gini_Prov30_LessEq1_NO    1371 1403
run_comov_pair "Prov30 Henderson + Exact Eq.1 (71-03)"     Gini_Prov30_HendEq1_NO    1371 1403

* 5. 31-Province Exploratory Full Series & Pure Combined NTL
run_comov_pair "Prov31 Lessmann Pure 31-Prov (71-03)"      Gini_Prov31_LessPure_NO   1371 1403
run_comov_pair "Prov30 Pure Combined NTL 10km (71-03)"     Gini_Prov30_PureNTL_10km  1371 1403

* ==============================================================================
* BLOCK B: MODERN VIIRS ERA (1392-1403 / 2013-2024 CLEAN & 1391-1403 FULL)
*          URBAN SATELLITE-DEFINED CITIES & 31-PROVINCE SERIES vs. HIES GINI
* ==============================================================================
run_comov_pair "Urban Fixed-2018 T5 (10km Static, 92-03)"  Gini_Urb_FixT5_10km       1392 1403
run_comov_pair "Urban Fixed-2018 T5 (10km Static, 91-03)"  Gini_Urb_FixT5_10km       1391 1403
run_comov_pair "Urban Fixed-2018 T5 (10km Dynamic, 92-03)" Gini_Urb_FixT5_10kmDyn    1392 1403
run_comov_pair "Urban Fixed-2018 T3 (10km Static, 92-03)"  Gini_Urb_FixT3_10km       1392 1403
run_comov_pair "Urban Dynamic T5 (10km Static, 92-03)"     Gini_Urb_DynT5_10km       1392 1403
run_comov_pair "Urban Unmasked T5 [Placebo/Flares] (92-03)"Gini_Urb_FixT5_Unmask     1392 1403
run_comov_pair "Prov31 VIIRS+GDP Chain Forecast (92-03)"   Gini_Prov31_VIIRSChain_NO 1392 1403
run_comov_pair "Prov31 Official Non-Oil GDP (91-02)"       Gini_Prov31_ObsOff_NO     1391 1402
run_comov_pair "Prov31 Pure VIIRS NTL 10km (92-03)"        Gini_Prov31_PureVIIRS_10km 1392 1403

* ==============================================================================
* BLOCK C: GENERALIZED ENTROPY GE(alpha) ROBUSTNESS (THEIL GE(1), MLD GE(0), GE(-1))
* ==============================================================================
run_comov_pair "Prov30 Henderson Composite Theil GE(1)"    Theil_Prov30_HendOptW_NO  1371 1403
run_comov_pair "Prov30 Henderson Composite MLD GE(0)"      MLD_Prov30_HendOptW_NO    1371 1403
run_comov_pair "Urban Fixed T5 (10km) Theil GE(1) (92-03)" Theil_Urb_FixT5_10km      1392 1403
run_comov_pair "Urban Fixed T5 (10km) MLD GE(0) (92-03)"   MLD_Urb_FixT5_10km        1392 1403
run_comov_pair "Urban Fixed T5 (10km) GE(-1) (92-03)"      GEm1_Urb_FixT5_10km       1392 1403

* ==============================================================================
* BLOCK D: MULTIVARIATE HORSE-RACE IN VIIRS ERA (1392-1403): URBAN vs. 31-PROVINCE
* ==============================================================================
preserve
keep if inrange(Year_SH, 1392, 1403)
tsset Year_SH
foreach v in HIES_Gini Gini_Urb_FixT5_10km Gini_Prov31_VIIRSChain_NO {
    quietly summarize `v'
    gen double z_`v' = (`v' - r(mean)) / r(sd)
}
di _n "=== MULTIVARIATE STANDARDIZED HORSE-RACE (1392-1403 SH, Newey-West lag 1) ==="
newey z_HIES_Gini z_Gini_Urb_FixT5_10km z_Gini_Prov31_VIIRSChain_NO, lag(1)
newey z_HIES_Gini z_Gini_Urb_FixT5_10km z_Gini_Prov31_VIIRSChain_NO t_trend, lag(1)
restore

postclose `mem2'

* Export all Stata co-movement regression results to CSV and LaTeX
use "`comov_res'", clear
list Series_Label Window N_yrs r_pearson b_lvl p_lvl r_det b_det p_det r_fd, clean noobs
export delimited using "$cdata\Stata_HIES_Comovement_Results.csv", replace

file open tex2 using "$ctab\Stata_Table2_HIES_Comovement.tex", write replace
file write tex2 "\begin{table}[htbp]\centering" _n
file write tex2 "\caption{Stata 17 Time-Series Co-Movement Regressions: Spatial Inequality vs.\ National HIES Individual Gini}" _n
file write tex2 "\label{tab:stata_comov}" _n
file write tex2 "\resizebox{\textwidth}{!}{%" _n
file write tex2 "\begin{tabular}{llccccccccc}" _n
file write tex2 "\toprule" _n
file write tex2 "Spatial Inequality Series & Window & \$T\$ & \$r_{\text{lvl}}\$ & \$\hat{b}_{\text{lvl}}\$ & (HAC SE) & \$r_{\text{det}}\$ & \$\hat{b}_{\text{det}}\$ & (HAC SE) & \$r_{\Delta}\$ & \$\hat{b}_{\Delta}\$ \\" _n
file write tex2 "\midrule" _n
local nr = _N
forvalues i = 1/`nr' {
    local sl = Series_Label[`i']
    local sl_c : subinstr local sl "_" "\_", all
    local wn = Window[`i']
    local nn = N_yrs[`i']
    local rl : display %6.3f r_pearson[`i']
    local bl : display %6.3f b_lvl[`i']
    local sel : display %6.3f se_lvl_hac[`i']
    local rd : display %6.3f r_det[`i']
    local bd : display %6.3f b_det[`i']
    local sed : display %6.3f se_det_hac[`i']
    local rf : display %6.3f r_fd[`i']
    local bf : display %6.3f b_fd[`i']
    file write tex2 "`sl_c' & `wn' & `nn' & `rl' & `bl' & (`sel') & `rd' & `bd' & (`sed') & `rf' & `bf' \\" _n
}
file write tex2 "\bottomrule" _n
file write tex2 "\end{tabular}%" _n
file write tex2 "}" _n
file write tex2 "\end{table}" _n
file close tex2

log close
exit, clear
