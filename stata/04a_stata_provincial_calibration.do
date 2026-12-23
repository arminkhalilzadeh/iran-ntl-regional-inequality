* ==============================================================================
* Carbon Step 4A: Provincial NTL-GDP Calibration & Out-of-Sample Validation (Stata 17)
* Thesis: Places and People — Spatial Inequality in Iran (1371-1403 SH / 1992-2024)
* Author: Armin Khalilzadeh (Sharif University of Technology)
*
* Input Datasets (in Carbon/Data/):
*   - Provincial_Panel_30provs_1371_1403.dta (Primary 30 stable units, Tehran+Alborz merged)
*   - Provincial_Panel_31provs_1371_1403.dta (31 provinces, Tehran & Alborz separate)
*
* Outputs (in Carbon/Tables/ and Carbon/Data/):
*   - Stata_Log_01_Provincial_Calibration.log
*   - Stata_Calibration_Results.csv
*   - Stata_Table1_Provincial_Calibration.tex
* ==============================================================================
version 17.0
clear all
set more off
capture log close

global carbon "c:\Users\ars\Desktop\Econ\Thesis\Carbon"
global cdata  "$carbon\Data"
global ctab   "$carbon\Tables"
capture mkdir "$ctab"

log using "$ctab\Stata_Log_01_Provincial_Calibration.log", text replace

* Prepare postfile to export exact Stata regression estimates cleanly to CSV
tempname memhold
tempfile cal_res
postfile `memhold' str36 Spec str14 Geography str12 Window int(N_obs N_prov) ///
    double(beta se_beta p_beta gamma se_gamma r2 r2_within ho1402_rmse) using "`cal_res'", replace

* ==============================================================================
* PART 1: 30-PROVINCE PRIMARY PANEL CALIBRATIONS (1383-1401, 1383-1402, 1391-1402)
* ==============================================================================
use "$cdata\Provincial_Panel_30provs_1371_1403.dta", clear
encode Province, gen(prov_id)
xtset prov_id Year_SH

gen double ln_gdp_no     = ln(G_Spl_NonOil_1400)
gen double ln_gdp_tot    = ln(G_Spl_Total_1400)
gen double ln_off_no     = ln(G_Off_NonOil_1400)
gen double ln_gdppc_no   = ln(G_Spl_NonOil_1400 / Population)
gen double ln_ntl_10     = ln(NTL_mask10km)
gen double ln_ntl_10d    = ln(NTL_mask10km_dyn)
gen double ln_ntl_5      = ln(NTL_mask5km)
gen double ln_ntl_raw    = ln(NTL_unmasked)
gen double ln_viirs_10   = ln(VIIRS_mask10km)
gen double ln_topcod     = ln(TopCoded_Pixels + 1)
gen double ln_lowcod     = ln(LowCoded_Pixels + 1)
gen double trend83       = Year_SH - 1383
gen double trend91       = Year_SH - 1391
gen byte   flare_prov    = inlist(Province, "Bushehr", "Khuzestan", "Ilam", "Kohgiluyeh & Boyerahmad")

* Helper program to run xtreg,fe cluster(prov_id), compute Holdout 1402 RMSE, and post results
capture program drop run_cal_spec
program define run_cal_spec
    args spec_name geo_lbl win_lbl depvar ntlvar trvar cond check_ho is_pc
    xtreg `depvar' `ntlvar' `trvar' if `cond', fe vce(cluster prov_id)
    local N = e(N)
    local G = e(N_g)
    local b = _b[`ntlvar']
    local seb = _se[`ntlvar']
    local tb = `b' / `seb'
    local pb = 2 * ttail(e(df_r), abs(`tb'))
    local g = _b[`trvar']
    local seg = _se[`trvar']
    local r2w = e(r2_w)
    local r2o = e(r2_o)

    local ho_rmse = .
    if `check_ho' == 1 {
        quietly areg `depvar' `ntlvar' `trvar' if `cond', absorb(prov_id)
        tempvar xb_lin d_sample d_prov xbd_full err sq
        quietly predict double `xb_lin', xb
        quietly predict double `d_sample' if e(sample), d
        quietly bysort prov_id: egen double `d_prov' = mean(`d_sample')
        quietly gen double `xbd_full' = `xb_lin' + `d_prov'
        if `is_pc' == 1 {
            quietly gen double `err' = (`xbd_full' + ln(Population)) - ln(G_Off_NonOil_1400) if Year_SH == 1402
        }
        else if "`depvar'" == "ln_gdp_tot" {
            quietly gen double `err' = `xbd_full' - ln(G_Off_Total_1400) if Year_SH == 1402
        }
        else {
            quietly gen double `err' = `xbd_full' - ln(G_Off_NonOil_1400) if Year_SH == 1402
        }
        quietly gen double `sq' = `err'^2
        quietly summarize `sq' if Year_SH == 1402
        local ho_rmse = sqrt(r(mean))
        di as txt "  -> Holdout 1402 LogRMSE [`spec_name'] = " as res %7.4f `ho_rmse'
    }
    post $mem_global ("`spec_name'") ("`geo_lbl'") ("`win_lbl'") (`N') (`G') ///
        (`b') (`seb') (`pb') (`g') (`seg') (`r2o') (`r2w') (`ho_rmse')
end

global mem_global `memhold'

di "=== (1) 30-Prov Primary Total-Level FE: Non-Oil + 10km NTL (1383-1401) ==="
run_cal_spec "30P_TotalFE_NO_83_01" "30_Provinces" "1383-1401" ln_gdp_no ln_ntl_10 trend83 "inrange(Year_SH,1383,1401)" 1 0

di "=== (2) 30-Prov Full-Window Total-Level FE: Non-Oil + 10km NTL (1383-1402) ==="
run_cal_spec "30P_TotalFE_NO_83_02" "30_Provinces" "1383-1402" ln_gdp_no ln_ntl_10 trend83 "inrange(Year_SH,1383,1402)" 0 0

di "=== (3) 30-Prov Lessmann Exact Eq.1 (ln GDPpc on ln NTL_mean, zero shared denom, 1383-1401) ==="
run_cal_spec "30P_LessEq1_NO_83_01" "30_Provinces" "1383-1401" ln_gdppc_no ln_ntl_10 trend83 "inrange(Year_SH,1383,1401)" 1 1

di "=== (4) 30-Prov Pure VIIRS Official Era: Non-Oil + VIIRS 10km (1391-1401) ==="
run_cal_spec "30P_VIIRS_NO_91_01" "30_Provinces" "1391-1401" ln_off_no ln_viirs_10 trend91 "inrange(Year_SH,1391,1401)" 1 0

di "=== (5) 30-Prov Pure VIIRS Full Overlap: Non-Oil + VIIRS 10km (1391-1402) ==="
run_cal_spec "30P_VIIRS_NO_91_02" "30_Provinces" "1391-1402" ln_off_no ln_viirs_10 trend91 "inrange(Year_SH,1391,1402)" 0 0

di "=== (6) 30-Prov Dynamic 10km Mask: Non-Oil (1383-1401) ==="
run_cal_spec "30P_Dyn10km_NO_83_01" "30_Provinces" "1383-1401" ln_gdp_no ln_ntl_10d trend83 "inrange(Year_SH,1383,1401)" 1 0

di "=== (7) 30-Prov Unmasked NTL: Non-Oil (1383-1401) ==="
run_cal_spec "30P_Unmask_NO_83_01" "30_Provinces" "1383-1401" ln_gdp_no ln_ntl_raw trend83 "inrange(Year_SH,1383,1401)" 1 0

di "=== (8) 30-Prov Excl. 4 Flare Provinces: Non-Oil (1383-1401) ==="
run_cal_spec "30P_NoFlare_NO_83_01" "30_Provinces" "1383-1401" ln_gdp_no ln_ntl_10 trend83 "inrange(Year_SH,1383,1401) & flare_prov==0" 0 0

di "=== (9) 30-Prov Total GDP Robustness: Total GDP + 10km NTL (1383-1401) ==="
run_cal_spec "30P_TotalFE_Tot_83_01" "30_Provinces" "1383-1401" ln_gdp_tot ln_ntl_10 trend83 "inrange(Year_SH,1383,1401)" 1 0

* Lessmann & Seidel (2017, Eq.1) Top-Coded & Low-Coded Pixel Controls Diagnostic
di "=== (10) 30-Prov Lessmann Censoring Controls (+ ln TopCod + ln LowCod, 1383-1401) ==="
xtreg ln_gdp_no ln_ntl_10 trend83 ln_topcod ln_lowcod if inrange(Year_SH,1383,1401), fe vce(cluster prov_id)
quietly areg ln_gdp_no ln_ntl_10 trend83 ln_topcod ln_lowcod if inrange(Year_SH,1383,1401), absorb(prov_id)
predict double xb_cens_lin, xb
predict double d_cens_s if e(sample), d
bysort prov_id: egen double d_cens_p = mean(d_cens_s)
gen double sq_cens = ((xb_cens_lin + d_cens_p) - ln_gdp_no)^2 if Year_SH == 1402
quietly summarize sq_cens if Year_SH == 1402
local ho_cens = sqrt(r(mean))
xtreg ln_gdp_no ln_ntl_10 trend83 ln_topcod ln_lowcod if inrange(Year_SH,1383,1401), fe vce(cluster prov_id)
post `memhold' ("30P_LessCens_NO_83_01") ("30_Provinces") ("1383-1401") (e(N)) (e(N_g)) ///
    (_b[ln_ntl_10]) (_se[ln_ntl_10]) (2*ttail(e(df_r), abs(_b[ln_ntl_10]/_se[ln_ntl_10]))) ///
    (_b[trend83]) (_se[trend83]) (e(r2_o)) (e(r2_w)) (`ho_cens')

* Mid-Sample Out-of-Sample Backcast Check (Train 1395-1401 -> Predict 1390-1394)
quietly areg ln_gdp_no ln_ntl_10 trend83 if inrange(Year_SH, 1395, 1401), absorb(prov_id)
predict double xb_bc_lin, xb
predict double d_bc_s if e(sample), d
bysort prov_id: egen double d_bc_p = mean(d_bc_s)
gen double sq_bc = ((xb_bc_lin + d_bc_p) - ln_gdp_no)^2 if inrange(Year_SH, 1390, 1394)
quietly summarize sq_bc if inrange(Year_SH, 1390, 1394)
di "Mid-Sample Backcast 1390-1394 LogRMSE (30-Prov Non-Oil 10km) = " %7.4f sqrt(r(mean))

* ==============================================================================
* PART 2: 31-PROVINCE MODERN & UNBALANCED CALIBRATIONS (TEHRAN & ALBORZ SEPARATE)
* ==============================================================================
use "$cdata\Provincial_Panel_31provs_1371_1403.dta", clear
encode Province, gen(prov_id)
xtset prov_id Year_SH

gen double ln_obsu_no  = ln(G_ObsU_NonOil_1400)
gen double ln_off_no   = ln(G_Off_NonOil_1400)
gen double ln_off_tot  = ln(G_Off_Total_1400)
gen double ln_ntl_10   = ln(NTL_mask10km)
gen double ln_viirs_10 = ln(VIIRS_mask10km)
gen double trend83     = Year_SH - 1383
gen double trend91     = Year_SH - 1391

di "=== (11) 31-Prov Pure VIIRS Official Era: Non-Oil + VIIRS 10km (1391-1401) ==="
run_cal_spec "31P_VIIRS_NO_91_01" "31_Provinces" "1391-1401" ln_off_no ln_viirs_10 trend91 "inrange(Year_SH,1391,1401)" 1 0

di "=== (12) 31-Prov Pure VIIRS Full Overlap: Non-Oil + VIIRS 10km (1391-1402) ==="
run_cal_spec "31P_VIIRS_NO_91_02" "31_Provinces" "1391-1402" ln_off_no ln_viirs_10 trend91 "inrange(Year_SH,1391,1402)" 0 0

di "=== (13) 31-Prov Unbalanced Combined NTL: Non-Oil + 10km NTL (1383-1401) ==="
run_cal_spec "31P_UnbalComb_NO_83_01" "31_Provinces" "1383-1401" ln_obsu_no ln_ntl_10 trend83 "inrange(Year_SH,1383,1401)" 1 0

di "=== (14) 31-Prov Pure VIIRS Total GDP: Total + VIIRS 10km (1391-1401) ==="
xtreg ln_off_tot ln_viirs_10 trend91 if inrange(Year_SH,1391,1401), fe vce(cluster prov_id)
quietly areg ln_off_tot ln_viirs_10 trend91 if inrange(Year_SH,1391,1401), absorb(prov_id)
predict double xb_t31_lin, xb
predict double d_t31_s if e(sample), d
bysort prov_id: egen double d_t31_p = mean(d_t31_s)
gen double sq_t31 = ((xb_t31_lin + d_t31_p) - ln_off_tot)^2 if Year_SH == 1402
quietly summarize sq_t31 if Year_SH == 1402
local ho_t31 = sqrt(r(mean))
xtreg ln_off_tot ln_viirs_10 trend91 if inrange(Year_SH,1391,1401), fe vce(cluster prov_id)
post `memhold' ("31P_VIIRS_Tot_91_01") ("31_Provinces") ("1391-1401") (e(N)) (e(N_g)) ///
    (_b[ln_viirs_10]) (_se[ln_viirs_10]) (2*ttail(e(df_r), abs(_b[ln_viirs_10]/_se[ln_viirs_10]))) ///
    (_b[trend91]) (_se[trend91]) (e(r2_o)) (e(r2_w)) (`ho_t31')

postclose `memhold'

* Export Stata calibration summary to CSV and LaTeX
use "`cal_res'", clear
list, clean noobs
export delimited using "$cdata\Stata_Calibration_Results.csv", replace

file open texf using "$ctab\Stata_Table1_Provincial_Calibration.tex", write replace
file write texf "\begin{table}[htbp]\centering" _n
file write texf "\caption{Stata 17 Provincial NTL--GDP Calibration Regressions and 1402 SH Holdout Forecast Accuracy}" _n
file write texf "\label{tab:stata_cal}" _n
file write texf "\resizebox{\textwidth}{!}{%" _n
file write texf "\begin{tabular}{lllccccccc}" _n
file write texf "\toprule" _n
file write texf "Specification & Geography & Window & \$N\$ & \$\hat{\beta}_{\ln\text{NTL}}\$ & (Cluster SE) & \$p\$-val & \$\hat{\gamma}_t\$ & Within \$R^2\$ & 1402 HO RMSE \\" _n
file write texf "\midrule" _n
local nrows = _N
forvalues i = 1/`nrows' {
    local sp = Spec[`i']
    local sp_clean : subinstr local sp "_" "\_", all
    local ge = Geography[`i']
    local ge_clean : subinstr local ge "_" "\_", all
    local wn = Window[`i']
    local nn = N_obs[`i']
    local bb : display %6.3f beta[`i']
    local sb : display %6.3f se_beta[`i']
    local pb : display %5.3f p_beta[`i']
    local gg : display %7.4f gamma[`i']
    local rw : display %5.3f r2_within[`i']
    if missing(ho1402_rmse[`i']) {
        local ho "--"
    }
    else {
        local ho : display %6.4f ho1402_rmse[`i']
    }
    file write texf "`sp_clean' & `ge_clean' & `wn' & `nn' & `bb' & (`sb') & `pb' & `gg' & `rw' & `ho' \\" _n
}
file write texf "\bottomrule" _n
file write texf "\end{tabular}%" _n
file write texf "}" _n
file write texf "\end{table}" _n
file close texf

log close
exit, clear
