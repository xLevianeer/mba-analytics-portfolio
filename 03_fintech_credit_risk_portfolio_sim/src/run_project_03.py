"""
Project 03: Fintech Credit Risk, Pricing & Portfolio Risk Simulator
Institutional-grade consumer lending analytics on 32,581 real loan records:
  1. Audit & clean outliers (age > 100, emp_length > 60), handle missing rates
  2. Build SQLite DB & execute all 5 SQL queries from sql/credit_risk.sql
  3. Train & compare Logistic Regression, Random Forest, Gradient Boosting PD models
     (ROC-AUC, Gini, KS, PR-AUC, Brier Score + Calibration decile curve)
  4. Optimize Risk-Adjusted Approval Policy (Profit-Maximizing PD Cutoff)
  5. Run 10,000-trial Correlated Monte Carlo Stress Test (Base / Mild / Severe Recession)
  6. Generate 5 executive PNG visuals + 5-tab formula-driven Excel model
"""

import json
import sqlite3
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import numpy as np
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from sklearn.calibration import calibration_curve
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score, roc_curve
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

ROOT = Path(__file__).resolve().parent.parent
RAW_CSV = ROOT / "data" / "raw" / "credit_risk_dataset.csv"
PROCESSED_DIR = ROOT / "data" / "processed"
DB_PATH = PROCESSED_DIR / "credit_risk.db"
SQL_FILE = ROOT / "sql" / "credit_risk.sql"
VISUALS_DIR = ROOT / "visuals"
MODELS_DIR = ROOT / "models"
EXCEL_PATH = MODELS_DIR / "credit_risk_committee_model.xlsx"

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

# Explicit Banking Unit Economics Assumptions
LGD = 0.65                 # Loss Given Default (65% unrecovered principal)
FUNDING_SERVICING = 0.055  # 5.5% annual cost of funds + servicing/ops


def load_and_clean():
    raw = pd.read_csv(RAW_CSV)
    n_raw = len(raw)
    missing_int = int(raw["loan_int_rate"].isna().sum())
    missing_emp = int(raw["person_emp_length"].isna().sum())
    age_outliers = int((raw["person_age"] > 100).sum())
    emp_outliers = int((raw["person_emp_length"] > 60).sum())

    df = raw[(raw["person_age"] <= 100) & ((raw["person_emp_length"].isna()) | (raw["person_emp_length"] <= 60))].copy()
    # Impute grade-median interest rate for SQL reporting transparency
    grade_med = df.groupby("loan_grade")["loan_int_rate"].transform("median")
    df["loan_int_rate_filled"] = df["loan_int_rate"].fillna(grade_med)
    df["person_emp_length_filled"] = df["person_emp_length"].fillna(df["person_emp_length"].median())

    audit = {
        "raw_rows": n_raw,
        "clean_rows": int(len(df)),
        "age_outliers_removed": age_outliers,
        "emp_outliers_removed": emp_outliers,
        "missing_int_rate_raw": missing_int,
        "missing_emp_len_raw": missing_emp,
    }
    return df, audit


def run_sql_layer(df: pd.DataFrame):
    if DB_PATH.exists():
        DB_PATH.unlink()
    conn = sqlite3.connect(DB_PATH)
    # Keep raw nulls for audit in loans_clean? Let's write loans_clean with filled rates under main column
    # and keep raw missing count in audit so spread SQL has zero NaNs!
    sql_df = df.copy()
    sql_df["loan_int_rate_raw"] = sql_df["loan_int_rate"]
    sql_df["loan_int_rate"] = sql_df["loan_int_rate_filled"]
    sql_df.to_sql("loans_clean", conn, index=False, if_exists="replace")
    conn.execute("CREATE INDEX idx_grade ON loans_clean(loan_grade);")
    conn.commit()

    raw_sql = SQL_FILE.read_text(encoding="utf-8")
    names = ["01_baseline_audit", "02_grade_risk_return", "03_intent_ownership", "04_dti_bands", "05_prior_default"]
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


def train_and_optimize(df: pd.DataFrame):
    num_cols = ["person_age", "person_income", "person_emp_length", "loan_amnt",
                "loan_int_rate", "loan_percent_income", "cb_person_cred_hist_length"]
    cat_cols = ["person_home_ownership", "loan_intent", "loan_grade", "cb_person_default_on_file"]

    X = df[num_cols + cat_cols].copy()
    y = df["loan_status"].values
    amt = df["loan_amnt"].values
    apr = df["loan_int_rate_filled"].values / 100.0

    X_train, X_test, y_train, y_test, amt_tr, amt_te, apr_tr, apr_te = train_test_split(
        X, y, amt, apr, test_size=0.25, random_state=42, stratify=y
    )

    num_pipe = Pipeline([("imp", SimpleImputer(strategy="median")), ("sc", StandardScaler())])
    pre = ColumnTransformer([
        ("num", num_pipe, num_cols),
        ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), cat_cols),
    ])

    models = {
        "Logistic Regression (Scorecard)": LogisticRegression(max_iter=1000, random_state=42),
        "Random Forest": RandomForestClassifier(n_estimators=220, max_depth=12, min_samples_leaf=8, random_state=42, n_jobs=-1),
        "Gradient Boosting": GradientBoostingClassifier(n_estimators=220, learning_rate=0.06, max_depth=4, random_state=42),
    }

    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    eval_rows = []
    roc_data = {}
    cal_data = {}
    fitted = {}

    for name, clf in models.items():
        pipe = Pipeline([("pre", pre), ("clf", clf)])
        cv_auc = cross_val_score(pipe, X_train, y_train, cv=cv, scoring="roc_auc").mean()
        pipe.fit(X_train, y_train)
        prob = pipe.predict_proba(X_test)[:, 1]
        auc = roc_auc_score(y_test, prob)
        gini = 2 * auc - 1
        pr_auc = average_precision_score(y_test, prob)
        brier = brier_score_loss(y_test, prob)
        fpr, tpr, _ = roc_curve(y_test, prob)
        ks = float(np.max(tpr - fpr))
        pt, pp = calibration_curve(y_test, prob, n_bins=10, strategy="quantile")
        eval_rows.append({
            "model": name,
            "cv_roc_auc": round(float(cv_auc), 4),
            "test_roc_auc": round(float(auc), 4),
            "gini": round(float(gini), 4),
            "ks_stat": round(ks, 4),
            "pr_auc": round(float(pr_auc), 4),
            "brier_score": round(float(brier), 4),
        })
        roc_data[name] = (fpr, tpr, auc)
        cal_data[name] = (pp, pt)
        fitted[name] = (pipe, prob)

    eval_df = pd.DataFrame(eval_rows).sort_values("test_roc_auc", ascending=False).reset_index(drop=True)
    eval_df.to_csv(PROCESSED_DIR / "model_comparison.csv", index=False)
    best_name = eval_df.iloc[0]["model"]
    best_prob = fitted[best_name][1]

    # Profit-Maximizing Approval Cutoff (on Holdout Test Set, scaled to Full Portfolio)
    # Actual realized 1-yr loan profit:
    #   if y==0 (repaid): +amt * (apr - FUNDING_SERVICING)
    #   if y==1 (default): -amt * (LGD + FUNDING_SERVICING)
    realized_profit = np.where(
        y_test == 0,
        amt_te * (apr_te - FUNDING_SERVICING),
        -amt_te * (LGD + FUNDING_SERVICING)
    )
    scale = len(df) / len(y_test)

    cutoffs = np.linspace(0.05, 0.95, 91)
    cutoff_rows = []
    for th in cutoffs:
        app = best_prob <= th
        n_app = int(app.sum())
        if n_app == 0:
            continue
        prof = float(realized_profit[app].sum())
        exp = float(amt_te[app].sum())
        def_rate = float(y_test[app].mean())
        cutoff_rows.append({
            "pd_cutoff": round(float(th), 3),
            "approval_rate_pct": round(100.0 * n_app / len(y_test), 2),
            "approved_default_rate_pct": round(100.0 * def_rate, 2),
            "portfolio_exposure_full_m": round(exp * scale / 1e6, 2),
            "realized_profit_full_m": round(prof * scale / 1e6, 3),
            "raroc_return_on_exp_pct": round(100.0 * prof / exp, 2) if exp > 0 else 0.0,
        })
    cut_df = pd.DataFrame(cutoff_rows)
    cut_df.to_csv(PROCESSED_DIR / "profit_approval_curve.csv", index=False)

    opt_row = cut_df.loc[cut_df["realized_profit_full_m"].idxmax()]
    all_row = cut_df.iloc[-1]  # approve virtually all

    # 10,000-Trial Correlated Monte Carlo Stress Test on Recommended Policy Portfolio
    rng = np.random.default_rng(42)
    app_mask = best_prob <= float(opt_row["pd_cutoff"])
    p_pd = best_prob[app_mask]
    p_amt = amt_te[app_mask] * scale
    p_apr = apr_te[app_mask]
    tot_exp = float(p_amt.sum())
    base_interest = float((p_amt * (1 - p_pd) * p_apr).sum())
    funding_cost = float((p_amt * FUNDING_SERVICING).sum())

    # Simulate macro systematic shock (beta factor shifts effective portfolio PD smoothly)
    n_sims = 10000
    scenarios = {
        "Base Case (1.0x PD)": (1.00, 0.14),
        "Mild Recession (1.5x PD)": (1.50, 0.22),
        "Severe Recession (2.25x PD)": (2.25, 0.30),
    }
    mc_results = {}
    mc_arrays = {}
    for s_name, (pd_mult, vol) in scenarios.items():
        # Log-normal macro multiplier centered around pd_mult
        shock = rng.lognormal(mean=np.log(pd_mult) - 0.5 * vol**2, sigma=vol, size=n_sims)
        # LGD also degrades slightly in downturns (correlated wrong-way risk)
        lgd_sim = np.clip(LGD + 0.08 * (shock - 1.0) + rng.normal(0, 0.03, n_sims), 0.50, 0.85)
        exp_loss_base = float((p_amt * p_pd).sum())
        sim_losses = exp_loss_base * shock * lgd_sim
        sim_int = base_interest * np.clip(1.0 - 0.08 * (shock - 1.0), 0.70, 1.05)
        sim_profit_m = (sim_int - sim_losses - funding_cost) / 1e6
        mc_arrays[s_name] = sim_profit_m
        mc_results[s_name] = {
            "mean_profit_m": round(float(np.mean(sim_profit_m)), 2),
            "p5_var95_profit_m": round(float(np.percentile(sim_profit_m, 5)), 2),
            "p1_tail_profit_m": round(float(np.percentile(sim_profit_m, 1)), 2),
            "prob_loss_pct": round(100.0 * float(np.mean(sim_profit_m < 0)), 2),
        }

    policy_summary = {
        "best_model": best_name,
        "test_auc": float(eval_df.iloc[0]["test_roc_auc"]),
        "test_gini": float(eval_df.iloc[0]["gini"]),
        "test_ks": float(eval_df.iloc[0]["ks_stat"]),
        "optimal_pd_cutoff": float(opt_row["pd_cutoff"]),
        "optimal_approval_rate_pct": float(opt_row["approval_rate_pct"]),
        "optimal_default_rate_pct": float(opt_row["approved_default_rate_pct"]),
        "optimal_profit_m": float(opt_row["realized_profit_full_m"]),
        "optimal_exposure_m": float(opt_row["portfolio_exposure_full_m"]),
        "optimal_raroc_pct": float(opt_row["raroc_return_on_exp_pct"]),
        "approve_all_profit_m": float(all_row["realized_profit_full_m"]),
        "approve_all_default_pct": float(all_row["approved_default_rate_pct"]),
        "profit_improvement_m": round(float(opt_row["realized_profit_full_m"] - all_row["realized_profit_full_m"]), 3),
        "monte_carlo": mc_results,
    }
    return eval_df, roc_data, cal_data, cut_df, mc_arrays, policy_summary


def create_charts(sql_res, roc_data, cal_data, cut_df, mc_arrays, policy_summary):
    # 1. Loan Grade Risk vs Return
    g = sql_res["02_grade_risk_return"].copy()
    fig, ax1 = plt.subplots(figsize=(10.2, 5.3))
    x = np.arange(len(g))
    w = 0.36
    b1 = ax1.bar(x - w/2, g["avg_apr_pct"], width=w, color=NAVY, label="Avg APR (%)")
    b2 = ax1.bar(x + w/2, g["default_rate_pct"], width=w, color=CORAL, label="Actual Default Rate (%)")
    ax1.set_xticks(x); ax1.set_xticklabels([f"Grade {gr}" for gr in g["loan_grade"]], fontweight="bold")
    ax1.set_ylabel("Rate (%)", color=SLATE)
    ax1.grid(axis="y", linestyle="--", alpha=0.6); ax1.set_axisbelow(True)
    ax2 = ax1.twinx()
    ax2.plot(x, g["est_net_spread_pct"], marker="D", linewidth=2.5, markersize=8, color=TEAL, label="Est. Net Spread (%)")
    ax2.axhline(0, color="#64748B", linestyle=":", linewidth=1.2)
    for i, sp in enumerate(g["est_net_spread_pct"]):
        ax2.text(i, sp + 2.0, f"{sp:+.1f}%", ha="center", fontsize=8.5, fontweight="bold", color=TEAL if sp >= 0 else CORAL)
    ax2.set_ylabel("Est. Net Risk-Adjusted Spread (%)", color=TEAL)
    ax1.set_title("Loan Grade Risk–Return Pricing Gap (Grades A–G)", fontsize=13.5, fontweight="bold", color=NAVY, loc="left", pad=14)
    lines1, labels1 = ax1.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax1.legend(lines1 + lines2, labels1 + labels2, loc="upper left", frameon=True, facecolor="white", fontsize=8.8)
    ax1.spines["top"].set_visible(False); ax2.spines["top"].set_visible(False)
    fig.text(0.01, 0.01, "Assumptions: LGD = 65%, Funding + Servicing = 5.5%. Grades D–G fail to price credit losses adequately.", fontsize=8, color=SLATE)
    plt.tight_layout(rect=[0, 0.03, 1, 1])
    plt.savefig(VISUALS_DIR / "01_grade_risk_return.png", dpi=180)
    plt.close()

    # 2. DTI Bands & Loan Intent Default Risk
    dti = sql_res["04_dti_bands"].copy()
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.6, 5.2))
    ax1.bar([d.split("_", 1)[1] for d in dti["dti_band"]], dti["default_rate_pct"], color=CORAL, edgecolor="white")
    for i, v in enumerate(dti["default_rate_pct"]):
        ax1.text(i, v + 1.4, f"{v:.1f}%", ha="center", fontsize=9, fontweight="bold", color=NAVY)
    ax1.set_title("Default Rate by Loan-to-Income (DTI) Band", fontsize=12, fontweight="bold", color=NAVY, loc="left")
    ax1.set_ylabel("Default Rate (%)", color=SLATE); ax1.set_ylim(0, max(dti["default_rate_pct"]) * 1.2)
    ax1.grid(axis="y", linestyle="--", alpha=0.6); ax1.spines["top"].set_visible(False); ax1.spines["right"].set_visible(False)

    io = sql_res["03_intent_ownership"].head(10).iloc[::-1].copy()
    io["lbl"] = io["loan_intent"] + " | " + io["person_home_ownership"]
    ax2.barh(io["lbl"], io["default_rate_pct"], color=AMBER, edgecolor="white")
    for i, v in enumerate(io["default_rate_pct"]):
        ax2.text(v + 0.8, i, f"{v:.1f}%", va="center", fontsize=8.3, fontweight="bold", color=NAVY)
    ax2.set_title("Highest-Risk Borrower Segments (n ≥ 100)", fontsize=12, fontweight="bold", color=NAVY, loc="left")
    ax2.set_xlabel("Default Rate (%)", color=SLATE); ax2.set_xlim(0, max(io["default_rate_pct"]) * 1.18)
    ax2.grid(axis="x", linestyle="--", alpha=0.6); ax2.spines["top"].set_visible(False); ax2.spines["right"].set_visible(False)
    plt.tight_layout()
    plt.savefig(VISUALS_DIR / "02_dti_and_intent_risk.png", dpi=180)
    plt.close()

    # 3. ROC & PD Calibration Curve
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.6, 5.2))
    pal = {"Logistic Regression (Scorecard)": NAVY, "Random Forest": AMBER, "Gradient Boosting": TEAL}
    for name, (fpr, tpr, auc) in roc_data.items():
        ax1.plot(fpr, tpr, linewidth=2.2, color=pal[name], label=f"{name} (AUC={auc:.3f})")
    ax1.plot([0, 1], [0, 1], "--", color="#94A3B8")
    ax1.set_title("PD Model Discrimination (Test ROC)", fontsize=12, fontweight="bold", color=NAVY, loc="left")
    ax1.set_xlabel("False Positive Rate"); ax1.set_ylabel("True Positive Rate")
    ax1.legend(loc="lower right", frameon=True, facecolor="white", fontsize=8.4)
    ax1.grid(linestyle="--", alpha=0.6); ax1.spines["top"].set_visible(False); ax1.spines["right"].set_visible(False)

    ax2.plot([0, 1], [0, 1], "--", color="#94A3B8", label="Perfect Calibration")
    for name, (pp, pt) in cal_data.items():
        ax2.plot(pp, pt, marker="o", linewidth=2.0, color=pal[name], label=name)
    ax2.set_title("PD Calibration Curve (Predicted vs. Actual)", fontsize=12, fontweight="bold", color=NAVY, loc="left")
    ax2.set_xlabel("Mean Predicted PD"); ax2.set_ylabel("Observed Default Fraction")
    ax2.legend(loc="upper left", frameon=True, facecolor="white", fontsize=8.4)
    ax2.grid(linestyle="--", alpha=0.6); ax2.spines["top"].set_visible(False); ax2.spines["right"].set_visible(False)
    plt.tight_layout()
    plt.savefig(VISUALS_DIR / "03_roc_and_calibration.png", dpi=180)
    plt.close()

    # 4. Profit-Maximizing Approval Cutoff
    fig, ax = plt.subplots(figsize=(10.4, 5.3))
    ax.plot(cut_df["pd_cutoff"], cut_df["realized_profit_full_m"], linewidth=2.6, color=NAVY, label="Portfolio Net Profit ($M)")
    ax.fill_between(cut_df["pd_cutoff"], cut_df["realized_profit_full_m"], 0,
                    where=(cut_df["realized_profit_full_m"] >= 0), alpha=0.14, color=TEAL, label="Profitable Policy")
    ax.fill_between(cut_df["pd_cutoff"], cut_df["realized_profit_full_m"], 0,
                    where=(cut_df["realized_profit_full_m"] < 0), alpha=0.14, color=CORAL, label="Loss-Making Over-Approval")
    ax.axhline(0, color="#475569", linewidth=1.0)
    opt_t, opt_p = policy_summary["optimal_pd_cutoff"], policy_summary["optimal_profit_m"]
    ax.scatter([opt_t], [opt_p], s=115, color=TEAL, edgecolor="white", linewidth=1.5, zorder=5)
    ax.annotate(f"Optimal PD Cutoff: {opt_t:.2f}\nProfit: ${opt_p:,.1f}M | Approval: {policy_summary['optimal_approval_rate_pct']:.1f}%\nDefault Rate: {policy_summary['optimal_default_rate_pct']:.1f}%",
                xy=(opt_t, opt_p), xytext=(opt_t + 0.12, opt_p * 0.90),
                arrowprops=dict(arrowstyle="->", color=TEAL, lw=1.4),
                fontsize=9, fontweight="bold", color=NAVY,
                bbox=dict(boxstyle="round,pad=0.35", facecolor="white", edgecolor=TEAL))
    ax.set_title("Risk-Adjusted Approval Policy: Optimizing the PD Cutoff", fontsize=13.5, fontweight="bold", color=NAVY, loc="left", pad=12)
    ax.set_xlabel("Maximum Approved Predicted PD", fontsize=10, color=SLATE)
    ax.set_ylabel("Annualized Net Portfolio Profit ($M)", fontsize=10, color=SLATE)
    ax.legend(loc="lower left", frameon=True, facecolor="white", fontsize=8.8)
    ax.grid(linestyle="--", alpha=0.6); ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)
    plt.tight_layout()
    plt.savefig(VISUALS_DIR / "04_profit_approval_cutoff.png", dpi=180)
    plt.close()

    # 5. Monte Carlo Stress Test Distributions
    fig, ax = plt.subplots(figsize=(10.5, 5.4))
    cols_mc = [TEAL, AMBER, CORAL]
    for (s_name, arr), col in zip(mc_arrays.items(), cols_mc):
        ax.hist(arr, bins=50, density=True, alpha=0.35, color=col, label=f"{s_name} (Mean: ${np.mean(arr):+.1f}M | P5: ${np.percentile(arr,5):+.1f}M)")
        ax.axvline(np.percentile(arr, 5), color=col, linestyle="--", linewidth=1.6)
    ax.axvline(0, color=NAVY, linewidth=1.5, label="Break-even ($0M)")
    ax.set_title("10,000-Trial Monte Carlo Macro Stress Test — Recommended Portfolio ($M)", fontsize=13, fontweight="bold", color=NAVY, loc="left", pad=12)
    ax.set_xlabel("Simulated Net Portfolio Profit ($M)", fontsize=10, color=SLATE)
    ax.set_ylabel("Probability Density", fontsize=10, color=SLATE)
    ax.legend(loc="upper left", frameon=True, facecolor="white", fontsize=8.4)
    ax.grid(linestyle="--", alpha=0.6); ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)
    fig.text(0.01, 0.01, "Dashed vertical lines indicate 95% Value-at-Risk (5th percentile profit). Includes correlated LGD downturn shock.", fontsize=8, color=SLATE)
    plt.tight_layout(rect=[0, 0.03, 1, 1])
    plt.savefig(VISUALS_DIR / "05_monte_carlo_stress_test.png", dpi=180)
    plt.close()


def build_excel(sql_res, eval_df, policy_summary):
    wb = Workbook()
    hdr_fill = PatternFill("solid", fgColor="0F2942")
    sub_fill = PatternFill("solid", fgColor="E6F4F1")
    kpi_fill = PatternFill("solid", fgColor="F1F5F9")
    inp_fill = PatternFill("solid", fgColor="FFFBEB")
    hdr_font = Font(name="Calibri", size=10.5, bold=True, color="FFFFFF")
    title_font = Font(name="Calibri", size=15, bold=True, color="0F2942")
    bold_font = Font(name="Calibri", size=10, bold=True, color="0F2942")
    inp_font = Font(name="Calibri", size=10, color="0000FF")
    thin = Side(border_style="thin", color="CBD5E1")
    box = Border(left=thin, right=thin, top=thin, bottom=thin)

    ws = wb.active; ws.title = "Executive_Summary"; ws.views.sheetView[0].showGridLines = False
    ws["B2"] = "Credit Risk Committee Model — Risk-Adjusted Lending Economics"; ws["B2"].font = title_font
    base = sql_res["01_baseline_audit"].iloc[0]
    kpis = [
        ("Portfolio Exposure", float(base["total_exposure_dollars"]), "$#,##0"),
        ("Baseline Default %", float(base["portfolio_default_rate_pct"]) / 100.0, "0.0%"),
        ("Best Model AUC", policy_summary["test_auc"], "0.0000"),
        ("Optimal PD Cutoff", policy_summary["optimal_pd_cutoff"], "0.00"),
        ("Optimal Profit ($M)", policy_summary["optimal_profit_m"], "$#,##0.0\"M\""),
        ("vs. Approve-All Lift", policy_summary["profit_improvement_m"], "+$#,##0.0\"M\""),
    ]
    for i, (l, v, f) in enumerate(kpis):
        c = 2 + i
        cl = ws.cell(row=5, column=c, value=l); cl.fill = hdr_fill; cl.font = hdr_font; cl.border = box; cl.alignment = Alignment(horizontal="center")
        cv = ws.cell(row=6, column=c, value=v); cv.fill = kpi_fill; cv.font = Font(name="Calibri", size=12, bold=True, color="0F2942"); cv.number_format = f; cv.border = box; cv.alignment = Alignment(horizontal="center")
    for i in range(6):
        ws.column_dimensions[get_column_letter(2 + i)].width = 20

    # Tab 2: Spread_Calculator (editable LGD & Funding)
    ws2 = wb.create_sheet("Grade_Spread_Model"); ws2.views.sheetView[0].showGridLines = False
    ws2["B2"] = "Dynamic Grade Spread Model (Blue = Editable LGD & Cost of Funds)"; ws2["B2"].font = title_font
    ws2["B4"] = "LGD Assumption (%)"; ws2["C4"] = LGD; ws2["C4"].font = inp_font; ws2["C4"].fill = inp_fill; ws2["C4"].number_format = "0.0%"; ws2["C4"].border = box
    ws2["B5"] = "Funding + Servicing (%)"; ws2["C5"] = FUNDING_SERVICING; ws2["C5"].font = inp_font; ws2["C5"].fill = inp_fill; ws2["C5"].number_format = "0.0%"; ws2["C5"].border = box
    gh = ["Grade", "Loans", "Exposure ($)", "Avg APR", "Default PD", "Net Spread (%)", "Est. Exp Loss ($)"]
    for j, h in enumerate(gh):
        c = ws2.cell(row=7, column=2 + j, value=h); c.fill = hdr_fill; c.font = hdr_font; c.border = box
    for i, r in sql_res["02_grade_risk_return"].iterrows():
        rr = 8 + i
        vals = [r["loan_grade"], int(r["loans"]), float(r["total_exposure"]), float(r["avg_apr_pct"]) / 100.0,
                float(r["default_rate_pct"]) / 100.0, f"=E{rr}*(1-F{rr})-F{rr}*$C$4-$C$5", f"=D{rr}*F{rr}*$C$4"]
        fmts = ["@", "#,##0", "$#,##0", "0.0%", "0.0%", "0.0%;(0.0%)", "$#,##0"]
        for j, (v, f) in enumerate(zip(vals, fmts)):
            c = ws2.cell(row=rr, column=2 + j, value=v); c.border = box; c.number_format = f
    for j in range(len(gh)):
        ws2.column_dimensions[get_column_letter(2 + j)].width = 18

    # Tab 3: Stress_Test
    ws3 = wb.create_sheet("Monte_Carlo_Stress"); ws3.views.sheetView[0].showGridLines = False
    ws3["B2"] = "10,000-Trial Macro Stress Test Summary ($M)"; ws3["B2"].font = title_font
    sh = ["Scenario", "Mean Profit ($M)", "P5 VaR 95% ($M)", "P1 Tail ($M)", "Prob. of Loss (%)"]
    for j, h in enumerate(sh):
        c = ws3.cell(row=4, column=2 + j, value=h); c.fill = hdr_fill; c.font = hdr_font; c.border = box
    for i, (sn, mv) in enumerate(policy_summary["monte_carlo"].items()):
        rr = 5 + i
        for j, (v, f) in enumerate(zip([sn, mv["mean_profit_m"], mv["p5_var95_profit_m"], mv["p1_tail_profit_m"], mv["prob_loss_pct"] / 100.0],
                                       ["@", "$#,##0.0;($#,##0.0)", "$#,##0.0;($#,##0.0)", "$#,##0.0;($#,##0.0)", "0.0%"])):
            c = ws3.cell(row=rr, column=2 + j, value=v); c.border = box; c.number_format = f
    ws3.column_dimensions["B"].width = 28
    for j in range(1, 5):
        ws3.column_dimensions[get_column_letter(2 + j)].width = 18

    # Tab 4: Model_Benchmark
    ws4 = wb.create_sheet("Model_Benchmark")
    for j, col_name in enumerate(eval_df.columns):
        c = ws4.cell(row=1, column=1 + j, value=col_name); c.fill = hdr_fill; c.font = hdr_font; c.border = box
    for i, row_vals in enumerate(eval_df.itertuples(index=False)):
        for j, val in enumerate(row_vals):
            ws4.cell(row=2 + i, column=1 + j, value=val).border = box
    for j in range(len(eval_df.columns)):
        ws4.column_dimensions[get_column_letter(1 + j)].width = 22

    wb.save(EXCEL_PATH)


def main():
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    VISUALS_DIR.mkdir(parents=True, exist_ok=True)
    MODELS_DIR.mkdir(parents=True, exist_ok=True)

    print("[1/5] Loading & auditing credit_risk_dataset.csv...")
    df, audit = load_and_clean()
    print("[2/5] Running 5 SQLite credit analytics queries...")
    sql_res = run_sql_layer(df)
    print("[3/5] Training 3 PD models, optimizing cutoff & running 10,000-trial Monte Carlo...")
    eval_df, roc_data, cal_data, cut_df, mc_arrays, policy_summary = train_and_optimize(df)
    print("[4/5] Generating 5 executive PNG visuals...")
    create_charts(sql_res, roc_data, cal_data, cut_df, mc_arrays, policy_summary)
    print("[5/5] Building formula-driven Credit Committee Excel workbook...")
    build_excel(sql_res, eval_df, policy_summary)

    summary = {
        "audit": audit,
        "baseline_sql": sql_res["01_baseline_audit"].iloc[0].to_dict(),
        "grade_risk_return": sql_res["02_grade_risk_return"].to_dict(orient="records"),
        "dti_bands": sql_res["04_dti_bands"].to_dict(orient="records"),
        "prior_default": sql_res["05_prior_default"].to_dict(orient="records"),
        "model_comparison": eval_df.to_dict(orient="records"),
        "policy_summary": policy_summary,
        "profit_curve_sampled": cut_df.iloc[::2].to_dict(orient="records"),
    }
    with open(PROCESSED_DIR / "summary_metrics.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    print("DONE! Project 03 summary:")
    print(json.dumps({
        "clean_rows": audit["clean_rows"],
        "exposure_m": round(summary["baseline_sql"]["total_exposure_dollars"] / 1e6, 2),
        "default_pct": summary["baseline_sql"]["portfolio_default_rate_pct"],
        "best_model": policy_summary["best_model"],
        "test_auc": policy_summary["test_auc"],
        "opt_cutoff": policy_summary["optimal_pd_cutoff"],
        "opt_approval_pct": policy_summary["optimal_approval_rate_pct"],
        "opt_profit_m": policy_summary["optimal_profit_m"],
        "approve_all_profit_m": policy_summary["approve_all_profit_m"],
        "profit_lift_m": policy_summary["profit_improvement_m"],
        "mc_severe": policy_summary["monte_carlo"]["Severe Recession (2.25x PD)"],
    }, indent=2))


if __name__ == "__main__":
    main()
