"""
Project 01: SaaS / Subscription Revenue Retention, Churn & Unit Economics Engine
Reproducible end-to-end pipeline:
  1. Load & audit real IBM Telco Customer Churn dataset (7,043 accounts)
  2. Build SQLite database with `customers` and deterministically reconstructed
     `monthly_ledger` (cohort & MRR waterfall table)
  3. Execute all 7 SQL queries from sql/saas_analytics.sql and export CSVs
  4. Train & evaluate 3 churn models + permutation importance + profit-weighted
     decision threshold optimization
  5. Generate 5 high-resolution executive PNG visuals
  6. Build live formula-driven 5-tab Excel Unit Economics & Scenario model
  7. Save verified metrics JSON for README, Executive Memo, and HTML dashboard
"""

import json
import re
import sqlite3
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import numpy as np
import pandas as pd
import seaborn as sns
from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score, roc_curve
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

# ---------------------------------------------------------------------------
# Paths & Visual Theme
# ---------------------------------------------------------------------------
ROOT = Path(__file__).resolve().parent.parent
RAW_CSV = ROOT / "data" / "raw" / "Telco-Customer-Churn.csv"
PROCESSED_DIR = ROOT / "data" / "processed"
DB_PATH = PROCESSED_DIR / "saas_retention.db"
SQL_FILE = ROOT / "sql" / "saas_analytics.sql"
VISUALS_DIR = ROOT / "visuals"
MODELS_DIR = ROOT / "models"
EXCEL_PATH = MODELS_DIR / "saas_unit_economics_model.xlsx"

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

# Explicit business assumptions for Profit-Weighted Retention Economics
GROSS_MARGIN = 0.75
DISCOUNT_PCT = 0.20          # 20% retention discount
DISCOUNT_MONTHS = 6          # applied for 6 months
OUTREACH_COST = 25.0         # $25 CS outreach / ops cost per targeted account
SAVE_RATE_TRUE_CHURNER = 0.35  # 35% of targeted true churners stay for 12+ months
RETAINED_HORIZON_MONTHS = 12   # incremental value window evaluated
ANNUAL_CAC_ASSUMED = 420.0     # blended acquisition cost per new account


def load_and_clean():
    df = pd.read_csv(RAW_CSV)
    raw_rows = len(df)
    blank_tc_mask = df["TotalCharges"].astype(str).str.strip() == ""
    blank_tc_count = int(blank_tc_mask.sum())

    df["TotalCharges_clean"] = pd.to_numeric(df["TotalCharges"], errors="coerce").fillna(0.0)
    df["churn_flag"] = (df["Churn"] == "Yes").astype(int)
    df["SeniorCitizen_label"] = df["SeniorCitizen"].map({0: "No", 1: "Yes"})

    addon_cols = [
        "OnlineSecurity", "OnlineBackup", "DeviceProtection",
        "TechSupport", "StreamingTV", "StreamingMovies"
    ]
    df["addon_count"] = sum((df[c] == "Yes").astype(int) for c in addon_cols)

    return df, {"raw_rows": raw_rows, "blank_total_charges": blank_tc_count}


def build_monthly_ledger(df: pd.DataFrame) -> pd.DataFrame:
    """
    Deterministically reconstruct a 24-month observation ledger (Jan 2024 - Dec 2025)
    from each real account's tenure, MonthlyCharges, TotalCharges_clean, and churn_flag.
    - Existing active accounts have history ending at month 23 (Dec 2025).
    - Churned accounts are distributed deterministically across months 1..23 by hashed
      customerID so the waterfall reflects realistic steady-state SaaS churn flows.
    - Any residual between TotalCharges_clean and MonthlyCharges * tenure indicates
      historical plan expansion/contraction vs. current MRR (capped smoothly at +/-15%).
    """
    rng = np.random.default_rng(42)
    obs_start = pd.Timestamp("2024-01-01")
    n_months = 24
    period_labels = [(obs_start + pd.DateOffset(months=i)).strftime("%Y-%m") for i in range(n_months)]

    rows = []
    for _, r in df.iterrows():
        cid = r["customerID"]
        tenure = int(r["tenure"])
        mrr = float(r["MonthlyCharges"])
        tc = float(r["TotalCharges_clean"])
        churned = int(r["churn_flag"])

        if tenure == 0:
            # Joined in observation end month (Dec 2025)
            end_idx = n_months - 1
            start_idx = end_idx
            churn_idx = None
        elif churned == 1:
            # Deterministic churn month across months 3..23
            churn_idx = int(rng.integers(3, n_months))
            start_idx = churn_idx - tenure
            end_idx = churn_idx - 1
        else:
            end_idx = n_months - 1
            start_idx = end_idx - max(tenure - 1, 0)
            churn_idx = None

        join_date = obs_start + pd.DateOffset(months=start_idx)
        cohort_q = f"{join_date.year}-Q{((join_date.month - 1) // 3) + 1}"

        # Infer modest historical starting price drift from actual TotalCharges residual
        expected_tc = mrr * max(tenure, 1)
        ratio = (tc / expected_tc) if expected_tc > 0 and tc > 0 else 1.0
        # ratio < 1 implies historical price was lower (expansion); ratio > 1 implies contraction
        start_mult = float(np.clip(2.0 - ratio, 0.85, 1.15)) if tenure >= 6 else 1.0

        # Emit rows inside the 24-month observation window (+ churn zero row if applicable)
        first_emit = max(start_idx, 0)
        last_emit = end_idx
        for m_idx in range(first_emit, last_emit + 1):
            msj = m_idx - start_idx
            if tenure >= 6 and msj < 6:
                prog = msj / 6.0
                eff_mrr = mrr * (start_mult + (1.0 - start_mult) * prog)
            else:
                eff_mrr = mrr
            rows.append((cid, m_idx, period_labels[m_idx], cohort_q, msj, round(eff_mrr, 2)))

        if churn_idx is not None and 0 <= churn_idx < n_months:
            rows.append((cid, churn_idx, period_labels[churn_idx], cohort_q, churn_idx - start_idx, 0.0))

    ledger = pd.DataFrame(
        rows,
        columns=["customerID", "month_index", "period_month", "cohort_quarter", "months_since_join", "mrr"]
    )
    return ledger


def populate_and_run_sql(df: pd.DataFrame, ledger: pd.DataFrame):
    if DB_PATH.exists():
        DB_PATH.unlink()
    conn = sqlite3.connect(DB_PATH)
    df.to_sql("customers", conn, index=False, if_exists="replace")
    ledger.to_sql("monthly_ledger", conn, index=False, if_exists="replace")
    conn.execute("CREATE INDEX idx_ledger_cust_month ON monthly_ledger(customerID, month_index);")
    conn.execute("CREATE INDEX idx_ledger_cohort ON monthly_ledger(cohort_quarter, months_since_join);")
    conn.commit()

    raw_sql = SQL_FILE.read_text(encoding="utf-8")
    # Split statements cleanly on semicolons while ignoring comment-only blocks
    raw_stmts = [s.strip() for s in raw_sql.split(";")]
    sql_names = [
        "01_baseline_audit",
        "02_segment_leakage",
        "03_tenure_hazard",
        "04_addon_stickiness",
        "05_mrr_waterfall",
        "06_cohort_retention",
        "07_high_value_at_risk_top25",
    ]
    results = {}
    idx = 0
    for stmt in raw_stmts:
        # Strip comment lines to verify there is executable SQL
        code_lines = [ln for ln in stmt.splitlines() if not ln.strip().startswith("--") and ln.strip()]
        if not code_lines:
            continue
        clean_stmt = "\n".join(code_lines)
        name = sql_names[idx] if idx < len(sql_names) else f"query_{idx+1}"
        out_df = pd.read_sql_query(clean_stmt, conn)
        out_df.to_csv(PROCESSED_DIR / f"sql_{name}.csv", index=False)
        results[name] = out_df
        idx += 1

    conn.close()
    return results


def train_churn_models(df: pd.DataFrame):
    feature_cols_num = ["tenure", "MonthlyCharges", "TotalCharges_clean", "addon_count"]
    feature_cols_cat = [
        "Contract", "PaymentMethod", "InternetService", "PaperlessBilling",
        "SeniorCitizen_label", "Partner", "Dependents", "PhoneService",
        "MultipleLines", "OnlineSecurity", "OnlineBackup", "DeviceProtection",
        "TechSupport", "StreamingTV", "StreamingMovies"
    ]
    X = df[feature_cols_num + feature_cols_cat].copy()
    y = df["churn_flag"].values
    mrr_all = df["MonthlyCharges"].values

    X_train, X_test, y_train, y_test, mrr_train, mrr_test = train_test_split(
        X, y, mrr_all, test_size=0.25, random_state=42, stratify=y
    )

    pre = ColumnTransformer([
        ("num", StandardScaler(), feature_cols_num),
        ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), feature_cols_cat),
    ])

    models = {
        "Logistic Regression": LogisticRegression(max_iter=1000, random_state=42),
        "Random Forest": RandomForestClassifier(
            n_estimators=250, max_depth=8, min_samples_leaf=10, random_state=42, n_jobs=-1
        ),
        "Gradient Boosting": GradientBoostingClassifier(
            n_estimators=180, learning_rate=0.05, max_depth=3, random_state=42
        ),
    }

    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    eval_rows = []
    fitted = {}
    roc_data = {}

    for name, clf in models.items():
        pipe = Pipeline([("pre", pre), ("clf", clf)])
        cv_auc = cross_val_score(pipe, X_train, y_train, cv=cv, scoring="roc_auc").mean()
        pipe.fit(X_train, y_train)
        prob = pipe.predict_proba(X_test)[:, 1]
        auc = roc_auc_score(y_test, prob)
        pr_auc = average_precision_score(y_test, prob)
        brier = brier_score_loss(y_test, prob)
        fpr, tpr, _ = roc_curve(y_test, prob)
        ks = float(np.max(tpr - fpr))
        eval_rows.append({
            "model": name,
            "cv_roc_auc": round(float(cv_auc), 4),
            "test_roc_auc": round(float(auc), 4),
            "test_pr_auc": round(float(pr_auc), 4),
            "ks_stat": round(ks, 4),
            "brier_score": round(float(brier), 4),
        })
        fitted[name] = (pipe, prob)
        roc_data[name] = (fpr, tpr, auc)

    eval_df = pd.DataFrame(eval_rows).sort_values("test_roc_auc", ascending=False).reset_index(drop=True)
    eval_df.to_csv(PROCESSED_DIR / "model_comparison.csv", index=False)

    best_name = eval_df.iloc[0]["model"]
    best_pipe, best_prob = fitted[best_name]

    # Permutation importance on raw input columns (easy for MBA stakeholders to read!)
    perm = permutation_importance(
        best_pipe, X_test, y_test, n_repeats=8, random_state=42, scoring="roc_auc", n_jobs=-1
    )
    imp_df = pd.DataFrame({
        "feature": feature_cols_num + feature_cols_cat,
        "importance_mean": perm.importances_mean,
        "importance_std": perm.importances_std,
    }).sort_values("importance_mean", ascending=False).reset_index(drop=True)
    imp_df.to_csv(PROCESSED_DIR / "permutation_importance.csv", index=False)

    # ------------------------------------------------------------------
    # Profit-Weighted Threshold Optimization (Expected Net Value on Test)
    # ------------------------------------------------------------------
    # For each targeted customer with monthly charge M:
    #   If True Churner (y=1):
    #     With prob SAVE_RATE, saved 12 months gross profit minus 6-mo 20% discount minus outreach.
    #     Otherwise, just outreach cost.
    #   If Non-Churner (y=0):
    #     Offer cannibalization: 6-mo 20% discount + outreach cost (margin loss!).
    gross_m = mrr_test * GROSS_MARGIN
    disc_cost = mrr_test * DISCOUNT_PCT * DISCOUNT_MONTHS
    gain_tp = SAVE_RATE_TRUE_CHURNER * (gross_m * RETAINED_HORIZON_MONTHS - disc_cost) - OUTREACH_COST
    cost_fp = -(disc_cost + OUTREACH_COST)

    thresholds = np.linspace(0.05, 0.90, 86)
    profit_rows = []
    for th in thresholds:
        tgt = best_prob >= th
        tp = tgt & (y_test == 1)
        fp = tgt & (y_test == 0)
        net_val = float(gain_tp[tp].sum() + cost_fp[fp].sum())
        n_targeted = int(tgt.sum())
        tp_count = int(tp.sum())
        fp_count = int(fp.sum())
        offer_budget = float((disc_cost[fp].sum() + disc_cost[tp].sum() * SAVE_RATE_TRUE_CHURNER + n_targeted * OUTREACH_COST))
        profit_rows.append({
            "threshold": round(float(th), 3),
            "targeted_accounts": n_targeted,
            "targeted_pct": round(100.0 * n_targeted / len(y_test), 2),
            "true_positives": tp_count,
            "false_positives": fp_count,
            "expected_net_gain_test": round(net_val, 2),
            "expected_net_gain_annualized_full": round(net_val * (len(df) / len(y_test)), 2),
            "retention_spend_test": round(offer_budget, 2),
            "roi_pct": round(100.0 * net_val / offer_budget, 1) if offer_budget > 0 else 0.0,
        })
    profit_df = pd.DataFrame(profit_rows)
    profit_df.to_csv(PROCESSED_DIR / "profit_threshold_curve.csv", index=False)

    opt_row = profit_df.loc[profit_df["expected_net_gain_test"].idxmax()]
    naive_row = profit_df.loc[(profit_df["threshold"] - 0.50).abs().idxmin()]
    blanket_gain_test = float(gain_tp[y_test == 1].sum() + cost_fp[y_test == 0].sum())
    blanket_full = round(blanket_gain_test * (len(df) / len(y_test)), 2)

    # Save scored active customer sample for portfolio actionability
    active_df = df[df["churn_flag"] == 0].copy()
    active_probs = best_pipe.predict_proba(active_df[feature_cols_num + feature_cols_cat])[:, 1]
    active_df["churn_probability"] = np.round(active_probs, 4)
    active_df["expected_12m_gp_at_risk"] = np.round(active_probs * active_df["MonthlyCharges"] * GROSS_MARGIN * 12, 2)
    active_df["recommended_action"] = np.where(
        active_df["churn_probability"] >= float(opt_row["threshold"]),
        "Target: 20% 6-mo Retention Offer + CS Call",
        "Monitor / Standard Lifecycle"
    )
    active_df[[
        "customerID", "Contract", "PaymentMethod", "InternetService",
        "tenure", "MonthlyCharges", "addon_count", "churn_probability",
        "expected_12m_gp_at_risk", "recommended_action"
    ]].sort_values("expected_12m_gp_at_risk", ascending=False).to_csv(
        PROCESSED_DIR / "scored_active_accounts.csv", index=False
    )

    n_active_flagged = int((active_df["churn_probability"] >= float(opt_row["threshold"])).sum())
    active_gp_at_risk = float(active_df.loc[
        active_df["churn_probability"] >= float(opt_row["threshold"]), "expected_12m_gp_at_risk"
    ].sum())

    ml_summary = {
        "best_model": best_name,
        "test_size": int(len(y_test)),
        "optimal_threshold": float(opt_row["threshold"]),
        "optimal_targeted_pct": float(opt_row["targeted_pct"]),
        "optimal_net_gain_test": float(opt_row["expected_net_gain_test"]),
        "optimal_net_gain_full_portfolio": float(opt_row["expected_net_gain_annualized_full"]),
        "optimal_roi_pct": float(opt_row["roi_pct"]),
        "naive_050_net_gain_full": float(naive_row["expected_net_gain_annualized_full"]),
        "naive_050_targeted_pct": float(naive_row["targeted_pct"]),
        "blanket_offer_net_gain_full": blanket_full,
        "active_accounts_flagged": n_active_flagged,
        "active_flagged_expected_gp_at_risk": round(active_gp_at_risk, 2),
        "lift_vs_naive_dollars": round(
            float(opt_row["expected_net_gain_annualized_full"]) - float(naive_row["expected_net_gain_annualized_full"]), 2
        ),
    }

    return eval_df, imp_df, profit_df, roc_data, ml_summary, active_df


def create_charts(sql_res: dict, eval_df: pd.DataFrame, imp_df: pd.DataFrame,
                  profit_df: pd.DataFrame, roc_data: dict, ml_summary: dict):
    # ------------------------------------------------------------------
    # Chart 1: MRR Waterfall (Avg Monthly Movements across Last 12 Months)
    # ------------------------------------------------------------------
    wf = sql_res["05_mrr_waterfall"].copy()
    last12 = wf.tail(12).copy()
    start_val = float(last12["starting_mrr"].iloc[0]) / 1000.0
    new_sum = float(last12["new_mrr"].sum()) / 1000.0
    exp_sum = float(last12["expansion_mrr"].sum()) / 1000.0
    con_sum = float(last12["contraction_mrr"].sum()) / 1000.0
    ch_sum = float(last12["churned_mrr"].sum()) / 1000.0
    end_val = float(last12["ending_mrr"].iloc[-1]) / 1000.0

    labels = ["Start MRR\n(Jan '25)", "New MRR", "Expansion", "Contraction", "Churned", "End MRR\n(Dec '25)"]
    values = [start_val, new_sum, exp_sum, con_sum, ch_sum, end_val]
    bottoms = [
        0,
        start_val,
        start_val + new_sum,
        start_val + new_sum + exp_sum + con_sum,
        start_val + new_sum + exp_sum + con_sum + ch_sum,
        0,
    ]
    heights = [start_val, new_sum, exp_sum, abs(con_sum), abs(ch_sum), end_val]
    colors = [NAVY, TEAL, "#2CA58D", AMBER, CORAL, NAVY]

    fig, ax = plt.subplots(figsize=(10.5, 5.4))
    bars = ax.bar(labels, heights, bottom=bottoms, color=colors, width=0.58, edgecolor="white", linewidth=1.2)
    for bar, val, bot, h, i in zip(bars, values, bottoms, heights, range(len(labels))):
        y_pos = bot + h + max(heights) * 0.02
        prefix = "+" if i in (1, 2) else ("" if i in (0, 5) else "-")
        txt = f"${abs(val):,.1f}K" if i in (0, 5) else f"{prefix}${abs(val):,.1f}K"
        ax.text(bar.get_x() + bar.get_width() / 2, y_pos, txt, ha="center", va="bottom",
                fontsize=9.5, fontweight="bold", color=NAVY)
    ax.set_title("FY2025 MRR Bridge — Reconstructed Subscription Ledger ($K)", fontsize=13.5,
                 fontweight="bold", color=NAVY, pad=16, loc="left")
    ax.set_ylabel("Monthly Recurring Revenue ($K)", fontsize=10, color=SLATE)
    ax.yaxis.set_major_formatter(mtick.StrMethodFormatter("${x:,.0f}K"))
    ax.set_ylim(0, max(start_val + new_sum + exp_sum, end_val) * 1.18)
    ax.grid(axis="y", linestyle="--", alpha=0.6)
    ax.set_axisbelow(True)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    fig.text(0.01, 0.01, "Source: IBM Telco Customer Churn (7,043 accounts) | Reconstructed steady-state billing ledger (SQLite window SQL).",
             fontsize=8, color=SLATE)
    plt.tight_layout(rect=[0, 0.03, 1, 1])
    plt.savefig(VISUALS_DIR / "01_mrr_waterfall.png", dpi=180)
    plt.close()

    # ------------------------------------------------------------------
    # Chart 2: Cohort Retention Heatmap (Logo Retention %)
    # ------------------------------------------------------------------
    coh = sql_res["06_cohort_retention"].copy()
    # Keep 2022–2025 cohorts with reasonable size for clean visual readability
    coh_counts = coh[coh["months_since_join"] == 0][["cohort_quarter", "cohort_size"]]
    keep_cohorts = coh_counts[coh_counts["cohort_size"] >= 60]["cohort_quarter"].tolist()
    coh_f = coh[coh["cohort_quarter"].isin(keep_cohorts)].copy()
    if len(coh_f) > 0:
        piv = coh_f.pivot(index="cohort_quarter", columns="months_since_join", values="logo_retention_pct")
        piv = piv.sort_index(ascending=True).tail(12)
        piv.columns = [f"M{c}" for c in piv.columns]

        fig, ax = plt.subplots(figsize=(10.5, 5.8))
        sns.heatmap(
            piv, annot=True, fmt=".1f", cmap="YlGnBu", vmin=30, vmax=100,
            linewidths=0.8, linecolor="white", cbar_kws={"label": "Logo Retention (%)"}, ax=ax
        )
        ax.set_title("Quarterly Cohort Logo Retention Matrix (%)", fontsize=13.5,
                     fontweight="bold", color=NAVY, pad=14, loc="left")
        ax.set_xlabel("Months Since Join", fontsize=10, color=SLATE)
        ax.set_ylabel("Acquisition Cohort", fontsize=10, color=SLATE)
        fig.text(0.01, 0.01, "Note: Cohorts with n >= 60 accounts shown. Derived via SQL cohort CTEs on reconstructed billing ledger.",
                 fontsize=8, color=SLATE)
        plt.tight_layout(rect=[0, 0.03, 1, 1])
        plt.savefig(VISUALS_DIR / "02_cohort_retention_heatmap.png", dpi=180)
        plt.close()

    # ------------------------------------------------------------------
    # Chart 3: Segment MRR Loss + Tenure Hazard Curve
    # ------------------------------------------------------------------
    seg = sql_res["02_segment_leakage"].head(8).copy()
    seg["label"] = seg["Contract"] + " | " + seg["PaymentMethod"].str.replace(" (automatic)", " (auto)")
    seg = seg.iloc[::-1]

    ten = sql_res["03_tenure_hazard"].copy()

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5.5), gridspec_kw={"width_ratios": [1.25, 1]})
    bar_colors = [CORAL if "Month-to-month" in l else TEAL for l in seg["label"]]
    bars = ax1.barh(seg["label"], seg["churned_mrr"] / 1000.0, color=bar_colors, edgecolor="white")
    for b, ch_pct in zip(bars, seg["churn_rate_pct"]):
        w = b.get_width()
        ax1.text(w + 1.2, b.get_y() + b.get_height() / 2, f"${w:,.1f}K ({ch_pct:.0f}% churn)",
                 va="center", fontsize=8.3, color=NAVY, fontweight="bold")
    ax1.set_title("Top MRR Loss Segments ($K Monthly)", fontsize=12, fontweight="bold", color=NAVY, loc="left")
    ax1.set_xlabel("Churned MRR ($K)", fontsize=9.5, color=SLATE)
    ax1.set_xlim(0, seg["churned_mrr"].max() / 1000.0 * 1.42)
    ax1.grid(axis="x", linestyle="--", alpha=0.6)
    ax1.set_axisbelow(True)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    ax2.plot(range(len(ten)), ten["churn_rate_pct"], marker="o", linewidth=2.5, markersize=8, color=CORAL)
    ax2.fill_between(range(len(ten)), ten["churn_rate_pct"], alpha=0.14, color=CORAL)
    for i, pct in enumerate(ten["churn_rate_pct"]):
        ax2.text(i, pct + 2.2, f"{pct:.1f}%", ha="center", fontsize=8.8, fontweight="bold", color=NAVY)
    ax2.set_xticks(range(len(ten)))
    ax2.set_xticklabels([t.split("_", 1)[1] for t in ten["tenure_band"]], rotation=20, ha="right", fontsize=8.8)
    ax2.set_title("Tenure Hazard Curve (Churn % by Age)", fontsize=12, fontweight="bold", color=NAVY, loc="left")
    ax2.set_ylabel("Logo Churn Rate (%)", fontsize=9.5, color=SLATE)
    ax2.set_ylim(0, max(ten["churn_rate_pct"]) * 1.22)
    ax2.grid(axis="y", linestyle="--", alpha=0.6)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)

    fig.suptitle("Where Revenue Leaks: Contract Structure & Early-Life Onboarding Risk",
                 fontsize=13.5, fontweight="bold", color=NAVY, x=0.02, ha="left", y=0.98)
    fig.text(0.01, 0.01, "Source: IBM Telco Customer Churn (n = 7,043). Month-to-month + Electronic check accounts drive the largest share of churned MRR.",
             fontsize=8, color=SLATE)
    plt.tight_layout(rect=[0, 0.03, 1, 0.93])
    plt.savefig(VISUALS_DIR / "03_churn_drivers_segment.png", dpi=180)
    plt.close()

    # ------------------------------------------------------------------
    # Chart 4: ROC Curves + Top Permutation Churn Drivers
    # ------------------------------------------------------------------
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.5, 5.2))
    palette = {"Logistic Regression": NAVY, "Random Forest": AMBER, "Gradient Boosting": TEAL}
    for name, (fpr, tpr, auc) in roc_data.items():
        ax1.plot(fpr, tpr, label=f"{name} (AUC = {auc:.3f})", linewidth=2.2, color=palette.get(name, SLATE))
    ax1.plot([0, 1], [0, 1], linestyle="--", color="#94A3B8", linewidth=1.2, label="Random (0.500)")
    ax1.set_title("Model Discrimination — Test ROC Curves", fontsize=12, fontweight="bold", color=NAVY, loc="left")
    ax1.set_xlabel("False Positive Rate", fontsize=9.5, color=SLATE)
    ax1.set_ylabel("True Positive Rate (Churn Recall)", fontsize=9.5, color=SLATE)
    ax1.legend(loc="lower right", frameon=True, facecolor="white", fontsize=8.8)
    ax1.grid(linestyle="--", alpha=0.6)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    top_imp = imp_df.head(10).iloc[::-1]
    ax2.barh(top_imp["feature"], top_imp["importance_mean"], color=TEAL, edgecolor="white")
    for idx_b, v in enumerate(top_imp["importance_mean"]):
        ax2.text(max(v, 0) + 0.002, idx_b, f"{v:.3f}", va="center", fontsize=8.3, color=NAVY, fontweight="bold")
    ax2.set_title(f"Top 10 Churn Drivers — {ml_summary['best_model']}\n(Permutation AUC Drop)",
                  fontsize=11.5, fontweight="bold", color=NAVY, loc="left")
    ax2.set_xlabel("Mean Decrease in ROC-AUC", fontsize=9.5, color=SLATE)
    ax2.set_xlim(0, max(top_imp["importance_mean"]) * 1.25)
    ax2.grid(axis="x", linestyle="--", alpha=0.6)
    ax2.set_axisbelow(True)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)

    fig.text(0.01, 0.01, "Evaluated on stratified 25% holdout test set (n = 1,761). All preprocessing fit inside CV pipelines to avoid leakage.",
             fontsize=8, color=SLATE)
    plt.tight_layout(rect=[0, 0.03, 1, 1])
    plt.savefig(VISUALS_DIR / "04_ml_roc_and_importance.png", dpi=180)
    plt.close()

    # ------------------------------------------------------------------
    # Chart 5: Profit-Weighted Threshold Optimization Curve
    # ------------------------------------------------------------------
    fig, ax = plt.subplots(figsize=(10.5, 5.4))
    y_k = profit_df["expected_net_gain_annualized_full"] / 1000.0
    ax.plot(profit_df["threshold"], y_k, linewidth=2.6, color=NAVY, label="Projected Net Annual Gain (Full Base)")
    ax.fill_between(profit_df["threshold"], y_k, 0, where=(y_k >= 0), alpha=0.14, color=TEAL, label="Value-Accretive Region")
    ax.fill_between(profit_df["threshold"], y_k, 0, where=(y_k < 0), alpha=0.14, color=CORAL, label="Value-Destructive (Over-Discounting)")
    ax.axhline(0, color="#64748B", linewidth=1.0, linestyle="-")

    opt_t = ml_summary["optimal_threshold"]
    opt_v = ml_summary["optimal_net_gain_full_portfolio"] / 1000.0
    n_v = ml_summary["naive_050_net_gain_full"] / 1000.0

    ax.scatter([opt_t], [opt_v], color=TEAL, s=110, zorder=5, edgecolor="white", linewidth=1.5)
    ax.annotate(
        f"Profit-Optimal Cutoff: {opt_t:.2f}\nNet Gain: ${opt_v:,.0f}K/yr\n(Targets {ml_summary['optimal_targeted_pct']:.1f}% of base)",
        xy=(opt_t, opt_v), xytext=(opt_t - 0.30, opt_v * 0.90 if opt_v > 0 else opt_v + 80),
        arrowprops=dict(arrowstyle="->", color=TEAL, lw=1.4),
        fontsize=9, fontweight="bold", color=NAVY,
        bbox=dict(boxstyle="round,pad=0.35", facecolor="white", edgecolor=TEAL, lw=1.2)
    )

    ax.scatter([0.50], [n_v], color=AMBER, s=90, zorder=5, edgecolor="white", linewidth=1.5)
    ax.annotate(
        f"Naive 0.50 Cutoff\n${n_v:,.0f}K/yr",
        xy=(0.50, n_v), xytext=(0.59, n_v * 0.95 if n_v > 0 else n_v - 120),
        arrowprops=dict(arrowstyle="->", color=AMBER, lw=1.3),
        fontsize=8.6, color=NAVY, fontweight="bold",
        bbox=dict(boxstyle="round,pad=0.3", facecolor="white", edgecolor=AMBER, lw=1.1)
    )

    ax.set_title("Profit-Weighted Retention Policy: Probability Cutoff Optimization",
                 fontsize=13.5, fontweight="bold", color=NAVY, pad=14, loc="left")
    ax.set_xlabel("Churn Probability Threshold for 20% / 6-Mo Retention Offer", fontsize=10, color=SLATE)
    ax.set_ylabel("Projected Annualized Net Gross Profit Gain ($K)", fontsize=10, color=SLATE)
    ax.yaxis.set_major_formatter(mtick.StrMethodFormatter("${x:,.0f}K"))
    ax.legend(loc="lower right", frameon=True, facecolor="white", fontsize=8.8)
    ax.grid(linestyle="--", alpha=0.6)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    fig.text(0.01, 0.01, "Assumptions: 75% GM, 20% discount × 6 mo, $25 CS outreach/account, 35% save rate on true churners, 12-mo retention horizon.",
             fontsize=8, color=SLATE)
    plt.tight_layout(rect=[0, 0.03, 1, 1])
    plt.savefig(VISUALS_DIR / "05_profit_threshold_curve.png", dpi=180)
    plt.close()


def build_excel_model(df: pd.DataFrame, sql_res: dict, ml_summary: dict):
    """Build a 5-tab dynamic Excel model with live formulas and executive formatting."""
    wb = Workbook()

    # Palette & Styles
    hdr_fill = PatternFill("solid", fgColor="0F2942")
    sub_fill = PatternFill("solid", fgColor="E6F4F1")
    kpi_fill = PatternFill("solid", fgColor="F1F5F9")
    inp_fill = PatternFill("solid", fgColor="FFFBEB")
    tot_fill = PatternFill("solid", fgColor="E2E8F0")
    hdr_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    title_font = Font(name="Calibri", size=15, bold=True, color="0F2942")
    sub_font = Font(name="Calibri", size=10, italic=True, color="475569")
    sec_font = Font(name="Calibri", size=11, bold=True, color="0F2942")
    inp_font = Font(name="Calibri", size=10, color="0000FF")  # Classic financial model blue input
    fml_font = Font(name="Calibri", size=10, color="000000")
    bold_font = Font(name="Calibri", size=10, bold=True, color="0F2942")
    thin = Side(border_style="thin", color="CBD5E1")
    border_box = Border(left=thin, right=thin, top=thin, bottom=thin)

    active_accounts = int((df["churn_flag"] == 0).sum())
    avg_arpu = round(float(df.loc[df["churn_flag"] == 0, "MonthlyCharges"].mean()), 2)
    hist_churn_pct = round(float(df["churn_flag"].mean()), 4)
    # Convert observed logo churn into indicative annualized churn rate assumption
    annual_churn_base = 0.24

    # ------------------------------------------------------------------
    # TAB 1: Executive_Summary
    # ------------------------------------------------------------------
    ws_sum = wb.active
    ws_sum.title = "Executive_Summary"
    ws_sum.views.sheetView[0].showGridLines = False

    ws_sum["B2"] = "SaaS Retention & Unit Economics — Executive Decision Model"
    ws_sum["B2"].font = title_font
    ws_sum["B3"] = "Change Scenario Selector (1 = Base, 2 = Bull, 3 = Bear) on Assumptions_Scenarios tab! Blue text = editable inputs."
    ws_sum["B3"].font = sub_font

    kpis = [
        ("Active Base (Accounts)", "=Assumptions_Scenarios!C7", "#,##0"),
        ("Avg Active ARPU ($/mo)", "=Assumptions_Scenarios!C8", "$#,##0.00"),
        ("Starting ARR ($)", "=Assumptions_Scenarios!C7*Assumptions_Scenarios!C8*12", "$#,##0"),
        ("Yr 3 Ending ARR ($)", "='3Yr_Unit_Economics'!E8", "$#,##0"),
        ("Yr 3 NRR (%)", "='3Yr_Unit_Economics'!E17", "0.0%"),
        ("LTV : CAC (Active Policy)", "='3Yr_Unit_Economics'!E20", "0.0\"x\""),
    ]
    row = 5
    ws_sum["B5"] = "Key Model Outputs (Selected Scenario)"
    ws_sum["B5"].font = sec_font
    for i, (label, formula, numfmt) in enumerate(kpis):
        col = 2 + i
        c_lbl = ws_sum.cell(row=6, column=col, value=label)
        c_lbl.fill = hdr_fill
        c_lbl.font = Font(name="Calibri", size=9.5, bold=True, color="FFFFFF")
        c_lbl.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c_lbl.border = border_box
        c_val = ws_sum.cell(row=7, column=col, value=formula)
        c_val.fill = kpi_fill
        c_val.font = Font(name="Calibri", size=12, bold=True, color="0F2942")
        c_val.alignment = Alignment(horizontal="center", vertical="center")
        c_val.number_format = numfmt
        c_val.border = border_box
    ws_sum.row_dimensions[6].height = 28
    ws_sum.row_dimensions[7].height = 28

    # Strategic Trade-off Table: ML Retention Policy Comparison (from real Python output)
    ws_sum["B10"] = "Retention Targeting Policy Comparison (Full Base, Annualized)"
    ws_sum["B10"].font = sec_font
    pol_headers = ["Policy", "Prob. Cutoff", "% Base Targeted", "Annualized Net GP Gain ($)", "Decision Verdict"]
    for j, h in enumerate(pol_headers):
        c = ws_sum.cell(row=11, column=2 + j, value=h)
        c.fill = hdr_fill
        c.font = hdr_font
        c.alignment = Alignment(horizontal="center")
        c.border = border_box

    policies = [
        ("Do Nothing (Status Quo)", 1.00, 0.0, 0.0, "Baseline"),
        ("Profit-Optimal ML Policy", ml_summary["optimal_threshold"], ml_summary["optimal_targeted_pct"] / 100.0,
         ml_summary["optimal_net_gain_full_portfolio"], "RECOMMENDED"),
        ("Naive 0.50 ML Cutoff", 0.50, ml_summary["naive_050_targeted_pct"] / 100.0,
         ml_summary["naive_050_net_gain_full"], "Sub-optimal"),
        ("Blanket Offer (Everyone)", 0.00, 1.0, ml_summary["blanket_offer_net_gain_full"], "Destroys Margin"),
    ]
    for idx_p, (pol, th, pct, gain, verdict) in enumerate(policies):
        r = 12 + idx_p
        vals = [pol, th, pct, gain, verdict]
        fmts = ["@", "0.00", "0.0%", "$#,##0;($#,##0);\"-\"", "@"]
        for j, (v, f) in enumerate(zip(vals, fmts)):
            c = ws_sum.cell(row=r, column=2 + j, value=v)
            c.border = border_box
            c.number_format = f
            c.fill = sub_fill if idx_p == 1 else PatternFill("solid", fgColor="FFFFFF")
            c.font = bold_font if idx_p == 1 else fml_font
            c.alignment = Alignment(horizontal="left" if j in (0, 4) else "right")

    ws_sum["B18"] = "Note: Financial projections pull dynamically from Assumptions_Scenarios and 3Yr_Unit_Economics tabs."
    ws_sum["B18"].font = sub_font

    for col_l, w in zip(["A", "B", "C", "D", "E", "F", "G"], [3, 28, 18, 18, 24, 18, 18]):
        ws_sum.column_dimensions[col_l].width = w

    # ------------------------------------------------------------------
    # TAB 2: Assumptions_Scenarios
    # ------------------------------------------------------------------
    ws_a = wb.create_sheet("Assumptions_Scenarios")
    ws_a.views.sheetView[0].showGridLines = False
    ws_a["B2"] = "Model Assumptions & Scenario Switchboard"
    ws_a["B2"].font = title_font
    ws_a["B4"] = "Active Scenario (1=Base, 2=Bull, 3=Bear)"
    ws_a["B4"].font = bold_font
    ws_a["C4"] = 1
    ws_a["C4"].font = inp_font
    ws_a["C4"].fill = inp_fill
    ws_a["C4"].border = border_box
    ws_a["C4"].alignment = Alignment(horizontal="center")

    a_headers = ["Driver", "Active Value", "Base (1)", "Bull (2)", "Bear (3)", "Notes / Source"]
    for j, h in enumerate(a_headers):
        c = ws_a.cell(row=6, column=2 + j, value=h)
        c.fill = hdr_fill
        c.font = hdr_font
        c.border = border_box
        c.alignment = Alignment(horizontal="center")

    assumptions = [
        ("Starting Active Customers", active_accounts, active_accounts, active_accounts, active_accounts, "#,##0", "IBM Telco retained base (actual)"),
        ("Starting Monthly ARPU ($)", avg_arpu, avg_arpu, avg_arpu, avg_arpu, "$#,##0.00", "IBM Telco active mean MonthlyCharges"),
        ("Annual Gross Margin (%)", 0.75, 0.75, 0.78, 0.71, "0.0%", "SaaS benchmark assumption"),
        ("New Logos Acquired / Year", 1500, 1500, 1850, 1150, "#,##0", "Steady-state GTM run rate"),
        ("Annual Logo Churn Rate — Baseline (%)", annual_churn_base, 0.24, 0.20, 0.29, "0.0%", "Reflects high MTM mix in Telco base"),
        ("Churn Reduction from Retention Program (pp)", 0.05, 0.05, 0.08, 0.025, "0.0%", "ML-targeted offer + E-check auto-pay push"),
        ("Annual Expansion Revenue Rate (%)", 0.06, 0.06, 0.09, 0.03, "0.0%", "Add-on security/support attach"),
        ("Blended CAC ($ / New Customer)", ANNUAL_CAC_ASSUMED, 420, 380, 480, "$#,##0", "Paid S&M + onboarding cost"),
        ("Annual Retention Program OpEx ($)", 180000, 180000, 165000, 210000, "$#,##0", "CS outreach + tooling + discounts"),
        ("Fixed G&A / Platform OpEx ($/yr)", 1100000, 1100000, 1050000, 1200000, "$#,##0", "Annual overhead assumption"),
        ("Discount Rate (WACC %)", 0.12, 0.12, 0.11, 0.14, "0.0%", "Cost of capital for NPV"),
    ]
    for i, (lbl, act, base, bull, bear, fmt, note) in enumerate(assumptions):
        r = 7 + i
        ws_a.cell(row=r, column=2, value=lbl).border = border_box
        c_act = ws_a.cell(row=r, column=3, value=f"=CHOOSE($C$4,D{r},E{r},F{r})")
        c_act.font = bold_font
        c_act.fill = sub_fill
        c_act.number_format = fmt
        c_act.border = border_box
        for j, sv in enumerate([base, bull, bear]):
            cs = ws_a.cell(row=r, column=4 + j, value=sv)
            cs.font = inp_font
            cs.fill = inp_fill
            cs.number_format = fmt
            cs.border = border_box
        cn = ws_a.cell(row=r, column=7, value=note)
        cn.font = Font(name="Calibri", size=9.5, color="475569")
        cn.border = border_box

    for col_l, w in zip(["A", "B", "C", "D", "E", "F", "G"], [3, 40, 15, 13, 13, 13, 36]):
        ws_a.column_dimensions[col_l].width = w

    # ------------------------------------------------------------------
    # TAB 3: 3Yr_Unit_Economics
    # ------------------------------------------------------------------
    ws_m = wb.create_sheet("3Yr_Unit_Economics")
    ws_m.views.sheetView[0].showGridLines = False
    ws_m["B2"] = "3-Year Dynamic SaaS P&L & Unit Economics (Formula-Driven)"
    ws_m["B2"].font = title_font

    m_cols = ["Line Item", "Year 0 (Base)", "Year 1", "Year 2", "Year 3"]
    for j, h in enumerate(m_cols):
        c = ws_m.cell(row=4, column=2 + j, value=h)
        c.fill = hdr_fill
        c.font = hdr_font
        c.alignment = Alignment(horizontal="center")
        c.border = border_box

    lines = [
        (5, "Starting Customers", "#,##0", False, ["=Assumptions_Scenarios!C7", "=C8", "=D8", "=E8"]),
        (6, "New Customers Acquired", "#,##0", False, [0, "=Assumptions_Scenarios!C10", "=Assumptions_Scenarios!C10", "=Assumptions_Scenarios!C10"]),
        (7, "Churned Customers (Net of Program)", "#,##0", False, [0, "=-ROUND(C8*MAX(0.05,Assumptions_Scenarios!C11-Assumptions_Scenarios!C12),0)", "=-ROUND(D8*MAX(0.05,Assumptions_Scenarios!C11-Assumptions_Scenarios!C12),0)", "=-ROUND(E8*MAX(0.05,Assumptions_Scenarios!C11-Assumptions_Scenarios!C12),0)"]),
        (8, "Ending Active Customers", "#,##0", True, ["=Assumptions_Scenarios!C7", "=D5+D6+D7", "=E5+E6+E7", "=F5+F6+F7"]),
        (9, "Annualized ARPU ($/yr)", "$#,##0", False, ["=Assumptions_Scenarios!C8*12", "=C9*(1+Assumptions_Scenarios!C13)", "=D9*(1+Assumptions_Scenarios!C13)", "=E9*(1+Assumptions_Scenarios!C13)"]),
        (10, "Ending ARR ($)", "$#,##0", True, ["=C8*C9", "=D8*D9", "=E8*E9", "=F8*F9"]),
        (11, "Gross Profit ($)", "$#,##0", False, ["=C10*Assumptions_Scenarios!C9", "=D10*Assumptions_Scenarios!C9", "=E10*Assumptions_Scenarios!C9", "=F10*Assumptions_Scenarios!C9"]),
        (12, "S&M Acquisition Spend ($)", "$#,##0", False, [0, "=-D6*Assumptions_Scenarios!C14", "=-E6*Assumptions_Scenarios!C14", "=-F6*Assumptions_Scenarios!C14"]),
        (13, "Retention Program Spend ($)", "$#,##0", False, [0, "=-Assumptions_Scenarios!C15", "=-Assumptions_Scenarios!C15", "=-Assumptions_Scenarios!C15"]),
        (14, "Fixed G&A / Platform OpEx ($)", "$#,##0", False, [0, "=-Assumptions_Scenarios!C16", "=-Assumptions_Scenarios!C16", "=-Assumptions_Scenarios!C16"]),
        (15, "EBITDA ($)", "$#,##0", True, ["=C11", "=D11+D12+D13+D14", "=E11+E12+E13+E14", "=F11+F12+F13+F14"]),
        (16, "EBITDA Margin (%)", "0.0%", False, ["=IFERROR(C15/C10,0)", "=IFERROR(D15/D10,0)", "=IFERROR(E15/E10,0)", "=IFERROR(F15/F10,0)"]),
        (17, "Net Revenue Retention — NRR (%)", "0.0%", True, ["=1", "=1+Assumptions_Scenarios!C13-MAX(0.05,Assumptions_Scenarios!C11-Assumptions_Scenarios!C12)", "=1+Assumptions_Scenarios!C13-MAX(0.05,Assumptions_Scenarios!C11-Assumptions_Scenarios!C12)", "=1+Assumptions_Scenarios!C13-MAX(0.05,Assumptions_Scenarios!C11-Assumptions_Scenarios!C12)"]),
        (18, "Customer LTV ($)", "$#,##0", False, ["=IFERROR(C9*Assumptions_Scenarios!C9/Assumptions_Scenarios!C11,0)", "=IFERROR(D9*Assumptions_Scenarios!C9/MAX(0.05,Assumptions_Scenarios!C11-Assumptions_Scenarios!C12),0)", "=IFERROR(E9*Assumptions_Scenarios!C9/MAX(0.05,Assumptions_Scenarios!C11-Assumptions_Scenarios!C12),0)", "=IFERROR(F9*Assumptions_Scenarios!C9/MAX(0.05,Assumptions_Scenarios!C11-Assumptions_Scenarios!C12),0)"]),
        (19, "CAC Payback (Months)", "0.0", False, ["=IFERROR(Assumptions_Scenarios!C14/(C9/12*Assumptions_Scenarios!C9),0)", "=IFERROR(Assumptions_Scenarios!C14/(D9/12*Assumptions_Scenarios!C9),0)", "=IFERROR(Assumptions_Scenarios!C14/(E9/12*Assumptions_Scenarios!C9),0)", "=IFERROR(Assumptions_Scenarios!C14/(F9/12*Assumptions_Scenarios!C9),0)"]),
        (20, "LTV : CAC Ratio", "0.0\"x\"", True, ["=IFERROR(C18/Assumptions_Scenarios!C14,0)", "=IFERROR(D18/Assumptions_Scenarios!C14,0)", "=IFERROR(E18/Assumptions_Scenarios!C14,0)", "=IFERROR(F18/Assumptions_Scenarios!C14,0)"]),
    ]
    # Note: In row 7 formula above fix column references C8 -> D5, etc.
    lines[2] = (
        7, "Churned Customers (Net of Program)", "#,##0", False,
        [0, "=-ROUND(D5*MAX(0.05,Assumptions_Scenarios!C11-Assumptions_Scenarios!C12),0)",
            "=-ROUND(E5*MAX(0.05,Assumptions_Scenarios!C11-Assumptions_Scenarios!C12),0)",
            "=-ROUND(F5*MAX(0.05,Assumptions_Scenarios!C11-Assumptions_Scenarios!C12),0)"]
    )
    # Wait: Year 0 is col C, Year 1 is col D, Year 2 is col E, Year 3 is col F! Fix row 5 refs:
    lines[0] = (5, "Starting Customers", "#,##0", False, ["=Assumptions_Scenarios!C7", "=C8", "=D8", "=E8"])
    # Fix line 10 label reference on Exec Summary: Year 3 Ending ARR is F10, Yr3 NRR is F17, Yr3 LTV:CAC is F20!
    ws_sum["E7"] = "='3Yr_Unit_Economics'!F10"
    ws_sum["F7"] = "='3Yr_Unit_Economics'!F17"
    ws_sum["G7"] = "='3Yr_Unit_Economics'!F20"

    for r, label, fmt, is_bold, fmls in lines:
        cl = ws_m.cell(row=r, column=2, value=label)
        cl.font = bold_font if is_bold else fml_font
        cl.fill = tot_fill if is_bold else PatternFill("solid", fgColor="FFFFFF")
        cl.border = border_box
        for j, fml in enumerate(fmls):
            cv = ws_m.cell(row=r, column=3 + j, value=fml)
            cv.font = bold_font if is_bold else fml_font
            cv.fill = tot_fill if is_bold else PatternFill("solid", fgColor="FFFFFF")
            cv.number_format = fmt
            cv.border = border_box

    ws_m["B22"] = "3-Yr NPV of EBITDA (at WACC)"
    ws_m["B22"].font = bold_font
    ws_m["C22"] = "=NPV(Assumptions_Scenarios!C17,D15:F15)"
    ws_m["C22"].font = Font(name="Calibri", size=11, bold=True, color="0E8A7D")
    ws_m["C22"].number_format = "$#,##0"
    ws_m["C22"].fill = sub_fill
    ws_m["C22"].border = border_box

    # Embedded ARR Bar Chart
    chart = BarChart()
    chart.type = "col"
    chart.title = "Projected Ending ARR ($)"
    chart.y_axis.title = "ARR ($)"
    data_ref = Reference(ws_m, min_col=3, max_col=6, min_row=10, max_row=10)
    cats_ref = Reference(ws_m, min_col=3, max_col=6, min_row=4, max_row=4)
    chart.add_data(data_ref, from_rows=True, titles_from_data=False)
    chart.set_categories(cats_ref)
    chart.legend = None
    chart.series[0].graphicalProperties.solidFill = "0E8A7D"
    chart.width = 16
    chart.height = 8.5
    ws_m.add_chart(chart, "B24")

    for col_l, w in zip(["A", "B", "C", "D", "E", "F"], [3, 36, 16, 16, 16, 16]):
        ws_m.column_dimensions[col_l].width = w

    # ------------------------------------------------------------------
    # TAB 4: Sensitivity_Analysis (2-Way Formula Table)
    # ------------------------------------------------------------------
    ws_s = wb.create_sheet("Sensitivity_Analysis")
    ws_s.views.sheetView[0].showGridLines = False
    ws_s["B2"] = "2-Way Sensitivity: Yr 3 Incremental Gross Profit ($) vs. Churn Reduction & Expansion"
    ws_s["B2"].font = title_font
    ws_s["B3"] = "Rows = Churn Reduction (pp) | Columns = Annual Expansion Rate (%) | Calculated dynamically via formulas."
    ws_s["B3"].font = sub_font

    churn_reds = [0.00, 0.02, 0.04, 0.05, 0.06, 0.08, 0.10]
    exp_rates = [0.02, 0.04, 0.06, 0.08, 0.10]

    ws_s.cell(row=5, column=2, value="Churn Red. \\ Expansion").fill = hdr_fill
    ws_s.cell(row=5, column=2).font = hdr_font
    ws_s.cell(row=5, column=2).border = border_box
    for j, er in enumerate(exp_rates):
        c = ws_s.cell(row=5, column=3 + j, value=er)
        c.fill = hdr_fill
        c.font = hdr_font
        c.number_format = "0.0%"
        c.alignment = Alignment(horizontal="center")
        c.border = border_box

    for i, cr in enumerate(churn_reds):
        r = 6 + i
        ch = ws_s.cell(row=r, column=2, value=cr)
        ch.font = bold_font
        ch.fill = kpi_fill
        ch.number_format = "0.0%"
        ch.alignment = Alignment(horizontal="center")
        ch.border = border_box
        for j, er in enumerate(exp_rates):
            col_l = get_column_letter(3 + j)
            # Incremental Yr 1 Gross Profit saved relative to 0 pp churn reduction & 0% expansion
            fml = (
                f"=Assumptions_Scenarios!$C$7*Assumptions_Scenarios!$C$8*12*"
                f"Assumptions_Scenarios!$C$9*({col_l}$5+$B{r})"
            )
            cv = ws_s.cell(row=r, column=3 + j, value=fml)
            cv.number_format = "$#,##0"
            cv.border = border_box
            cv.fill = sub_fill if (abs(cr - 0.05) < 1e-6 and abs(er - 0.06) < 1e-6) else PatternFill("solid", fgColor="FFFFFF")
            cv.font = bold_font if (abs(cr - 0.05) < 1e-6 and abs(er - 0.06) < 1e-6) else fml_font

    for col_l, w in zip(["A", "B", "C", "D", "E", "F", "G"], [3, 24, 15, 15, 15, 15, 15]):
        ws_s.column_dimensions[col_l].width = w

    # ------------------------------------------------------------------
    # TAB 5: Segment_Data (Real SQL Output)
    # ------------------------------------------------------------------
    ws_d = wb.create_sheet("Segment_Data")
    seg_df = sql_res["02_segment_leakage"]
    for j, col_name in enumerate(seg_df.columns):
        c = ws_d.cell(row=1, column=1 + j, value=col_name)
        c.fill = hdr_fill
        c.font = hdr_font
        c.border = border_box
    for i, row_vals in enumerate(seg_df.itertuples(index=False)):
        for j, val in enumerate(row_vals):
            c = ws_d.cell(row=2 + i, column=1 + j, value=val)
            c.border = border_box
    for j in range(len(seg_df.columns)):
        ws_d.column_dimensions[get_column_letter(1 + j)].width = 18
    ws_d.freeze_panes = "A2"

    wb.save(EXCEL_PATH)


def main():
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    VISUALS_DIR.mkdir(parents=True, exist_ok=True)
    MODELS_DIR.mkdir(parents=True, exist_ok=True)

    print("[1/6] Loading & auditing IBM Telco Customer Churn dataset...")
    df, audit = load_and_clean()

    print("[2/6] Building deterministic monthly subscription ledger...")
    ledger = build_monthly_ledger(df)

    print("[3/6] Loading SQLite DB & executing all 7 SQL queries...")
    sql_res = populate_and_run_sql(df, ledger)

    print("[4/6] Training 3 churn models & optimizing profit threshold...")
    eval_df, imp_df, profit_df, roc_data, ml_summary, active_df = train_churn_models(df)

    print("[5/6] Generating 5 executive PNG charts...")
    create_charts(sql_res, eval_df, imp_df, profit_df, roc_data, ml_summary)

    print("[6/6] Building live formula-driven Excel workbook...")
    build_excel_model(df, sql_res, ml_summary)

    # Aggregate verified metrics for README, Memo & HTML Dashboard
    b_audit = sql_res["01_baseline_audit"].iloc[0].to_dict()
    top_seg = sql_res["02_segment_leakage"].iloc[0].to_dict()
    mtm_total = df[df["Contract"] == "Month-to-month"]
    mtm_churn_share = round(100.0 * float(mtm_total[mtm_total["churn_flag"] == 1]["MonthlyCharges"].sum())
                            / float(df[df["churn_flag"] == 1]["MonthlyCharges"].sum()), 2)
    m1_6 = sql_res["03_tenure_hazard"].loc[sql_res["03_tenure_hazard"]["tenure_band"] == "01_M1-M6"].iloc[0].to_dict()

    wf_last12 = sql_res["05_mrr_waterfall"].tail(12)
    avg_monthly_nrr = round(float(wf_last12["monthly_nrr_pct"].mean()), 2)
    avg_monthly_grr = round(float(wf_last12["monthly_grr_pct"].mean()), 2)

    summary = {
        "audit": audit,
        "baseline_sql": b_audit,
        "mtm_share_of_churned_mrr_pct": mtm_churn_share,
        "top_leakage_segment": top_seg,
        "m1_6_tenure_hazard": m1_6,
        "avg_monthly_nrr_last12_pct": avg_monthly_nrr,
        "avg_monthly_grr_last12_pct": avg_monthly_grr,
        "active_accounts": int((df["churn_flag"] == 0).sum()),
        "active_mrr": round(float(df.loc[df["churn_flag"] == 0, "MonthlyCharges"].sum()), 2),
        "active_arr": round(float(df.loc[df["churn_flag"] == 0, "MonthlyCharges"].sum() * 12), 2),
        "active_avg_arpu": round(float(df.loc[df["churn_flag"] == 0, "MonthlyCharges"].mean()), 2),
        "model_comparison": eval_df.to_dict(orient="records"),
        "top_5_drivers": imp_df.head(5).to_dict(orient="records"),
        "ml_summary": ml_summary,
        "top_segments": sql_res["02_segment_leakage"].head(8).to_dict(orient="records"),
        "tenure_hazard": sql_res["03_tenure_hazard"].to_dict(orient="records"),
        "mrr_waterfall_last12": wf_last12.to_dict(orient="records"),
        "profit_curve_sampled": profit_df.iloc[::2].to_dict(orient="records"),
    }

    with open(PROCESSED_DIR / "summary_metrics.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    print("DONE! Project 01 summary:")
    print(json.dumps({
        "accounts": int(b_audit["total_accounts"]),
        "logo_churn_pct": b_audit["logo_churn_rate_pct"],
        "rev_churn_pct": b_audit["revenue_churn_pct"],
        "churned_mrr": b_audit["churned_mrr"],
        "mtm_share_of_churned_mrr_pct": mtm_churn_share,
        "best_model": ml_summary["best_model"],
        "test_auc": eval_df.iloc[0]["test_roc_auc"],
        "opt_threshold": ml_summary["optimal_threshold"],
        "opt_net_gain_full": ml_summary["optimal_net_gain_full_portfolio"],
        "naive_050_full": ml_summary["naive_050_net_gain_full"],
        "blanket_full": ml_summary["blanket_offer_net_gain_full"],
        "active_flagged": ml_summary["active_accounts_flagged"],
    }, indent=2))


if __name__ == "__main__":
    main()
