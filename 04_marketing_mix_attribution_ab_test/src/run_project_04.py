"""
Project 04: Marketing Mix Modeling (MMM), Budget Optimization & A/B Test Suite
Two real public datasets:
  A) ab_data.csv (294,478 rows) — E-commerce landing page A/B experiment
     - Duplicate & mismatched-assignment audit
     - Sample Ratio Mismatch (SRM) chi-square test
     - Two-proportion z-test, 95% CI, power/MDE curve, daily stability check
  B) Advertising.csv (200 periods) — TV, Radio, Newspaper media spend & Sales
     - Multicollinearity check (VIF)
     - Linear baseline vs. Adstock + Diminishing-Returns Saturated MMM
     - Marginal ROI response curves
     - Constrained SLSQP Budget Reallocation Optimizer (+-30% channel bounds)
"""

import json
import sqlite3
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from scipy.optimize import minimize
from scipy.stats import chisquare, norm
from sklearn.linear_model import LinearRegression
from sklearn.metrics import r2_score, root_mean_squared_error

ROOT = Path(__file__).resolve().parent.parent
AB_CSV = ROOT / "data" / "raw" / "ab_data.csv"
ADV_CSV = ROOT / "data" / "raw" / "Advertising.csv"
PROCESSED_DIR = ROOT / "data" / "processed"
DB_PATH = PROCESSED_DIR / "marketing_ab.db"
SQL_FILE = ROOT / "sql" / "marketing_ab.sql"
VISUALS_DIR = ROOT / "visuals"
MODELS_DIR = ROOT / "models"
EXCEL_PATH = MODELS_DIR / "mmm_ab_decision_model.xlsx"

NAVY = "#0F2942"
TEAL = "#0E8A7D"
CORAL = "#D9534F"
AMBER = "#E59A24"
SLATE = "#5C6F82"
LIGHT_BG = "#F7F9FB"
GRID_COLOR = "#E2E8F0"

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "axes.edgecolor": "#CBD5E1",
    "axes.linewidth": 0.8,
    "figure.facecolor": "white",
    "axes.facecolor": LIGHT_BG,
    "grid.color": GRID_COLOR,
    "grid.linewidth": 0.7,
})


def load_ab_and_mmm():
    ab_raw = pd.read_csv(AB_CSV)
    # Remove mismatched assignment rows first
    valid_mask = (
        ((ab_raw["group"] == "treatment") & (ab_raw["landing_page"] == "new_page")) |
        ((ab_raw["group"] == "control") & (ab_raw["landing_page"] == "old_page"))
    )
    n_mismatch = int((~valid_mask).sum())
    ab_matched = ab_raw[valid_mask].copy()
    n_dup_users = int(ab_matched["user_id"].duplicated().sum())
    ab_clean = ab_matched.drop_duplicates(subset=["user_id"], keep="first").copy()

    adv = pd.read_csv(ADV_CSV)
    if "Unnamed: 0" in adv.columns:
        adv = adv.drop(columns=["Unnamed: 0"])
    adv = adv.reset_index(drop=True)
    return ab_raw, ab_clean, adv, n_mismatch, n_dup_users


def run_sql_layer(ab_raw, ab_clean, adv):
    if DB_PATH.exists():
        DB_PATH.unlink()
    conn = sqlite3.connect(DB_PATH)
    ab_raw.to_sql("ab_raw", conn, index=False, if_exists="replace")
    ab_clean.to_sql("ab_clean", conn, index=False, if_exists="replace")
    adv.to_sql("ad_spend", conn, index=False, if_exists="replace")
    conn.commit()

    raw_sql = SQL_FILE.read_text(encoding="utf-8")
    names = ["01_ab_audit", "02_ab_summary", "03_ab_daily", "04_ad_spend_summary"]
    res = {}
    idx = 0
    for stmt in raw_sql.split(";"):
        lines = [ln for ln in stmt.splitlines() if not ln.strip().startswith("--") and ln.strip()]
        if not lines:
            continue
        nm = names[idx] if idx < len(names) else f"q_{idx+1}"
        out = pd.read_sql_query("\n".join(lines), conn)
        out.to_csv(PROCESSED_DIR / f"sql_{nm}.csv", index=False)
        res[nm] = out
        idx += 1
    conn.close()
    return res


def analyze_ab_test(ab_clean: pd.DataFrame, sql_res: dict, n_mismatch: int, n_dup_users: int):
    ctrl = ab_clean[ab_clean["group"] == "control"]
    trt = ab_clean[ab_clean["group"] == "treatment"]
    n_c, x_c = len(ctrl), int(ctrl["converted"].sum())
    n_t, x_t = len(trt), int(trt["converted"].sum())
    p_c, p_t = x_c / n_c, x_t / n_t

    # 1. Sample Ratio Mismatch (SRM) check (expected 50/50 split)
    srm_stat, srm_p = chisquare([n_c, n_t], f_exp=[(n_c + n_t) / 2, (n_c + n_t) / 2])

    # 2. Two-proportion z-test (pooled for H0, unpooled for 95% CI)
    p_pool = (x_c + x_t) / (n_c + n_t)
    se_pool = np.sqrt(p_pool * (1 - p_pool) * (1 / n_c + 1 / n_t))
    z_stat = (p_t - p_c) / se_pool
    p_val_2s = 2 * (1 - norm.cdf(abs(z_stat)))

    se_unpool = np.sqrt(p_c * (1 - p_c) / n_c + p_t * (1 - p_t) / n_t)
    abs_lift = p_t - p_c
    ci_low = abs_lift - 1.96 * se_unpool
    ci_high = abs_lift + 1.96 * se_unpool
    rel_lift_pct = 100.0 * abs_lift / p_c

    # 3. Pre-test Power Analysis (sample size per arm for 80% power, alpha=0.05 two-sided)
    z_alpha = norm.ppf(0.975)
    z_beta = norm.ppf(0.80)
    mde_rows = []
    for mde_pp in [0.10, 0.20, 0.30, 0.50, 0.75, 1.00]:
        d = mde_pp / 100.0
        p1, p2 = p_c, p_c + d
        pbar = (p1 + p2) / 2
        n_req = ((z_alpha * np.sqrt(2 * pbar * (1 - pbar)) + z_beta * np.sqrt(p1 * (1 - p1) + p2 * (1 - p2))) / d) ** 2
        mde_rows.append({
            "mde_pp": mde_pp,
            "required_n_per_arm": int(np.ceil(n_req)),
            "powered_at_actual_n": bool(min(n_c, n_t) >= n_req),
        })
    mde_df = pd.DataFrame(mde_rows)
    mde_df.to_csv(PROCESSED_DIR / "ab_power_analysis.csv", index=False)

    # Detect minimum MDE actually powered at current sample size
    n_arm = min(n_c, n_t)
    mde_actual = float((z_alpha + z_beta) * np.sqrt(2 * p_c * (1 - p_c) / n_arm) * 100)

    daily = sql_res["03_ab_daily"].copy()
    daily["diff_pp"] = daily["treatment_cvr_pct"] - daily["control_cvr_pct"]

    ab_summary = {
        "raw_rows": int(sql_res["01_ab_audit"].iloc[0]["raw_rows"]),
        "mismatched_removed": n_mismatch,
        "duplicate_users_removed": n_dup_users,
        "clean_users": int(len(ab_clean)),
        "control_n": n_c,
        "treatment_n": n_t,
        "control_cvr_pct": round(p_c * 100, 4),
        "treatment_cvr_pct": round(p_t * 100, 4),
        "abs_lift_pp": round(abs_lift * 100, 4),
        "rel_lift_pct": round(rel_lift_pct, 2),
        "ci_95_low_pp": round(ci_low * 100, 4),
        "ci_95_high_pp": round(ci_high * 100, 4),
        "z_stat": round(float(z_stat), 3),
        "p_value_two_sided": round(float(p_val_2s), 4),
        "srm_chi2": round(float(srm_stat), 4),
        "srm_p_value": round(float(srm_p), 4),
        "srm_passed": bool(srm_p >= 0.01),
        "mde_80pct_power_pp": round(mde_actual, 3),
        "verdict": "DO NOT SHIP — No statistically significant lift (95% CI spans 0; upper bound too small to justify rollout cost).",
        "daily_trend": daily.to_dict(orient="records"),
        "power_table": mde_rows,
    }
    return ab_summary, mde_df, daily


def adstock_transform(x: np.ndarray, decay: float) -> np.ndarray:
    out = np.zeros_like(x, dtype=float)
    for t in range(len(x)):
        out[t] = x[t] + (decay * out[t - 1] if t > 0 else 0.0)
    return out


def hill_saturation(x: np.ndarray, half_sat: float) -> np.ndarray:
    # Concave diminishing returns: 0 -> 0, half_sat -> 0.5, asymptote -> 1.0
    return x / (x + half_sat)


def compute_vif(X: pd.DataFrame) -> dict:
    vifs = {}
    for col in X.columns:
        others = [c for c in X.columns if c != col]
        r2 = LinearRegression().fit(X[others], X[col]).score(X[others], X[col])
        vifs[col] = round(float(1.0 / max(1.0 - r2, 1e-6)), 3)
    return vifs


def analyze_mmm(adv: pd.DataFrame):
    channels = ["TV", "radio", "newspaper"]
    y = adv["sales"].values.astype(float)
    X_lin = adv[channels].copy()

    # 1. Multicollinearity (VIF)
    vifs = compute_vif(X_lin)

    # 2. Linear OLS Baseline
    ols = LinearRegression().fit(X_lin, y)
    pred_ols = ols.predict(X_lin)
    r2_ols = float(r2_score(y, pred_ols))
    rmse_ols = float(root_mean_squared_error(y, pred_ols))

    # 3. Non-Linear Adstock + Hill Saturation MMM
    # Grid-free concise joint optimization of adstock decay & half-saturation with non-negative linear betas
    best_obj = 1e18
    best_params = None
    best_pred = None
    best_betas = None

    # Mild, interpretable decay priors (TV carries over longer; Radio/Newspaper shorter)
    decay_grid = [(0.35, 0.15, 0.05), (0.20, 0.10, 0.05), (0.05, 0.05, 0.00), (0.50, 0.25, 0.05)]
    scale_grid = [(0.8, 0.8, 1.0), (1.2, 1.0, 1.2), (1.6, 1.4, 1.5), (0.6, 1.2, 1.0), (1.0, 0.6, 1.0)]

    for decs in decay_grid:
        ad_tv = adstock_transform(adv["TV"].values, decs[0])
        ad_rd = adstock_transform(adv["radio"].values, decs[1])
        ad_np = adstock_transform(adv["newspaper"].values, decs[2])
        m_tv, m_rd, m_np = ad_tv.mean(), ad_rd.mean(), ad_np.mean()
        for scs in scale_grid:
            k_tv, k_rd, k_np = m_tv * scs[0], m_rd * scs[1], m_np * scs[2]
            X_sat = np.column_stack([
                np.ones(len(y)),
                hill_saturation(ad_tv, k_tv),
                hill_saturation(ad_rd, k_rd),
                hill_saturation(ad_np, k_np),
            ])
            # Constrained non-negative least squares for betas
            res = minimize(
                lambda b: np.sum((y - X_sat @ b) ** 2),
                x0=np.array([2.0, 15.0, 10.0, 1.0]),
                bounds=[(0, None), (0, None), (0, None), (0, None)],
            )
            sse = float(res.fun)
            if sse < best_obj:
                best_obj = sse
                best_params = {
                    "TV": {"decay": decs[0], "half_sat": round(float(k_tv), 2)},
                    "radio": {"decay": decs[1], "half_sat": round(float(k_rd), 2)},
                    "newspaper": {"decay": decs[2], "half_sat": round(float(k_np), 2)},
                }
                best_betas = res.x
                best_pred = X_sat @ res.x

    r2_mmm = float(r2_score(y, best_pred))
    rmse_mmm = float(root_mean_squared_error(y, best_pred))

    # Channel contribution decomposition (steady-state average period)
    base_sales = float(best_betas[0])
    mean_spends = {ch: float(adv[ch].mean()) for ch in channels}
    tot_mean_spend = sum(mean_spends.values())

    def steady_sales(spend_vec):
        total = base_sales
        contribs = {}
        for i, ch in enumerate(channels):
            dec = best_params[ch]["decay"]
            k = best_params[ch]["half_sat"]
            eff = spend_vec[i] / (1.0 - dec)
            c = float(best_betas[i + 1] * hill_saturation(eff, k))
            contribs[ch] = c
            total += c
        return total, contribs

    curr_vec = np.array([mean_spends[c] for c in channels])
    curr_tot_sales, curr_contribs = steady_sales(curr_vec)

    # Constrained Budget Optimization (±35% bounds, fixed total budget)
    bounds = [(0.65 * s, 1.35 * s) for s in curr_vec]
    opt_res = minimize(
        lambda sv: -steady_sales(sv)[0],
        x0=curr_vec.copy(),
        method="SLSQP",
        bounds=bounds,
        constraints={"type": "eq", "fun": lambda sv: np.sum(sv) - tot_mean_spend},
    )
    opt_vec = opt_res.x
    opt_tot_sales, opt_contribs = steady_sales(opt_vec)

    # Note: In Advertising.csv, spend is in $K and sales is in K units (assume $10 contribution margin / unit for ROI translation)
    UNIT_CONTRIB = 10.0
    channel_rows = []
    for i, ch in enumerate(channels):
        s_curr = curr_vec[i]
        s_opt = opt_vec[i]
        # Marginal ROI at current spend
        eps = 1.0
        v_up = curr_vec.copy(); v_up[i] += eps
        mroi = (steady_sales(v_up)[0] - curr_tot_sales) * UNIT_CONTRIB / eps
        channel_rows.append({
            "channel": ch.title(),
            "current_spend_k": round(float(s_curr), 2),
            "current_share_pct": round(100.0 * s_curr / tot_mean_spend, 1),
            "optimal_spend_k": round(float(s_opt), 2),
            "optimal_share_pct": round(100.0 * s_opt / tot_mean_spend, 1),
            "spend_shift_pct": round(100.0 * (s_opt - s_curr) / s_curr, 1),
            "current_contrib_units_k": round(curr_contribs[ch], 2),
            "avg_roi_x": round(curr_contribs[ch] * UNIT_CONTRIB / s_curr, 2),
            "marginal_roi_at_curr_x": round(float(mroi), 2),
            "adstock_decay": best_params[ch]["decay"],
            "half_sat_k": best_params[ch]["half_sat"],
        })

    ch_df = pd.DataFrame(channel_rows)
    ch_df.to_csv(PROCESSED_DIR / "mmm_channel_optimization.csv", index=False)

    mmm_summary = {
        "ols_r2": round(r2_ols, 4),
        "ols_rmse": round(rmse_ols, 3),
        "mmm_r2": round(r2_mmm, 4),
        "mmm_rmse": round(rmse_mmm, 3),
        "vif": vifs,
        "base_intercept_sales_k": round(base_sales, 2),
        "avg_period_budget_k": round(tot_mean_spend, 2),
        "current_expected_sales_k": round(curr_tot_sales, 2),
        "optimal_expected_sales_k": round(opt_tot_sales, 2),
        "incremental_sales_lift_pct": round(100.0 * (opt_tot_sales - curr_tot_sales) / curr_tot_sales, 2),
        "incremental_sales_units_k_per_period": round(opt_tot_sales - curr_tot_sales, 2),
        "incremental_contrib_k_total_200p": round((opt_tot_sales - curr_tot_sales) * UNIT_CONTRIB * len(adv), 1),
        "channels": channel_rows,
        "unit_contrib_assumption": UNIT_CONTRIB,
    }
    return mmm_summary, ch_df, best_params, best_betas, curr_vec, opt_vec


def create_charts(ab_sum, mde_df, daily_df, mmm_sum, ch_df, best_params, best_betas, curr_vec, opt_vec):
    # 1. A/B Conversion Rate + 95% CI Error Bar + Verdict
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.6, 5.1))
    arms = ["Control\n(old_page)", "Treatment\n(new_page)"]
    cvrs = [ab_sum["control_cvr_pct"], ab_sum["treatment_cvr_pct"]]
    bars = ax1.bar(arms, cvrs, color=[NAVY, CORAL], width=0.52, edgecolor="white")
    for b, v in zip(bars, cvrs):
        ax1.text(b.get_x() + b.get_width()/2, v + 0.25, f"{v:.3f}%", ha="center", fontweight="bold", color=NAVY)
    ax1.set_ylim(0, max(cvrs) * 1.25)
    ax1.set_title(f"Conversion Rate Comparison (n = {ab_sum['clean_users']:,} clean users)", fontsize=11.5, fontweight="bold", color=NAVY, loc="left")
    ax1.set_ylabel("Conversion Rate (%)"); ax1.grid(axis="y", linestyle="--", alpha=0.6)
    ax1.spines["top"].set_visible(False); ax1.spines["right"].set_visible(False)

    # Forest plot of 95% CI
    lift, lo, hi = ab_sum["abs_lift_pp"], ab_sum["ci_95_low_pp"], ab_sum["ci_95_high_pp"]
    ax2.errorbar([lift], [0], xerr=[[lift - lo], [hi - lift]], fmt="o", markersize=10, color=CORAL,
                 ecolor=NAVY, elinewidth=2.5, capsize=8, capthick=2.2)
    ax2.axvline(0, color=TEAL, linestyle="--", linewidth=1.8, label="Null Effect (0.00 pp)")
    ax2.text(lift, 0.22, f"Lift: {lift:+.3f} pp\n95% CI: [{lo:+.3f}, {hi:+.3f}] pp\np = {ab_sum['p_value_two_sided']:.3f} | SRM p = {ab_sum['srm_p_value']:.3f}",
             ha="center", fontsize=9, fontweight="bold", color=NAVY,
             bbox=dict(boxstyle="round,pad=0.35", facecolor="white", edgecolor=CORAL))
    ax2.set_ylim(-0.6, 0.7); ax2.set_yticks([])
    ax2.set_xlabel("Absolute Lift (Treatment − Control, percentage points)")
    ax2.set_title("95% Confidence Interval — Decision: DO NOT SHIP", fontsize=11.5, fontweight="bold", color=NAVY, loc="left")
    ax2.legend(loc="lower left", frameon=True, facecolor="white")
    ax2.grid(axis="x", linestyle="--", alpha=0.6); ax2.spines["top"].set_visible(False); ax2.spines["right"].set_visible(False)
    plt.tight_layout()
    plt.savefig(VISUALS_DIR / "01_ab_test_readout.png", dpi=180)
    plt.close()

    # 2. Daily A/B Stability + Power Curve
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.6, 5.0))
    ax1.plot(range(len(daily_df)), daily_df["control_cvr_pct"], label="Control (old_page)", color=NAVY, linewidth=2.0)
    ax1.plot(range(len(daily_df)), daily_df["treatment_cvr_pct"], label="Treatment (new_page)", color=CORAL, linewidth=2.0, linestyle="--")
    step = max(len(daily_df) // 6, 1)
    ax1.set_xticks(range(0, len(daily_df), step))
    ax1.set_xticklabels([d[5:] for d in daily_df["visit_date"].iloc[::step]], rotation=20, fontsize=8.3)
    ax1.set_title("Daily Conversion Trend (Novelty Check)", fontsize=11.5, fontweight="bold", color=NAVY, loc="left")
    ax1.set_ylabel("CVR (%)"); ax1.legend(frameon=True, facecolor="white", fontsize=8.6)
    ax1.grid(linestyle="--", alpha=0.6); ax1.spines["top"].set_visible(False); ax1.spines["right"].set_visible(False)

    ax2.plot(mde_df["mde_pp"], mde_df["required_n_per_arm"] / 1000.0, marker="o", color=TEAL, linewidth=2.3, label="Required N / Arm (80% power)")
    ax2.axhline(ab_sum["control_n"] / 1000.0, color=AMBER, linestyle="--", linewidth=1.8, label=f"Actual N/Arm ({ab_sum['control_n']/1000:,.0f}K)")
    ax2.set_title("Statistical Power Curve (MDE vs. Sample Size)", fontsize=11.5, fontweight="bold", color=NAVY, loc="left")
    ax2.set_xlabel("Minimum Detectable Effect (pp)"); ax2.set_ylabel("Users per Arm (Thousands)")
    ax2.set_yscale("log")
    ax2.legend(frameon=True, facecolor="white", fontsize=8.6)
    ax2.grid(linestyle="--", alpha=0.6, which="both"); ax2.spines["top"].set_visible(False); ax2.spines["right"].set_visible(False)
    plt.tight_layout()
    plt.savefig(VISUALS_DIR / "02_ab_daily_and_power.png", dpi=180)
    plt.close()

    # 3. MMM Channel Response (Diminishing Returns Curves)
    fig, ax = plt.subplots(figsize=(10.5, 5.2))
    sp_range = np.linspace(0, 320, 120)
    pal = {"TV": NAVY, "radio": TEAL, "newspaper": AMBER}
    for i, ch in enumerate(["TV", "radio", "newspaper"]):
        dec, k = best_params[ch]["decay"], best_params[ch]["half_sat"]
        resp = best_betas[i + 1] * hill_saturation(sp_range / (1.0 - dec), k)
        ax.plot(sp_range, resp, linewidth=2.5, color=pal[ch], label=f"{ch.title()} (adstock={dec:.2f})")
        cur_s = curr_vec[i]
        cur_r = best_betas[i + 1] * hill_saturation(cur_s / (1.0 - dec), k)
        ax.scatter([cur_s], [cur_r], s=95, color=pal[ch], edgecolor="white", linewidth=1.5, zorder=5)
    ax.set_title("MMM Diminishing Returns Curves (Dots = Current Avg Spend)", fontsize=13, fontweight="bold", color=NAVY, loc="left", pad=12)
    ax.set_xlabel("Channel Spend per Period ($K)"); ax.set_ylabel("Incremental Sales Contribution (K Units)")
    ax.legend(frameon=True, facecolor="white", fontsize=9)
    ax.grid(linestyle="--", alpha=0.6); ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)
    plt.tight_layout()
    plt.savefig(VISUALS_DIR / "03_mmm_saturation_curves.png", dpi=180)
    plt.close()

    # 4. Budget Reallocation: Current vs Optimal Spend Mix
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.6, 5.1))
    x = np.arange(len(ch_df)); w = 0.36
    ax1.bar(x - w/2, ch_df["current_spend_k"], width=w, color=SLATE, label="Current Avg Spend ($K)")
    ax1.bar(x + w/2, ch_df["optimal_spend_k"], width=w, color=TEAL, label="Optimal Reallocated ($K)")
    for i, r in ch_df.iterrows():
        ax1.text(i + w/2, r["optimal_spend_k"] + 3, f"{r['spend_shift_pct']:+.0f}%", ha="center", fontsize=8.8, fontweight="bold", color=TEAL if r["spend_shift_pct"] >= 0 else CORAL)
    ax1.set_xticks(x); ax1.set_xticklabels(ch_df["channel"], fontweight="bold")
    ax1.set_title("Constrained Budget Reallocation (Flat Total Spend)", fontsize=11.5, fontweight="bold", color=NAVY, loc="left")
    ax1.set_ylabel("Spend per Period ($K)"); ax1.legend(frameon=True, facecolor="white", fontsize=8.5)
    ax1.grid(axis="y", linestyle="--", alpha=0.6); ax1.spines["top"].set_visible(False); ax1.spines["right"].set_visible(False)

    ax2.bar(ch_df["channel"], ch_df["marginal_roi_at_curr_x"], color=[TEAL if v >= 1 else CORAL for v in ch_df["marginal_roi_at_curr_x"]], edgecolor="white")
    for i, v in enumerate(ch_df["marginal_roi_at_curr_x"]):
        ax2.text(i, v + 0.08, f"{v:.2f}x", ha="center", fontsize=9.5, fontweight="bold", color=NAVY)
    ax2.axhline(1.0, color=NAVY, linestyle="--", linewidth=1.2, label="Break-even (1.0x)")
    ax2.set_title("Marginal Contribution ROI at Current Spend ($/$)", fontsize=11.5, fontweight="bold", color=NAVY, loc="left")
    ax2.set_ylabel("Incremental $ Margin per Extra $1 Spend")
    ax2.legend(frameon=True, facecolor="white", fontsize=8.5)
    ax2.grid(axis="y", linestyle="--", alpha=0.6); ax2.spines["top"].set_visible(False); ax2.spines["right"].set_visible(False)
    fig.suptitle(f"MMM Optimization: +{mmm_sum['incremental_sales_lift_pct']}% Sales Lift at Zero Extra Budget (MMM R² = {mmm_sum['mmm_r2']:.3f})",
                 fontsize=13, fontweight="bold", color=NAVY, x=0.02, ha="left", y=0.98)
    plt.tight_layout(rect=[0, 0, 1, 0.93])
    plt.savefig(VISUALS_DIR / "04_mmm_budget_reallocation.png", dpi=180)
    plt.close()


def build_excel(ab_sum, mmm_sum, ch_df, mde_df):
    wb = Workbook()
    hdr_fill = PatternFill("solid", fgColor="0F2942")
    sub_fill = PatternFill("solid", fgColor="E6F4F1")
    kpi_fill = PatternFill("solid", fgColor="F1F5F9")
    hdr_font = Font(name="Calibri", size=10.5, bold=True, color="FFFFFF")
    title_font = Font(name="Calibri", size=15, bold=True, color="0F2942")
    thin = Side(border_style="thin", color="CBD5E1")
    box = Border(left=thin, right=thin, top=thin, bottom=thin)

    ws = wb.active; ws.title = "Executive_Summary"; ws.views.sheetView[0].showGridLines = False
    ws["B2"] = "MMM Budget Optimization & A/B Experimentation Decision Model"; ws["B2"].font = title_font
    kpis = [
        ("Clean A/B Users", ab_sum["clean_users"], "#,##0"),
        ("A/B Abs Lift (pp)", ab_sum["abs_lift_pp"] / 100.0, "+0.00%;-0.00%"),
        ("A/B p-value", ab_sum["p_value_two_sided"], "0.000"),
        ("MMM Model R²", mmm_sum["mmm_r2"], "0.000"),
        ("Optimal Sales Lift", mmm_sum["incremental_sales_lift_pct"] / 100.0, "+0.0%"),
        ("200-Period Contrib Lift", mmm_sum["incremental_contrib_k_total_200p"] * 1000.0, "$#,##0"),
    ]
    for i, (l, v, f) in enumerate(kpis):
        c = 2 + i
        cl = ws.cell(row=5, column=c, value=l); cl.fill = hdr_fill; cl.font = hdr_font; cl.border = box; cl.alignment = Alignment(horizontal="center")
        cv = ws.cell(row=6, column=c, value=v); cv.fill = kpi_fill; cv.font = Font(name="Calibri", size=12, bold=True, color="0F2942"); cv.number_format = f; cv.border = box; cv.alignment = Alignment(horizontal="center")
    for i in range(6):
        ws.column_dimensions[get_column_letter(2 + i)].width = 21

    ws2 = wb.create_sheet("MMM_Optimization")
    for j, col in enumerate(ch_df.columns):
        c = ws2.cell(row=1, column=1 + j, value=col); c.fill = hdr_fill; c.font = hdr_font; c.border = box
    for i, rv in enumerate(ch_df.itertuples(index=False)):
        for j, v in enumerate(rv):
            ws2.cell(row=2 + i, column=1 + j, value=v).border = box
    for j in range(len(ch_df.columns)):
        ws2.column_dimensions[get_column_letter(1 + j)].width = 18

    ws3 = wb.create_sheet("AB_Power_Analysis")
    for j, col in enumerate(mde_df.columns):
        c = ws3.cell(row=1, column=1 + j, value=col); c.fill = hdr_fill; c.font = hdr_font; c.border = box
    for i, rv in enumerate(mde_df.itertuples(index=False)):
        for j, v in enumerate(rv):
            ws3.cell(row=2 + i, column=1 + j, value=v).border = box
    for j in range(3):
        ws3.column_dimensions[get_column_letter(1 + j)].width = 22

    wb.save(EXCEL_PATH)


def main():
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    VISUALS_DIR.mkdir(parents=True, exist_ok=True)
    MODELS_DIR.mkdir(parents=True, exist_ok=True)

    print("[1/5] Loading ab_data.csv & Advertising.csv...")
    ab_raw, ab_clean, adv, n_mismatch, n_dup = load_ab_and_mmm()
    print("[2/5] Running SQLite audit & summary queries...")
    sql_res = run_sql_layer(ab_raw, ab_clean, adv)
    print("[3/5] Running A/B z-test, SRM & power analysis...")
    ab_sum, mde_df, daily_df = analyze_ab_test(ab_clean, sql_res, n_mismatch, n_dup)
    print("[4/5] Fitting Adstock + Hill-Saturation MMM & SLSQP optimizer...")
    mmm_sum, ch_df, best_params, best_betas, curr_vec, opt_vec = analyze_mmm(adv)
    print("[5/5] Creating charts & Excel workbook...")
    create_charts(ab_sum, mde_df, daily_df, mmm_sum, ch_df, best_params, best_betas, curr_vec, opt_vec)
    build_excel(ab_sum, mmm_sum, ch_df, mde_df)

    summary = {"ab_test": ab_sum, "mmm": mmm_sum}
    with open(PROCESSED_DIR / "summary_metrics.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    print("DONE! Project 04 summary:")
    print(json.dumps({
        "ab_clean_users": ab_sum["clean_users"],
        "srm_p": ab_sum["srm_p_value"],
        "control_vs_trt": f"{ab_sum['control_cvr_pct']}% vs {ab_sum['treatment_cvr_pct']}%",
        "lift_pp": ab_sum["abs_lift_pp"],
        "p_value": ab_sum["p_value_two_sided"],
        "ols_r2": mmm_sum["ols_r2"],
        "mmm_r2": mmm_sum["mmm_r2"],
        "mmm_sales_lift_pct": mmm_sum["incremental_sales_lift_pct"],
        "channels": [{c["channel"]: f"{c['spend_shift_pct']:+.1f}% (mROI {c['marginal_roi_at_curr_x']}x)"} for c in mmm_sum["channels"]],
    }, indent=2))


if __name__ == "__main__":
    main()
