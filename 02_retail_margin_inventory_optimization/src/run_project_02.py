"""
Project 02: Retail Margin Bridge, Pricing & Inventory Optimization
Reproducible end-to-end pipeline on the normalized 5-table SampleSuperstore dataset:
  1. Load & audit Orders, Product, Customer, People, Returns into SQLite star schema
  2. Execute all 7 SQL queries from sql/retail_analytics.sql
  3. Compute exact FY2014 -> FY2015 Price-Volume-Mix-Cost (PVM) Profit Bridge
  4. Run ABC-XYZ SKU segmentation & Discount-Cap Profit Recovery simulation
  5. Compare 3 demand forecasting methods (Seasonal Naive, Seasonal ETS, Ridge ML)
     on FY2015 holdout using WAPE, Bias, and Stockout vs. Holding Cost
  6. Optimize EOQ & Safety Stock across service levels (85% - 99%) using real ship lead times
  7. Generate 5 executive PNG visuals + 5-tab formula-driven Excel workbook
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
import seaborn as sns
from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from scipy.stats import norm
from sklearn.linear_model import Ridge

ROOT = Path(__file__).resolve().parent.parent
RAW_XLSX = ROOT / "data" / "raw" / "SampleSuperstore.xlsx"
PROCESSED_DIR = ROOT / "data" / "processed"
DB_PATH = PROCESSED_DIR / "retail_ops.db"
SQL_FILE = ROOT / "sql" / "retail_analytics.sql"
VISUALS_DIR = ROOT / "visuals"
MODELS_DIR = ROOT / "models"
EXCEL_PATH = MODELS_DIR / "retail_margin_inventory_model.xlsx"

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

HOLDING_RATE = 0.22        # 22% annual inventory carrying cost (% of unit cost)
ORDER_SETUP_COST = 45.0    # $45 PO processing/receiving cost per replenishment order
STOCKOUT_PENALTY_MULT = 1.35  # lost margin + goodwill cost per unfulfilled unit


def snake(col: str) -> str:
    return col.strip().lower().replace(" ", "_").replace("-", "_")


def load_star_schema():
    sheets = pd.read_excel(RAW_XLSX, sheet_name=None)
    orders = sheets["Orders"].copy()
    product = sheets["Product"].copy()
    customer = sheets["Customer"].copy()
    people = sheets["People"].copy()
    returns = sheets["Returns"].copy()

    orders.columns = [snake(c) for c in orders.columns]
    product.columns = [snake(c) for c in product.columns]
    customer.columns = [snake(c) for c in customer.columns]
    people.columns = [snake(c) for c in people.columns]
    returns.columns = [snake(c) for c in returns.columns]

    orders["order_date"] = pd.to_datetime(orders["order_date"])
    orders["ship_date"] = pd.to_datetime(orders["ship_date"])
    orders["ship_days"] = (orders["ship_date"] - orders["order_date"]).dt.days.clip(lower=0)
    orders["order_year"] = orders["order_date"].dt.year
    orders["order_month"] = orders["order_date"].dt.strftime("%Y-%m")
    orders["implied_cost"] = orders["sales"] - orders["profit"]

    # Deduplicate dimension keys cleanly while reporting audit
    prod_dups = int(product["product_id"].duplicated().sum())
    cust_dups = int(customer["customer_id"].duplicated().sum())
    ret_dups = int(returns["order_id"].duplicated().sum())
    product = product.drop_duplicates("product_id")
    customer = customer.drop_duplicates("customer_id")
    returns = returns.drop_duplicates("order_id")

    audit = {
        "orders_rows": int(len(orders)),
        "product_skus": int(len(product)),
        "customers": int(len(customer)),
        "returns_orders": int(len(returns)),
        "dup_product_ids_removed": prod_dups,
        "dup_customer_ids_removed": cust_dups,
        "dup_return_ids_removed": ret_dups,
        "date_min": orders["order_date"].min().strftime("%Y-%m-%d"),
        "date_max": orders["order_date"].max().strftime("%Y-%m-%d"),
    }
    return orders, product, customer, people, returns, audit


def run_sql_layer(orders, product, customer, people, returns):
    if DB_PATH.exists():
        DB_PATH.unlink()
    conn = sqlite3.connect(DB_PATH)
    # Save ISO strings for clean SQLite compatibility
    o_sql = orders.copy()
    o_sql["order_date"] = o_sql["order_date"].dt.strftime("%Y-%m-%d")
    o_sql["ship_date"] = o_sql["ship_date"].dt.strftime("%Y-%m-%d")
    o_sql.to_sql("orders", conn, index=False, if_exists="replace")
    product.to_sql("product", conn, index=False, if_exists="replace")
    customer.to_sql("customer", conn, index=False, if_exists="replace")
    people.to_sql("people", conn, index=False, if_exists="replace")
    returns.to_sql("returns", conn, index=False, if_exists="replace")
    conn.execute("CREATE INDEX idx_ord_prod ON orders(product_id);")
    conn.execute("CREATE INDEX idx_ord_cust ON orders(customer_id);")
    conn.execute("CREATE INDEX idx_ret_ord ON returns(order_id);")
    conn.commit()

    raw_sql = SQL_FILE.read_text(encoding="utf-8")
    names = [
        "01_baseline_audit",
        "02_discount_bands",
        "03_yoy_category_pvm_inputs",
        "04_subcategory_profit_returns",
        "05_regional_manager_scorecard",
        "06_top15_loss_skus",
        "07_monthly_category_demand",
    ]
    res = {}
    idx = 0
    for stmt in raw_sql.split(";"):
        lines = [ln for ln in stmt.splitlines() if not ln.strip().startswith("--") and ln.strip()]
        if not lines:
            continue
        q = "\n".join(lines)
        nm = names[idx] if idx < len(names) else f"query_{idx+1}"
        out = pd.read_sql_query(q, conn)
        out.to_csv(PROCESSED_DIR / f"sql_{nm}.csv", index=False)
        res[nm] = out
        idx += 1
    conn.close()
    return res


def compute_pvm_bridge(orders, product):
    """Exact FY2014 -> FY2015 Gross Profit Bridge decomposed into Volume, Price/Discount, and Cost/Mix."""
    df = orders.merge(product[["product_id", "category", "sub_category"]], on="product_id", how="left")
    y0, y1 = 2014, 2015
    d0 = df[df["order_year"] == y0].groupby("sub_category").agg(
        u0=("quantity", "sum"), s0=("sales", "sum"), c0=("implied_cost", "sum"), p0=("profit", "sum")
    )
    d1 = df[df["order_year"] == y1].groupby("sub_category").agg(
        u1=("quantity", "sum"), s1=("sales", "sum"), c1=("implied_cost", "sum"), p1=("profit", "sum")
    )
    m = d0.join(d1, how="outer").fillna(0.0)

    # Exact sub-category-level unit economics (where u0 > 0)
    total_p0 = float(m["p0"].sum())
    total_p1 = float(m["p1"].sum())
    total_u0 = float(m["u0"].sum())
    total_u1 = float(m["u1"].sum())
    avg_p0_per_unit = total_p0 / total_u0

    # Aggregate Volume effect (overall growth at prior blended unit margin)
    volume_eff = (total_u1 - total_u0) * avg_p0_per_unit

    # Mix effect: difference between sub-category-weighted margin change and blended growth
    sub_vol_sum = 0.0
    price_eff = 0.0
    cost_eff = 0.0
    for _, r in m.iterrows():
        if r["u0"] > 0 and r["u1"] > 0:
            up0, uc0 = r["s0"] / r["u0"], r["c0"] / r["u0"]
            up1, uc1 = r["s1"] / r["u1"], r["c1"] / r["u1"]
            sub_vol_sum += (r["u1"] - r["u0"]) * (up0 - uc0)
            price_eff += (up1 - up0) * r["u1"]
            cost_eff += -(uc1 - uc0) * r["u1"]
        else:
            # Pure new/discontinued sub-category variance allocated to mix
            sub_vol_sum += r["p1"] - r["p0"]

    mix_eff = sub_vol_sum - volume_eff
    reconciled_p1 = total_p0 + volume_eff + mix_eff + price_eff + cost_eff

    bridge = {
        "base_year": y0,
        "curr_year": y1,
        "fy_base_profit": round(total_p0, 2),
        "volume_effect": round(volume_eff, 2),
        "mix_effect": round(mix_eff, 2),
        "price_discount_effect": round(price_eff, 2),
        "cost_effect": round(cost_eff, 2),
        "fy_curr_profit": round(total_p1, 2),
        "reconcile_diff": round(reconciled_p1 - total_p1, 6),
        "fy_base_sales": round(float(m["s0"].sum()), 2),
        "fy_curr_sales": round(float(m["s1"].sum()), 2),
        "fy_base_margin_pct": round(100.0 * total_p0 / float(m["s0"].sum()), 2),
        "fy_curr_margin_pct": round(100.0 * total_p1 / float(m["s1"].sum()), 2),
    }

    # Discount Cap Scenario: What if max discount were capped at 20% (keeping list price & assuming 10% vol elasticity loss)?
    df["list_price_sales"] = df["sales"] / np.clip(1.0 - df["discount"], 0.05, 1.0)
    capped_results = []
    for cap in [0.10, 0.15, 0.20, 0.25, 0.30, 0.40]:
        over = df["discount"] > cap
        eff_disc = np.minimum(df["discount"], cap)
        # Apply conservative demand elasticity: lose 12% of units on discounted lines per 10pp discount reduction
        disc_cut = np.maximum(df["discount"] - cap, 0.0)
        vol_keep = np.where(over, np.clip(1.0 - 1.2 * disc_cut, 0.55, 1.0), 1.0)
        new_sales = df["list_price_sales"] * (1.0 - eff_disc) * vol_keep
        new_cost = df["implied_cost"] * vol_keep
        new_profit = new_sales - new_cost
        capped_results.append({
            "discount_cap_pct": int(cap * 100),
            "lines_affected": int(over.sum()),
            "pct_lines_affected": round(100.0 * float(over.mean()), 2),
            "projected_sales": round(float(new_sales.sum()), 2),
            "projected_profit": round(float(new_profit.sum()), 2),
            "incremental_profit": round(float(new_profit.sum() - df["profit"].sum()), 2),
            "projected_margin_pct": round(100.0 * float(new_profit.sum() / new_sales.sum()), 2),
        })
    cap_df = pd.DataFrame(capped_results)
    cap_df.to_csv(PROCESSED_DIR / "discount_cap_simulation.csv", index=False)
    return bridge, cap_df


def run_abc_xyz(orders, product):
    """ABC (Revenue Share) x XYZ (Monthly Demand Volatility CV) across all active SKUs."""
    # Monthly SKU quantity matrix across 48 months
    months = pd.period_range(orders["order_date"].min(), orders["order_date"].max(), freq="M").astype(str)
    sku_m = orders.groupby(["product_id", "order_month"])["quantity"].sum().unstack(fill_value=0)
    sku_m = sku_m.reindex(columns=months, fill_value=0)

    sku_tot = orders.groupby("product_id").agg(
        total_sales=("sales", "sum"),
        total_profit=("profit", "sum"),
        total_units=("quantity", "sum"),
        avg_disc=("discount", "mean"),
    ).reset_index()
    sku_tot = sku_tot.merge(product[["product_id", "category", "sub_category", "product_name"]], on="product_id", how="left")
    sku_tot = sku_tot.sort_values("total_sales", ascending=False).reset_index(drop=True)
    sku_tot["cum_sales_pct"] = sku_tot["total_sales"].cumsum() / sku_tot["total_sales"].sum()
    sku_tot["abc"] = np.where(sku_tot["cum_sales_pct"] <= 0.80, "A",
                     np.where(sku_tot["cum_sales_pct"] <= 0.95, "B", "C"))

    mean_m = sku_m.mean(axis=1)
    std_m = sku_m.std(axis=1, ddof=1)
    cv = (std_m / mean_m.replace(0, np.nan)).fillna(9.99)
    cv_df = cv.rename("demand_cv").reset_index()
    sku_tot = sku_tot.merge(cv_df, on="product_id", how="left")
    # Quarterly/lumpiness-aware CV thresholds typical for multi-year SKU retail portfolios
    sku_tot["xyz"] = np.where(sku_tot["demand_cv"] <= 2.0, "X",
                     np.where(sku_tot["demand_cv"] <= 3.5, "Y", "Z"))
    sku_tot["segment"] = sku_tot["abc"] + "-" + sku_tot["xyz"]
    sku_tot.to_csv(PROCESSED_DIR / "abc_xyz_skus.csv", index=False)

    matrix = sku_tot.groupby(["abc", "xyz"]).agg(
        skus=("product_id", "count"),
        sales=("total_sales", "sum"),
        profit=("total_profit", "sum"),
        units=("total_units", "sum"),
    ).reset_index()
    matrix.to_csv(PROCESSED_DIR / "abc_xyz_matrix.csv", index=False)
    return sku_tot, matrix


def run_forecasting_and_safety_stock(orders, product):
    """Compare 3 forecasting methods on FY2015 holdout + EOQ / Safety Stock efficient frontier."""
    df = orders.merge(product[["product_id", "category"]], on="product_id", how="left")
    monthly = df.groupby("order_month")["quantity"].sum().sort_index()
    idx = pd.to_datetime(monthly.index + "-01")
    ts = pd.Series(monthly.values.astype(float), index=idx)

    # 36 train months (2012-2014), 12 holdout months (2015)
    train = ts.iloc[:-12]
    test = ts.iloc[-12:]
    avg_unit_cost = float(df["implied_cost"].sum() / df["quantity"].sum())
    avg_unit_margin = max(float(df["profit"].sum() / df["quantity"].sum()), 1.0)
    unit_holding_mo = avg_unit_cost * HOLDING_RATE / 12.0
    stockout_cost_unit = avg_unit_margin * STOCKOUT_PENALTY_MULT

    # Model 1: Seasonal Naive (same month prior year)
    pred_snaive = ts.shift(12).iloc[-12:].values

    # Model 2: Seasonal Decomposition + Trend Moving Average (clean ETS-style baseline)
    seas_idx = train.groupby(train.index.month).mean() / train.mean()
    deseas = np.array([val / seas_idx.loc[d.month] for d, val in train.items()])
    t_idx = np.arange(len(deseas))
    slope, intercept = np.polyfit(t_idx, deseas, 1)
    pred_ets = np.array([
        (intercept + slope * (len(deseas) + i)) * seas_idx.loc[d.month]
        for i, d in enumerate(test.index)
    ])

    # Model 3: Ridge Regression with lag-1, lag-12, rolling-3 mean, trend & Fourier seasonality
    feat_df = pd.DataFrame({"y": ts})
    feat_df["lag1"] = feat_df["y"].shift(1)
    feat_df["lag12"] = feat_df["y"].shift(12)
    feat_df["roll3"] = feat_df["y"].shift(1).rolling(3).mean()
    feat_df["t"] = np.arange(len(feat_df))
    feat_df["sin_m"] = np.sin(2 * np.pi * feat_df.index.month / 12.0)
    feat_df["cos_m"] = np.cos(2 * np.pi * feat_df.index.month / 12.0)
    feat_df = feat_df.dropna()
    fcols = ["lag1", "lag12", "roll3", "t", "sin_m", "cos_m"]
    tr_f = feat_df[feat_df.index < test.index[0]]
    te_f = feat_df[feat_df.index >= test.index[0]]
    ridge = Ridge(alpha=5.0).fit(tr_f[fcols], tr_f["y"])
    pred_ridge = np.maximum(ridge.predict(te_f[fcols]), 0.0)

    def eval_fc(name, actual, pred):
        err = actual - pred
        wape = 100.0 * np.sum(np.abs(err)) / np.sum(actual)
        bias = 100.0 * np.sum(err) / np.sum(actual)  # positive = underforecasting
        under_units = np.maximum(err, 0.0).sum()
        over_units = np.maximum(-err, 0.0).sum()
        err_cost = under_units * stockout_cost_unit + over_units * unit_holding_mo
        return {
            "model": name,
            "wape_pct": round(float(wape), 2),
            "bias_pct": round(float(bias), 2),
            "mae_units": round(float(np.mean(np.abs(err))), 1),
            "implied_annual_error_cost": round(float(err_cost), 2),
        }

    fc_eval = pd.DataFrame([
        eval_fc("Seasonal Naive", test.values, pred_snaive),
        eval_fc("Seasonal ETS (Trend×Season)", test.values, pred_ets),
        eval_fc("Ridge Regression (Lags+Fourier)", test.values, pred_ridge),
    ]).sort_values("wape_pct").reset_index(drop=True)
    fc_eval.to_csv(PROCESSED_DIR / "forecast_comparison.csv", index=False)

    fc_series = pd.DataFrame({
        "month": [d.strftime("%Y-%m") for d in test.index],
        "actual": test.values,
        "seasonal_naive": np.round(pred_snaive, 1),
        "seasonal_ets": np.round(pred_ets, 1),
        "ridge_ml": np.round(pred_ridge, 1),
    })
    fc_series.to_csv(PROCESSED_DIR / "forecast_fy2015_series.csv", index=False)

    # EOQ & Safety Stock Efficient Frontier by Category using REAL shipping lead times
    lt_mean_days = float(orders["ship_days"].mean())
    lt_std_days = float(orders["ship_days"].std(ddof=1))
    annual_demand = float(ts.iloc[-12:].sum())
    daily_d = annual_demand / 365.0
    daily_d_std = float(ts.iloc[-12:].std(ddof=1)) / np.sqrt(30.4)
    holding_unit_yr = avg_unit_cost * HOLDING_RATE
    eoq_units = float(np.sqrt(2 * annual_demand * ORDER_SETUP_COST / holding_unit_yr))

    frontier = []
    for sl in [0.85, 0.90, 0.95, 0.975, 0.99]:
        z = float(norm.ppf(sl))
        # Combined demand & lead-time variability formula
        sigma_dl = float(np.sqrt(lt_mean_days * (daily_d_std ** 2) + (daily_d ** 2) * (lt_std_days ** 2)))
        ss_units = z * sigma_dl
        rop = daily_d * lt_mean_days + ss_units
        ss_capital = ss_units * avg_unit_cost
        ss_holding_yr = ss_units * holding_unit_yr
        exp_stockout_yr = (1.0 - sl) * annual_demand * stockout_cost_unit
        frontier.append({
            "service_level_pct": round(sl * 100, 1),
            "z_score": round(z, 3),
            "eoq_units": round(eoq_units, 1),
            "safety_stock_units": round(ss_units, 1),
            "reorder_point_units": round(rop, 1),
            "safety_stock_capital": round(ss_capital, 2),
            "annual_ss_holding_cost": round(ss_holding_yr, 2),
            "expected_stockout_cost": round(exp_stockout_yr, 2),
            "total_risk_adjusted_cost": round(ss_holding_yr + exp_stockout_yr, 2),
        })
    frontier_df = pd.DataFrame(frontier)
    frontier_df.to_csv(PROCESSED_DIR / "safety_stock_frontier.csv", index=False)

    inv_meta = {
        "lead_time_mean_days": round(lt_mean_days, 2),
        "lead_time_std_days": round(lt_std_days, 2),
        "fy2015_annual_units": round(annual_demand, 0),
        "avg_unit_cost": round(avg_unit_cost, 2),
        "avg_unit_margin": round(avg_unit_margin, 2),
        "eoq_units": round(eoq_units, 1),
    }
    return fc_eval, fc_series, frontier_df, inv_meta


def create_charts(sql_res, bridge, cap_df, matrix_df, fc_series, fc_eval, frontier_df):
    # 1. PVM Margin Bridge
    labels = ["FY2014\nProfit", "Volume\nEffect", "Category\nMix", "Price /\nDiscount", "Unit\nCost", "FY2015\nProfit"]
    vals = [bridge["fy_base_profit"], bridge["volume_effect"], bridge["mix_effect"],
            bridge["price_discount_effect"], bridge["cost_effect"], bridge["fy_curr_profit"]]
    running = bridge["fy_base_profit"]
    bottoms, heights, cols = [0], [vals[0] / 1000], [NAVY]
    for v in vals[1:-1]:
        if v >= 0:
            bottoms.append(running / 1000)
            heights.append(v / 1000)
            cols.append(TEAL)
        else:
            bottoms.append((running + v) / 1000)
            heights.append(abs(v) / 1000)
            cols.append(CORAL)
        running += v
    bottoms.append(0)
    heights.append(vals[-1] / 1000)
    cols.append(NAVY)

    fig, ax = plt.subplots(figsize=(10.5, 5.4))
    bars = ax.bar(labels, heights, bottom=bottoms, color=cols, width=0.58, edgecolor="white", linewidth=1.2)
    max_y = max(b + h for b, h in zip(bottoms, heights))
    for i, (bar, v, bot, h) in enumerate(zip(bars, vals, bottoms, heights)):
        txt = f"${v/1000:,.1f}K" if i in (0, 5) else f"{'+' if v>=0 else '-'}${abs(v)/1000:,.1f}K"
        ax.text(bar.get_x() + bar.get_width() / 2, bot + h + max_y * 0.02, txt,
                ha="center", va="bottom", fontsize=9.3, fontweight="bold", color=NAVY)
    ax.set_title(f"FY2014 → FY2015 Gross Profit Bridge (Margin: {bridge['fy_base_margin_pct']}% → {bridge['fy_curr_margin_pct']}%)",
                 fontsize=13, fontweight="bold", color=NAVY, pad=16, loc="left")
    ax.set_ylabel("Profit ($K)", fontsize=10, color=SLATE)
    ax.yaxis.set_major_formatter(mtick.StrMethodFormatter("${x:,.0f}K"))
    ax.set_ylim(0, max_y * 1.18)
    ax.grid(axis="y", linestyle="--", alpha=0.6)
    ax.set_axisbelow(True)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    fig.text(0.01, 0.01, "Exact mathematical reconciliation across all 17 sub-categories (SampleSuperstore star schema).",
             fontsize=8, color=SLATE)
    plt.tight_layout(rect=[0, 0.03, 1, 1])
    plt.savefig(VISUALS_DIR / "01_pvm_margin_bridge.png", dpi=180)
    plt.close()

    # 2. Discount Band Margin Erosion + Discount Cap Simulation
    disc = sql_res["02_discount_bands"].copy()
    d_labels = [d.split("_", 1)[1].replace("_", " ") for d in disc["discount_band"]]
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5.4))
    bar_c = [TEAL if p >= 0 else CORAL for p in disc["margin_pct"]]
    ax1.bar(d_labels, disc["margin_pct"], color=bar_c, edgecolor="white")
    for i, m in enumerate(disc["margin_pct"]):
        va = "bottom" if m >= 0 else "top"
        off = 1.8 if m >= 0 else -1.8
        ax1.text(i, m + off, f"{m:.1f}%", ha="center", va=va, fontsize=8.8, fontweight="bold", color=NAVY)
    ax1.axhline(0, color="#475569", linewidth=1.0)
    ax1.set_title("Gross Margin % by Discount Band", fontsize=12, fontweight="bold", color=NAVY, loc="left")
    ax1.set_ylabel("Gross Margin (%)", fontsize=9.5, color=SLATE)
    ax1.set_ylim(min(disc["margin_pct"]) * 1.25, max(disc["margin_pct"]) * 1.25)
    ax1.tick_params(axis="x", rotation=18)
    ax1.grid(axis="y", linestyle="--", alpha=0.6)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    ax2.bar([f"≤{c}%" for c in cap_df["discount_cap_pct"]], cap_df["incremental_profit"] / 1000.0,
            color=[TEAL if v >= 0 else CORAL for v in cap_df["incremental_profit"]], edgecolor="white")
    for i, v in enumerate(cap_df["incremental_profit"] / 1000.0):
        ax2.text(i, v + (3 if v >= 0 else -3), f"+${v:,.1f}K" if v >= 0 else f"-${abs(v):,.1f}K",
                 ha="center", va="bottom" if v >= 0 else "top", fontsize=8.8, fontweight="bold", color=NAVY)
    ax2.axhline(0, color="#475569", linewidth=1.0)
    ax2.set_title("Discount-Cap Policy: Projected Profit Recovery ($K)", fontsize=11.5, fontweight="bold", color=NAVY, loc="left")
    ax2.set_ylabel("Incremental Profit vs. Status Quo ($K)", fontsize=9.5, color=SLATE)
    ax2.set_ylim(min(0, cap_df["incremental_profit"].min() / 1000.0) * 1.15 - 8,
                 cap_df["incremental_profit"].max() / 1000.0 * 1.25)
    ax2.grid(axis="y", linestyle="--", alpha=0.6)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    fig.suptitle("Pricing Discipline: Discounts >20% Destroy Margin Across Every Band",
                 fontsize=13.5, fontweight="bold", color=NAVY, x=0.02, ha="left", y=0.98)
    fig.text(0.01, 0.01, "Cap simulation assumes conservative -12% unit demand per 10pp discount reduction (elasticity = -1.2).",
             fontsize=8, color=SLATE)
    plt.tight_layout(rect=[0, 0.03, 1, 0.93])
    plt.savefig(VISUALS_DIR / "02_discount_margin_erosion.png", dpi=180)
    plt.close()

    # 3. Sub-Category Profit & Return Rate
    sub = sql_res["04_subcategory_profit_returns"].sort_values("total_profit", ascending=True).copy()
    fig, ax = plt.subplots(figsize=(10.8, 6.2))
    cs = [CORAL if p < 0 else TEAL for p in sub["total_profit"]]
    bars = ax.barh(sub["sub_category"], sub["total_profit"] / 1000.0, color=cs, edgecolor="white")
    for b, disc_p in zip(bars, sub["avg_discount_pct"]):
        w = b.get_width()
        x_t = w + 1.0 if w >= 0 else w - 1.0
        ha = "left" if w >= 0 else "right"
        ax.text(x_t, b.get_y() + b.get_height() / 2, f"${w:,.1f}K ({disc_p:.0f}% avg disc)",
                va="center", ha=ha, fontsize=8.0, color=NAVY, fontweight="bold")
    ax.axvline(0, color="#475569", linewidth=1.0)
    ax.set_title("Sub-Category Profit ($K) & Average Discount Exposure", fontsize=13.5, fontweight="bold", color=NAVY, loc="left", pad=12)
    ax.set_xlabel("Total 4-Yr Profit ($K)", fontsize=10, color=SLATE)
    ax.set_xlim(sub["total_profit"].min() / 1000.0 * 1.48, sub["total_profit"].max() / 1000.0 * 1.38)
    ax.grid(axis="x", linestyle="--", alpha=0.6)
    ax.set_axisbelow(True)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    plt.tight_layout()
    plt.savefig(VISUALS_DIR / "03_subcategory_profit_returns.png", dpi=180)
    plt.close()

    # 4. ABC-XYZ Matrix Heatmap
    piv_s = matrix_df.pivot(index="abc", columns="xyz", values="sales").reindex(index=["A", "B", "C"], columns=["X", "Y", "Z"]).fillna(0)
    piv_n = matrix_df.pivot(index="abc", columns="xyz", values="skus").reindex(index=["A", "B", "C"], columns=["X", "Y", "Z"]).fillna(0)
    annot = np.empty(piv_s.shape, dtype=object)
    for i in range(3):
        for j in range(3):
            annot[i, j] = f"${piv_s.iloc[i,j]/1000:,.0f}K\n({int(piv_n.iloc[i,j])} SKUs)"
    fig, ax = plt.subplots(figsize=(8.6, 5.2))
    sns.heatmap(piv_s / 1000.0, annot=annot, fmt="", cmap="YlGnBu", linewidths=1.5, linecolor="white",
                cbar_kws={"label": "Total Sales ($K)"}, ax=ax)
    ax.set_title("ABC–XYZ SKU Segmentation Matrix (Revenue × Demand Volatility)", fontsize=12.5, fontweight="bold", color=NAVY, loc="left", pad=12)
    ax.set_xlabel("Demand Variability (X = Smooth, Y = Moderate, Z = Erratic/Lumpy)", fontsize=9.5, color=SLATE)
    ax.set_ylabel("Revenue Tier (A = Top 80%, B = Next 15%, C = Tail 5%)", fontsize=9.5, color=SLATE)
    plt.tight_layout()
    plt.savefig(VISUALS_DIR / "04_abc_xyz_matrix.png", dpi=180)
    plt.close()

    # 5. Demand Forecast Comparison + Safety Stock Efficient Frontier
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5.3))
    x = range(len(fc_series))
    ax1.plot(x, fc_series["actual"], marker="o", color=NAVY, linewidth=2.4, label="Actual FY2015 Units")
    ax1.plot(x, fc_series["seasonal_ets"], linestyle="--", color=TEAL, linewidth=2.0, label=f"Seasonal ETS (WAPE {fc_eval.loc[fc_eval['model'].str.contains('ETS'),'wape_pct'].values[0]:.1f}%)")
    ax1.plot(x, fc_series["ridge_ml"], linestyle=":", color=AMBER, linewidth=2.1, label=f"Ridge ML (WAPE {fc_eval.loc[fc_eval['model'].str.contains('Ridge'),'wape_pct'].values[0]:.1f}%)")
    ax1.set_xticks(x)
    ax1.set_xticklabels([m[5:] for m in fc_series["month"]], fontsize=8.5)
    ax1.set_title("FY2015 Monthly Unit Demand Forecast vs. Actual", fontsize=11.5, fontweight="bold", color=NAVY, loc="left")
    ax1.set_ylabel("Units Demanded", fontsize=9.5, color=SLATE)
    ax1.legend(frameon=True, facecolor="white", fontsize=8.3)
    ax1.grid(linestyle="--", alpha=0.6)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    ax2.plot(frontier_df["service_level_pct"], frontier_df["annual_ss_holding_cost"] / 1000.0,
             marker="s", color=AMBER, linewidth=2.2, label="Safety Stock Carrying Cost")
    ax2.plot(frontier_df["service_level_pct"], frontier_df["expected_stockout_cost"] / 1000.0,
             marker="o", color=CORAL, linewidth=2.2, label="Expected Stockout Penalty")
    ax2.plot(frontier_df["service_level_pct"], frontier_df["total_risk_adjusted_cost"] / 1000.0,
             marker="D", color=TEAL, linewidth=2.6, label="Total Risk-Adjusted Cost")
    best_sl = frontier_df.loc[frontier_df["total_risk_adjusted_cost"].idxmin()]
    ax2.scatter([best_sl["service_level_pct"]], [best_sl["total_risk_adjusted_cost"] / 1000.0],
                s=130, color=NAVY, zorder=5, edgecolor="white", linewidth=1.5)
    ax2.annotate(f"Optimal SL: {best_sl['service_level_pct']:.1f}%\n${best_sl['total_risk_adjusted_cost']/1000:,.1f}K/yr",
                 xy=(best_sl["service_level_pct"], best_sl["total_risk_adjusted_cost"] / 1000.0),
                 xytext=(best_sl["service_level_pct"] - 6.5, best_sl["total_risk_adjusted_cost"] / 1000.0 + 4.0),
                 arrowprops=dict(arrowstyle="->", color=NAVY, lw=1.2),
                 fontsize=8.5, fontweight="bold", color=NAVY,
                 bbox=dict(boxstyle="round,pad=0.3", facecolor="white", edgecolor=NAVY))
    ax2.set_title("Service-Level vs. Cost Efficient Frontier", fontsize=11.5, fontweight="bold", color=NAVY, loc="left")
    ax2.set_xlabel("Target Cycle Service Level (%)", fontsize=9.5, color=SLATE)
    ax2.set_ylabel("Annualized Cost ($K)", fontsize=9.5, color=SLATE)
    ax2.legend(frameon=True, facecolor="white", fontsize=8.3)
    ax2.grid(linestyle="--", alpha=0.6)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    plt.tight_layout()
    plt.savefig(VISUALS_DIR / "05_forecast_and_safety_stock.png", dpi=180)
    plt.close()


def build_excel_model(sql_res, bridge, cap_df, frontier_df, inv_meta):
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

    base = sql_res["01_baseline_audit"].iloc[0]

    # Tab 1: Executive_Summary
    ws = wb.active
    ws.title = "Executive_Summary"
    ws.views.sheetView[0].showGridLines = False
    ws["B2"] = "Retail Margin Bridge, Pricing & Inventory Optimization Model"
    ws["B2"].font = title_font

    kpis = [
        ("4-Yr Total Sales", float(base["total_sales"]), "$#,##0"),
        ("4-Yr Gross Profit", float(base["total_profit"]), "$#,##0"),
        ("Gross Margin %", float(base["gross_margin_pct"]) / 100.0, "0.0%"),
        ("Order Return Rate", float(base["order_return_rate_pct"]) / 100.0, "0.0%"),
        ("Best Cap (20%) Lift", "=Discount_Policy_Sim!F5", "$#,##0"),
        ("Optimal EOQ (Units)", "=EOQ_Safety_Stock!C9", "#,##0"),
    ]
    for i, (lbl, val, fmt) in enumerate(kpis):
        c = 2 + i
        cl = ws.cell(row=5, column=c, value=lbl)
        cl.fill = hdr_fill; cl.font = hdr_font; cl.alignment = Alignment(horizontal="center", wrap_text=True); cl.border = box
        cv = ws.cell(row=6, column=c, value=val)
        cv.fill = kpi_fill; cv.font = Font(name="Calibri", size=12, bold=True, color="0F2942")
        cv.number_format = fmt; cv.alignment = Alignment(horizontal="center"); cv.border = box
    ws.row_dimensions[5].height = 28; ws.row_dimensions[6].height = 28

    for col_l, w in zip(["A", "B", "C", "D", "E", "F", "G"], [3, 20, 20, 18, 18, 20, 20]):
        ws.column_dimensions[col_l].width = w

    # Tab 2: Discount_Policy_Sim
    ws2 = wb.create_sheet("Discount_Policy_Sim")
    ws2.views.sheetView[0].showGridLines = False
    ws2["B2"] = "Discount-Cap Policy Simulation (Elasticity = -1.2 assumed)"
    ws2["B2"].font = title_font
    cols2 = ["Discount Cap %", "Lines Affected", "% Lines Affected", "Projected Sales", "Projected Profit", "Incremental Profit", "Margin %"]
    for j, h in enumerate(cols2):
        c = ws2.cell(row=4, column=2 + j, value=h)
        c.fill = hdr_fill; c.font = hdr_font; c.border = box; c.alignment = Alignment(horizontal="center")
    for i, r in cap_df.iterrows():
        rr = 5 + i
        vals = [r["discount_cap_pct"] / 100.0, int(r["lines_affected"]), r["pct_lines_affected"] / 100.0,
                r["projected_sales"], r["projected_profit"], f"=F{rr}-{float(base['total_profit']):.2f}", f"=F{rr}/E{rr}"]
        fmts = ["0%", "#,##0", "0.0%", "$#,##0", "$#,##0", "$#,##0;($#,##0)", "0.0%"]
        for j, (v, f) in enumerate(zip(vals, fmts)):
            c = ws2.cell(row=rr, column=2 + j, value=v)
            c.border = box; c.number_format = f
            c.fill = sub_fill if r["discount_cap_pct"] == 20 else PatternFill("solid", fgColor="FFFFFF")
            c.font = bold_font if r["discount_cap_pct"] == 20 else Font(name="Calibri", size=10)
    # Fix Summary formula row reference (20% cap is row 7!)
    ws["F6"] = "=Discount_Policy_Sim!G7"
    for j in range(len(cols2)):
        ws2.column_dimensions[get_column_letter(2 + j)].width = 18

    # Tab 3: EOQ_Safety_Stock (Live Formulas!)
    ws3 = wb.create_sheet("EOQ_Safety_Stock")
    ws3.views.sheetView[0].showGridLines = False
    ws3["B2"] = "Dynamic EOQ & Safety Stock Calculator (Blue = Editable Inputs)"
    ws3["B2"].font = title_font
    params = [
        ("Annual Demand (Units)", inv_meta["fy2015_annual_units"], "#,##0"),
        ("Avg Unit Cost ($)", inv_meta["avg_unit_cost"], "$#,##0.00"),
        ("Annual Carrying Rate (%)", HOLDING_RATE, "0.0%"),
        ("Order Setup Cost ($/PO)", ORDER_SETUP_COST, "$#,##0.00"),
        ("Mean Lead Time (Days)", inv_meta["lead_time_mean_days"], "0.00"),
    ]
    for i, (lbl, val, fmt) in enumerate(params):
        rr = 4 + i
        ws3.cell(row=rr, column=2, value=lbl).border = box
        cv = ws3.cell(row=rr, column=3, value=val)
        cv.font = inp_font; cv.fill = inp_fill; cv.number_format = fmt; cv.border = box
    ws3.cell(row=9, column=2, value="Optimal EOQ (Units)").font = bold_font
    ws3.cell(row=9, column=2).border = box
    c_eoq = ws3.cell(row=9, column=3, value="=ROUND(SQRT(2*C4*C7/(C5*C6)),1)")
    c_eoq.font = bold_font; c_eoq.fill = sub_fill; c_eoq.number_format = "#,##0.0"; c_eoq.border = box

    f_hdr = ["Service Level %", "Z-Score", "Safety Stock (Units)", "Reorder Point", "Working Capital ($)", "Annual Holding ($)", "Exp. Stockout ($)", "Total Cost ($)"]
    for j, h in enumerate(f_hdr):
        c = ws3.cell(row=12, column=2 + j, value=h)
        c.fill = hdr_fill; c.font = hdr_font; c.border = box; c.alignment = Alignment(horizontal="center")
    for i, r in frontier_df.iterrows():
        rr = 13 + i
        vals = [r["service_level_pct"] / 100.0, r["z_score"], r["safety_stock_units"], r["reorder_point_units"],
                f"=D{rr}*$C$5", f"=F{rr}*$C$6", r["expected_stockout_cost"], f"=G{rr}+H{rr}"]
        fmts = ["0.0%", "0.000", "#,##0.0", "#,##0.0", "$#,##0", "$#,##0", "$#,##0", "$#,##0"]
        for j, (v, f) in enumerate(zip(vals, fmts)):
            c = ws3.cell(row=rr, column=2 + j, value=v)
            c.border = box; c.number_format = f
    for j in range(len(f_hdr)):
        ws3.column_dimensions[get_column_letter(2 + j)].width = 19

    # Tab 4: PVM_Bridge
    ws4 = wb.create_sheet("PVM_Bridge")
    ws4["B2"] = "FY2014 → FY2015 Gross Profit Bridge"
    ws4["B2"].font = title_font
    pvm_rows = [
        ("FY2014 Gross Profit", bridge["fy_base_profit"]),
        ("Volume Effect", bridge["volume_effect"]),
        ("Category Mix Effect", bridge["mix_effect"]),
        ("Price / Discount Effect", bridge["price_discount_effect"]),
        ("Unit Cost Effect", bridge["cost_effect"]),
        ("Reconciled FY2015 Profit", "=SUM(C4:C8)"),
        ("Actual FY2015 Profit", bridge["fy_curr_profit"]),
    ]
    for i, (lbl, val) in enumerate(pvm_rows):
        rr = 4 + i
        ws4.cell(row=rr, column=2, value=lbl).border = box
        cv = ws4.cell(row=rr, column=3, value=val)
        cv.number_format = "$#,##0.00"; cv.border = box
        if i in (0, 5, 6):
            cv.font = bold_font; cv.fill = sub_fill
    ws4.column_dimensions["B"].width = 28; ws4.column_dimensions["C"].width = 18

    # Tab 5: SubCategory_Data
    ws5 = wb.create_sheet("SubCategory_Data")
    sd = sql_res["04_subcategory_profit_returns"]
    for j, col_name in enumerate(sd.columns):
        c = ws5.cell(row=1, column=1 + j, value=col_name)
        c.fill = hdr_fill; c.font = hdr_font; c.border = box
    for i, row_vals in enumerate(sd.itertuples(index=False)):
        for j, val in enumerate(row_vals):
            ws5.cell(row=2 + i, column=1 + j, value=val).border = box
    for j in range(len(sd.columns)):
        ws5.column_dimensions[get_column_letter(1 + j)].width = 17
    ws5.freeze_panes = "A2"

    wb.save(EXCEL_PATH)


def main():
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    VISUALS_DIR.mkdir(parents=True, exist_ok=True)
    MODELS_DIR.mkdir(parents=True, exist_ok=True)

    print("[1/6] Loading & auditing 5-table SampleSuperstore star schema...")
    orders, product, customer, people, returns, audit = load_star_schema()

    print("[2/6] Building SQLite star schema & executing 7 SQL queries...")
    sql_res = run_sql_layer(orders, product, customer, people, returns)

    print("[3/6] Computing FY2014->FY2015 PVM Margin Bridge & Discount-Cap simulation...")
    bridge, cap_df = compute_pvm_bridge(orders, product)

    print("[4/6] Running ABC-XYZ SKU segmentation...")
    sku_tot, matrix_df = run_abc_xyz(orders, product)

    print("[5/6] Running 3-model demand forecast & EOQ/Safety Stock efficient frontier...")
    fc_eval, fc_series, frontier_df, inv_meta = run_forecasting_and_safety_stock(orders, product)

    print("[6/6] Generating 5 PNG charts & live formula-driven Excel model...")
    create_charts(sql_res, bridge, cap_df, matrix_df, fc_series, fc_eval, frontier_df)
    build_excel_model(sql_res, bridge, cap_df, frontier_df, inv_meta)

    best_sl = frontier_df.loc[frontier_df["total_risk_adjusted_cost"].idxmin()].to_dict()
    cap20 = cap_df.loc[cap_df["discount_cap_pct"] == 20].iloc[0].to_dict()
    unprof_sub = sql_res["04_subcategory_profit_returns"]
    loss_subs = unprof_sub[unprof_sub["total_profit"] < 0].to_dict(orient="records")

    summary = {
        "audit": audit,
        "baseline_sql": sql_res["01_baseline_audit"].iloc[0].to_dict(),
        "discount_bands": sql_res["02_discount_bands"].to_dict(orient="records"),
        "pvm_bridge": bridge,
        "discount_cap_sim": cap_df.to_dict(orient="records"),
        "cap_20_highlight": cap20,
        "loss_making_subcategories": loss_subs,
        "subcategories": sql_res["04_subcategory_profit_returns"].to_dict(orient="records"),
        "regional_scorecard": sql_res["05_regional_manager_scorecard"].to_dict(orient="records"),
        "abc_xyz_matrix": matrix_df.to_dict(orient="records"),
        "forecast_comparison": fc_eval.to_dict(orient="records"),
        "forecast_series": fc_series.to_dict(orient="records"),
        "safety_stock_frontier": frontier_df.to_dict(orient="records"),
        "optimal_service_level": best_sl,
        "inventory_meta": inv_meta,
    }
    with open(PROCESSED_DIR / "summary_metrics.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    print("DONE! Project 02 summary:")
    print(json.dumps({
        "total_sales": summary["baseline_sql"]["total_sales"],
        "total_profit": summary["baseline_sql"]["total_profit"],
        "margin_pct": summary["baseline_sql"]["gross_margin_pct"],
        "return_rate_pct": summary["baseline_sql"]["order_return_rate_pct"],
        "pvm_fy14_to_fy15": f"{bridge['fy_base_profit']:,.0f} -> {bridge['fy_curr_profit']:,.0f} (reconcile_diff={bridge['reconcile_diff']})",
        "cap_20_incremental_profit": cap20["incremental_profit"],
        "best_forecast_model": fc_eval.iloc[0].to_dict(),
        "optimal_service_level": best_sl["service_level_pct"],
        "eoq_units": inv_meta["eoq_units"],
    }, indent=2))


if __name__ == "__main__":
    main()
