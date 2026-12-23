* ==============================================================================
* National-Level Time-Series NTL-GDP Validation Regressions (1371-1402 SH, N=32)
* Uses Newey-West HAC standard errors (lag 2) for serial correlation.
* ==============================================================================
version 17.0
clear all
set more off
capture log close

global root "c:\Users\ars\Desktop\Econ\Thesis"
global mpan "$root\My_thesis\Data\Master_Panel"
global outd "$root\Presentation\Advisor_Update_Dec2026\output"

log using "$outd\stata_national_regressions.log", text replace

use "$mpan\National_Annual_NTL_GDP_1371_1402.dta", clear
tsset Year_SH

tempname mem
tempfile res_dta
postfile `mem' str28 model_id str12 sample_win str14 dep_label str14 ntl_label ///
    str18 spec int(N_obs) ///
    double(beta se_nw t_nw p_nw gamma se_gamma p_gamma r2 adj_r2) ///
    using "`res_dta'", replace

foreach dep in ln_va_basic ln_va_nonmining ln_gdp_mkt {
    local dlab = cond("`dep'"=="ln_va_basic", "Total_Basic", cond("`dep'"=="ln_va_nonmining", "NonMining", "Total_Market"))
    foreach ntl in ln_ntl_mask10km ln_ntl_unmasked {
        local nlab = cond("`ntl'"=="ln_ntl_mask10km", "Mask10km", "Unmasked")

        * 1. Full sample (1371-1402): Log-Log
        qui reg `dep' `ntl'
        local r2 = e(r2)
        local ar2 = e(r2_a)
        qui newey `dep' `ntl', lag(2)
        local b = _b[`ntl']
        local se = _se[`ntl']
        local t = `b'/`se'
        local p = 2*ttail(e(df_r), abs(`t'))
        post `mem' ("`dlab'_`nlab'_LogLog") ("1371-1402") ("`dlab'") ("`nlab'") ("Log-Log") (e(N)) (`b') (`se') (`t') (`p') (.) (.) (.) (`r2') (`ar2')

        * 2. Full sample (1371-1402): Log-Log + Linear Trend
        qui reg `dep' `ntl' t
        local r2 = e(r2)
        local ar2 = e(r2_a)
        qui newey `dep' `ntl' t, lag(2)
        local b = _b[`ntl']
        local se = _se[`ntl']
        local tstat = `b'/`se'
        local p = 2*ttail(e(df_r), abs(`tstat'))
        local g = _b[t]
        local seg = _se[t]
        local pg = 2*ttail(e(df_r), abs(`g'/`seg'))
        post `mem' ("`dlab'_`nlab'_Detrend") ("1371-1402") ("`dlab'") ("`nlab'") ("Log-Log+Trend") (e(N)) (`b') (`se') (`tstat') (`p') (`g') (`seg') (`pg') (`r2') (`ar2')

        * 3. Full sample (1371-1402): First Differences (Growth Rates)
        qui reg D.`dep' D.`ntl'
        local r2 = e(r2)
        local ar2 = e(r2_a)
        qui newey D.`dep' D.`ntl', lag(2)
        local b = _b[D.`ntl']
        local se = _se[D.`ntl']
        local tstat = `b'/`se'
        local p = 2*ttail(e(df_r), abs(`tstat'))
        post `mem' ("`dlab'_`nlab'_FirstDiff") ("1372-1402") ("`dlab'") ("`nlab'") ("First-Diff") (e(N)) (`b') (`se') (`tstat') (`p') (.) (.) (.) (`r2') (`ar2')

        * 4. Pre-provincial era (1371-1382, N=12): Log-Log
        qui reg `dep' `ntl' if Year_SH <= 1382
        local r2 = e(r2)
        local ar2 = e(r2_a)
        qui newey `dep' `ntl' if Year_SH <= 1382, lag(1)
        local b = _b[`ntl']
        local se = _se[`ntl']
        local tstat = `b'/`se'
        local p = 2*ttail(e(df_r), abs(`tstat'))
        post `mem' ("`dlab'_`nlab'_Pre1383") ("1371-1382") ("`dlab'") ("`nlab'") ("Log-Log") (e(N)) (`b') (`se') (`tstat') (`p') (.) (.) (.) (`r2') (`ar2')

        * 5. Provincial overlap era (1383-1402, N=20): Log-Log
        qui reg `dep' `ntl' if Year_SH >= 1383
        local r2 = e(r2)
        local ar2 = e(r2_a)
        qui newey `dep' `ntl' if Year_SH >= 1383, lag(2)
        local b = _b[`ntl']
        local se = _se[`ntl']
        local tstat = `b'/`se'
        local p = 2*ttail(e(df_r), abs(`tstat'))
        post `mem' ("`dlab'_`nlab'_Post1383") ("1383-1402") ("`dlab'") ("`nlab'") ("Log-Log") (e(N)) (`b') (`se') (`tstat') (`p') (.) (.) (.) (`r2') (`ar2')
    }
}

postclose `mem'
use "`res_dta'", clear
list model_id sample_win N_obs beta se_nw p_nw r2, sepby(dep_label) noobs
export delimited using "$outd\stata_national_regressions.csv", replace

log close
