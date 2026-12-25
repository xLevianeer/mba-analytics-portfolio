"""Generate a self-contained, zero-CDN interactive executive HTML dashboard for Project 01."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
METRICS = json.loads((ROOT / "data" / "processed" / "summary_metrics.json").read_text(encoding="utf-8"))
OUT = ROOT / "dashboard.html"

payload = json.dumps(METRICS)

html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Project 01 | SaaS Retention & Unit Economics Dashboard</title>
<style>
  :root {{
    --navy: #0F2942; --teal: #0E8A7D; --coral: #D9534F; --amber: #E59A24;
    --bg: #F4F7FA; --card: #FFFFFF; --text: #1E293B; --muted: #64748B; --border: #E2E8F0;
  }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; background: var(--bg); color: var(--text); line-height: 1.5; }}
  header {{ background: linear-gradient(135deg, var(--navy), #163B5C); color: #fff; padding: 28px 36px; }}
  header .eyebrow {{ font-size: 12px; letter-spacing: 1.4px; text-transform: uppercase; color: #7DD3C8; font-weight: 700; }}
  header h1 {{ font-size: 26px; margin-top: 6px; }}
  header p {{ font-size: 14px; color: #CBD5E1; margin-top: 4px; max-width: 820px; }}
  main {{ max-width: 1280px; margin: 24px auto; padding: 0 24px 48px; }}
  .kpi-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(195px, 1fr)); gap: 16px; margin-bottom: 24px; }}
  .kpi {{ background: var(--card); border: 1px solid var(--border); border-top: 4px solid var(--navy); border-radius: 10px; padding: 16px 18px; box-shadow: 0 2px 6px rgba(15,41,66,0.05); }}
  .kpi.teal {{ border-top-color: var(--teal); }} .kpi.coral {{ border-top-color: var(--coral); }} .kpi.amber {{ border-top-color: var(--amber); }}
  .kpi .lbl {{ font-size: 12px; color: var(--muted); text-transform: uppercase; letter-spacing: 0.6px; font-weight: 600; }}
  .kpi .val {{ font-size: 26px; font-weight: 800; color: var(--navy); margin: 4px 0 2px; }}
  .kpi .sub {{ font-size: 12px; color: var(--muted); }}
  .grid-2 {{ display: grid; grid-template-columns: 1.2fr 1fr; gap: 20px; margin-bottom: 22px; }}
  @media (max-width: 960px) {{ .grid-2 {{ grid-template-columns: 1fr; }} }}
  .card {{ background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 20px 22px; box-shadow: 0 2px 6px rgba(15,41,66,0.04); margin-bottom: 20px; }}
  .card h2 {{ font-size: 16px; color: var(--navy); margin-bottom: 4px; }}
  .card .desc {{ font-size: 12.5px; color: var(--muted); margin-bottom: 14px; }}
  .slider-box {{ background: #F0FDF9; border: 1px solid #99E6D8; border-radius: 8px; padding: 14px 18px; margin-bottom: 16px; }}
  .slider-row {{ display: flex; align-items: center; gap: 16px; flex-wrap: wrap; }}
  input[type=range] {{ flex: 1; min-width: 220px; accent-color: var(--teal); }}
  .sim-stats {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(135px, 1fr)); gap: 10px; margin-top: 12px; }}
  .sim-pill {{ background: #fff; border: 1px solid var(--border); border-radius: 6px; padding: 8px 10px; text-align: center; }}
  .sim-pill .k {{ font-size: 11px; color: var(--muted); }} .sim-pill .v {{ font-size: 17px; font-weight: 800; color: var(--navy); }}
  table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
  th {{ background: #F1F5F9; color: var(--navy); text-align: left; padding: 9px 10px; font-size: 11.5px; text-transform: uppercase; letter-spacing: 0.4px; border-bottom: 2px solid var(--border); }}
  td {{ padding: 8px 10px; border-bottom: 1px solid var(--border); }}
  td.num, th.num {{ text-align: right; font-variant-numeric: tabular-nums; }}
  tr:hover td {{ background: #F8FAFC; }}
  .badge {{ display: inline-block; padding: 2px 8px; border-radius: 999px; font-size: 11px; font-weight: 700; }}
  .b-coral {{ background: #FEE2E2; color: #991B1B; }} .b-teal {{ background: #CCFBF1; color: #115E59; }}
  .bar-wrap {{ display: flex; align-items: center; gap: 8px; }}
  .bar-bg {{ flex: 1; height: 10px; background: #E2E8F0; border-radius: 99px; overflow: hidden; }}
  .bar-fill {{ height: 100%; border-radius: 99px; }}
  .filter-bar {{ display: flex; gap: 8px; margin-bottom: 12px; flex-wrap: wrap; }}
  .filter-btn {{ border: 1px solid var(--border); background: #fff; color: var(--navy); padding: 5px 12px; border-radius: 6px; font-size: 12px; font-weight: 600; cursor: pointer; }}
  .filter-btn.active {{ background: var(--navy); color: #fff; border-color: var(--navy); }}
  footer {{ text-align: center; font-size: 12px; color: var(--muted); padding: 18px; }}
  canvas {{ width: 100%; height: 270px; display: block; }}
</style>
</head>
<body>
<header>
  <div class="eyebrow">MBA Analytics Portfolio · Project 01</div>
  <h1>SaaS / Subscription Revenue Retention &amp; Unit Economics Engine</h1>
  <p>End-to-end diagnostic across 7,043 IBM Telco accounts combining SQLite window-function cohorts, Gradient Boosting churn modeling (0.8471 ROC-AUC), profit-weighted threshold optimization, and 3-year Excel unit economics.</p>
</header>
<main>
  <section class="kpi-grid" id="kpis"></section>

  <section class="card">
    <h2>Interactive Retention Policy Simulator (Profit-Weighted Cutoff)</h2>
    <p class="desc">Drag the churn-probability threshold to compare expected net annual gross profit gain across the full 7,043-account economics (75% GM, 20% × 6-mo discount, $25 CS outreach, 35% save rate on true churners).</p>
    <div class="slider-box">
      <div class="slider-row">
        <strong>Probability Cutoff: <span id="thLabel" style="color:var(--teal);font-size:18px;">0.42</span></strong>
        <input type="range" id="thSlider" min="0" max="42" step="1" value="18" />
        <button class="filter-btn active" onclick="setOptimal()">Snap to Optimal (0.42)</button>
        <button class="filter-btn" onclick="setNaive()">Naive 0.50</button>
      </div>
      <div class="sim-stats" id="simStats"></div>
    </div>
    <canvas id="profitChart" width="1100" height="280"></canvas>
  </section>

  <div class="grid-2">
    <section class="card">
      <h2>Top Revenue Leakage Segments (SQL Output)</h2>
      <p class="desc">Filter by contract type to isolate Month-to-month vs. committed annual MRR loss.</p>
      <div class="filter-bar" id="segFilters">
        <button class="filter-btn active" data-f="ALL">All Contracts</button>
        <button class="filter-btn" data-f="Month-to-month">Month-to-month</button>
        <button class="filter-btn" data-f="One year">One year</button>
        <button class="filter-btn" data-f="Two year">Two year</button>
      </div>
      <table>
        <thead><tr><th>Contract | Payment</th><th class="num">Churn %</th><th class="num">ARPU</th><th class="num">Churned MRR</th><th class="num">Share</th></tr></thead>
        <tbody id="segBody"></tbody>
      </table>
    </section>

    <section class="card">
      <h2>Tenure Hazard Curve (Onboarding Risk)</h2>
      <p class="desc">Logo churn % and annualized ARR lost across cohort age bands.</p>
      <div id="hazardBars"></div>
    </section>
  </div>

  <div class="grid-2">
    <section class="card">
      <h2>Model Benchmark (Stratified 25% Holdout, n = 1,761)</h2>
      <p class="desc">5-fold cross-validated discrimination and probability calibration (lower Brier = better).</p>
      <table>
        <thead><tr><th>Model</th><th class="num">CV AUC</th><th class="num">Test AUC</th><th class="num">PR-AUC</th><th class="num">KS</th><th class="num">Brier</th></tr></thead>
        <tbody id="modelBody"></tbody>
      </table>
    </section>
    <section class="card">
      <h2>Top 5 Churn Drivers (Permutation AUC Drop)</h2>
      <p class="desc">Feature-level impact on holdout ROC-AUC for the selected Gradient Boosting model.</p>
      <div id="driverBars"></div>
    </section>
  </div>
</main>
<footer>MBA Business &amp; Data Analytics Portfolio · Source: IBM Telco Customer Churn (n = 7,043) · Reproducible via <code>src/run_project_01.py</code></footer>

<script>
const D = {payload};
const fmtMoney = n => (n < 0 ? "-$" : "$") + Math.abs(Math.round(n)).toLocaleString();

// KPIs
const kpis = [
  ["Active ARR", fmtMoney(D.active_arr), `${{D.active_accounts.toLocaleString()}} active accounts`, ""],
  ["Logo vs. Rev Churn", `${{D.baseline_sql.logo_churn_rate_pct}}% / ${{D.baseline_sql.revenue_churn_pct}}%`, "Higher-ARPU churns faster", "coral"],
  ["MTM Share of Loss", `${{D.mtm_share_of_churned_mrr_pct}}%`, "MTM + E-check alone = 55.6%", "coral"],
  ["Best Model (GB)", `${{D.model_comparison[0].test_roc_auc.toFixed(4)}}`, "Test ROC-AUC (KS = 0.555)", "teal"],
  ["Optimal Net Gain", fmtMoney(D.ml_summary.optimal_net_gain_full_portfolio) + "/yr", `Cutoff 0.42 | ${{D.ml_summary.optimal_roi_pct}}% ROI`, "teal"],
  ["Active Flagged", `${{D.ml_summary.active_accounts_flagged}}`, `${{fmtMoney(D.ml_summary.active_flagged_expected_gp_at_risk)}} 12-mo GP at risk`, "amber"],
];
document.getElementById("kpis").innerHTML = kpis.map(([l,v,s,c]) =>
  `<div class="kpi ${{c}}"><div class="lbl">${{l}}</div><div class="val">${{v}}</div><div class="sub">${{s}}</div></div>`
).join("");

// Segments
function renderSegs(filter) {{
  const rows = D.top_segments.filter(r => filter === "ALL" || r.Contract === filter);
  document.getElementById("segBody").innerHTML = rows.map(r => {{
    const cls = r.churn_rate_pct >= 30 ? "b-coral" : "b-teal";
    return `<tr>
      <td><strong>${{r.Contract}}</strong><br><span style="color:#64748B;font-size:11.5px">${{r.PaymentMethod}}</span></td>
      <td class="num"><span class="badge ${{cls}}">${{r.churn_rate_pct.toFixed(1)}}%</span></td>
      <td class="num">$${{r.avg_arpu.toFixed(2)}}</td>
      <td class="num"><strong>${{fmtMoney(r.churned_mrr)}}</strong></td>
      <td class="num">${{r.share_of_total_churned_mrr_pct.toFixed(1)}}%</td>
    </tr>`;
  }}).join("");
}}
document.querySelectorAll("#segFilters .filter-btn").forEach(btn => {{
  btn.addEventListener("click", () => {{
    document.querySelectorAll("#segFilters .filter-btn").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
    renderSegs(btn.dataset.f);
  }});
}});
renderSegs("ALL");

// Hazard bars
const maxHz = Math.max(...D.tenure_hazard.map(t => t.churn_rate_pct));
document.getElementById("hazardBars").innerHTML = D.tenure_hazard.map(t => {{
  const lbl = t.tenure_band.split("_")[1];
  const pct = (t.churn_rate_pct / maxHz) * 100;
  const col = t.churn_rate_pct > 35 ? "#D9534F" : (t.churn_rate_pct > 20 ? "#E59A24" : "#0E8A7D");
  return `<div style="margin-bottom:12px;">
    <div style="display:flex;justify-content:space-between;font-size:12.5px;margin-bottom:3px;">
      <span><strong>${{lbl}}</strong> <span style="color:#64748B">(n=${{t.accounts.toLocaleString()}})</span></span>
      <span><strong>${{t.churn_rate_pct.toFixed(1)}}%</strong> · ${{fmtMoney(t.annualized_arr_lost)}} ARR lost</span>
    </div>
    <div class="bar-bg"><div class="bar-fill" style="width:${{pct}}%;background:${{col}}"></div></div>
  </div>`;
}}).join("");

// Models
document.getElementById("modelBody").innerHTML = D.model_comparison.map((m, i) => `
  <tr>
    <td><strong>${{m.model}}</strong> ${{i===0?'<span class="badge b-teal">Best</span>':''}}</td>
    <td class="num">${{m.cv_roc_auc.toFixed(4)}}</td>
    <td class="num"><strong>${{m.test_roc_auc.toFixed(4)}}</strong></td>
    <td class="num">${{m.test_pr_auc.toFixed(4)}}</td>
    <td class="num">${{m.ks_stat.toFixed(4)}}</td>
    <td class="num">${{m.brier_score.toFixed(4)}}</td>
  </tr>`).join("");

// Drivers
const maxDr = Math.max(...D.top_5_drivers.map(d => d.importance_mean));
document.getElementById("driverBars").innerHTML = D.top_5_drivers.map(d => `
  <div style="margin-bottom:13px;">
    <div style="display:flex;justify-content:space-between;font-size:12.5px;margin-bottom:3px;">
      <strong>${{d.feature}}</strong>
      <span>+${{d.importance_mean.toFixed(4)}} AUC drop</span>
    </div>
    <div class="bar-bg"><div class="bar-fill" style="width:${{(d.importance_mean/maxDr)*100}}%;background:#0E8A7D"></div></div>
  </div>`).join("");

// Interactive Profit Curve (Canvas)
const curve = D.profit_curve_sampled;
const slider = document.getElementById("thSlider");
slider.max = curve.length - 1;

function drawCurve(selIdx) {{
  const c = document.getElementById("profitChart");
  const ctx = c.getContext("2d");
  const W = c.width, H = c.height;
  ctx.clearRect(0, 0, W, H);
  const pad = {{ l: 72, r: 24, t: 22, b: 40 }};
  const vals = curve.map(p => p.expected_net_gain_annualized_full);
  const minY = Math.min(...vals, -10000) * 1.12;
  const maxY = Math.max(...vals) * 1.15;
  const xAt = i => pad.l + (i / (curve.length - 1)) * (W - pad.l - pad.r);
  const yAt = v => pad.t + (1 - (v - minY) / (maxY - minY)) * (H - pad.t - pad.b);

  // Grid & axes
  ctx.strokeStyle = "#E2E8F0"; ctx.lineWidth = 1;
  ctx.font = "11px sans-serif"; ctx.fillStyle = "#64748B";
  for (let g = 0; g <= 4; g++) {{
    const gv = minY + (g / 4) * (maxY - minY);
    const gy = yAt(gv);
    ctx.beginPath(); ctx.moveTo(pad.l, gy); ctx.lineTo(W - pad.r, gy); ctx.stroke();
    ctx.fillText(fmtMoney(gv), 8, gy + 4);
  }}
  // Zero line
  const y0 = yAt(0);
  ctx.strokeStyle = "#475569"; ctx.lineWidth = 1.3;
  ctx.beginPath(); ctx.moveTo(pad.l, y0); ctx.lineTo(W - pad.r, y0); ctx.stroke();

  // Fill positive
  ctx.beginPath();
  ctx.moveTo(xAt(0), y0);
  curve.forEach((p, i) => ctx.lineTo(xAt(i), yAt(p.expected_net_gain_annualized_full)));
  ctx.lineTo(xAt(curve.length - 1), y0);
  ctx.closePath();
  ctx.fillStyle = "rgba(14, 138, 125, 0.14)";
  ctx.fill();

  // Line
  ctx.beginPath();
  curve.forEach((p, i) => i === 0 ? ctx.moveTo(xAt(i), yAt(p.expected_net_gain_annualized_full)) : ctx.lineTo(xAt(i), yAt(p.expected_net_gain_annualized_full)));
  ctx.strokeStyle = "#0F2942"; ctx.lineWidth = 2.8; ctx.stroke();

  // X labels
  ctx.fillStyle = "#475569";
  for (let i = 0; i < curve.length; i += 5) {{
    ctx.fillText(curve[i].threshold.toFixed(2), xAt(i) - 12, H - 14);
  }}
  ctx.fillText("Churn Probability Threshold", W / 2 - 70, H - 2);

  // Selected point
  const sp = curve[selIdx];
  const sx = xAt(selIdx), sy = yAt(sp.expected_net_gain_annualized_full);
  ctx.strokeStyle = "#0E8A7D"; ctx.setLineDash([4,4]); ctx.lineWidth = 1.4;
  ctx.beginPath(); ctx.moveTo(sx, pad.t); ctx.lineTo(sx, H - pad.b); ctx.stroke();
  ctx.setLineDash([]);
  ctx.beginPath(); ctx.arc(sx, sy, 7, 0, Math.PI * 2);
  ctx.fillStyle = sp.expected_net_gain_annualized_full >= 0 ? "#0E8A7D" : "#D9534F";
  ctx.fill(); ctx.strokeStyle = "#fff"; ctx.lineWidth = 2; ctx.stroke();

  document.getElementById("thLabel").textContent = sp.threshold.toFixed(2);
  document.getElementById("simStats").innerHTML = [
    ["Projected Net Gain", fmtMoney(sp.expected_net_gain_annualized_full) + "/yr"],
    ["% Base Targeted", sp.targeted_pct.toFixed(1) + "%"],
    ["True Churners Caught", sp.true_positives + " (test)"],
    ["False Positives", sp.false_positives + " (test)"],
    ["Program ROI", sp.roi_pct.toFixed(1) + "%"],
  ].map(([k,v]) => `<div class="sim-pill"><div class="k">${{k}}</div><div class="v">${{v}}</div></div>`).join("");
}}

const findClosest = t => curve.reduce((best, p, i) => Math.abs(p.threshold - t) < Math.abs(curve[best].threshold - t) ? i : best, 0);
window.setOptimal = () => {{ slider.value = findClosest(0.41); drawCurve(+slider.value); }};
window.setNaive = () => {{ slider.value = findClosest(0.49); drawCurve(+slider.value); }};
slider.addEventListener("input", () => drawCurve(+slider.value));
setOptimal();
</script>
</body>
</html>
"""

OUT.write_text(html, encoding="utf-8")
print("Wrote", OUT)
