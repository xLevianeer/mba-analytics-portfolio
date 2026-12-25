"""Generate offline interactive HTML dashboard for Project 02."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
D = json.loads((ROOT / "data" / "processed" / "summary_metrics.json").read_text(encoding="utf-8"))
OUT = ROOT / "dashboard.html"

html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Project 02 | Retail Margin Bridge &amp; Inventory Dashboard</title>
<style>
  :root {{ --navy:#0F2942; --teal:#0E8A7D; --coral:#D9534F; --amber:#E59A24; --bg:#F4F7FA; --card:#fff; --border:#E2E8F0; --muted:#64748B; }}
  * {{ box-sizing:border-box; margin:0; padding:0; }}
  body {{ font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif; background:var(--bg); color:#1E293B; line-height:1.5; }}
  header {{ background:linear-gradient(135deg,var(--navy),#163B5C); color:#fff; padding:28px 36px; }}
  header .eyebrow {{ font-size:12px; letter-spacing:1.4px; text-transform:uppercase; color:#7DD3C8; font-weight:700; }}
  header h1 {{ font-size:26px; margin-top:6px; }} header p {{ font-size:14px; color:#CBD5E1; margin-top:4px; max-width:860px; }}
  main {{ max-width:1280px; margin:24px auto; padding:0 24px 48px; }}
  .kpi-grid {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(195px,1fr)); gap:16px; margin-bottom:24px; }}
  .kpi {{ background:var(--card); border:1px solid var(--border); border-top:4px solid var(--navy); border-radius:10px; padding:16px 18px; }}
  .kpi.teal {{ border-top-color:var(--teal); }} .kpi.coral {{ border-top-color:var(--coral); }} .kpi.amber {{ border-top-color:var(--amber); }}
  .kpi .lbl {{ font-size:11.5px; color:var(--muted); text-transform:uppercase; font-weight:600; }}
  .kpi .val {{ font-size:25px; font-weight:800; color:var(--navy); margin:4px 0 2px; }}
  .kpi .sub {{ font-size:12px; color:var(--muted); }}
  .grid-2 {{ display:grid; grid-template-columns:1.15fr 1fr; gap:20px; margin-bottom:20px; }}
  @media(max-width:960px){{ .grid-2{{ grid-template-columns:1fr; }} }}
  .card {{ background:var(--card); border:1px solid var(--border); border-radius:10px; padding:20px 22px; margin-bottom:20px; }}
  .card h2 {{ font-size:16px; color:var(--navy); margin-bottom:4px; }}
  .card .desc {{ font-size:12.5px; color:var(--muted); margin-bottom:14px; }}
  table {{ width:100%; border-collapse:collapse; font-size:13px; }}
  th {{ background:#F1F5F9; color:var(--navy); padding:8px 10px; text-align:left; font-size:11.5px; text-transform:uppercase; border-bottom:2px solid var(--border); }}
  td {{ padding:8px 10px; border-bottom:1px solid var(--border); }}
  td.num, th.num {{ text-align:right; font-variant-numeric:tabular-nums; }}
  .badge {{ display:inline-block; padding:2px 8px; border-radius:999px; font-size:11px; font-weight:700; }}
  .b-coral {{ background:#FEE2E2; color:#991B1B; }} .b-teal {{ background:#CCFBF1; color:#115E59; }}
  .pill-bar {{ display:flex; gap:8px; flex-wrap:wrap; margin-bottom:14px; }}
  .btn {{ border:1px solid var(--border); background:#fff; color:var(--navy); padding:6px 12px; border-radius:6px; font-size:12px; font-weight:600; cursor:pointer; }}
  .btn.active {{ background:var(--teal); color:#fff; border-color:var(--teal); }}
  .sim-box {{ background:#F0FDF9; border:1px solid #99E6D8; border-radius:8px; padding:14px; display:grid; grid-template-columns:repeat(auto-fit,minmax(140px,1fr)); gap:10px; }}
  .sim-box .cell {{ background:#fff; border:1px solid var(--border); border-radius:6px; padding:10px; text-align:center; }}
  .sim-box .k {{ font-size:11px; color:var(--muted); }} .sim-box .v {{ font-size:18px; font-weight:800; color:var(--navy); }}
  footer {{ text-align:center; font-size:12px; color:var(--muted); padding:16px; }}
</style>
</head>
<body>
<header>
  <div class="eyebrow">MBA Analytics Portfolio · Project 02</div>
  <h1>Retail Margin Bridge, Pricing &amp; Inventory Optimization</h1>
  <p>Normalized 5-table star schema across 5,009 order lines (1,729 SKUs, FY2012–FY2015) uniting SQL margin diagnostics, exact PVM reconciliation, ABC–XYZ segmentation, Ridge ML forecasting, and EOQ/safety stock optimization.</p>
</header>
<main>
  <section class="kpi-grid" id="kpis"></section>

  <section class="card">
    <h2>Interactive Discount-Cap Policy Simulator (Elasticity = −1.2)</h2>
    <p class="desc">Select a maximum allowed discount % to estimate affected order lines, projected sales, profit lift, and gross margin.</p>
    <div class="pill-bar" id="capBtns"></div>
    <div class="sim-box" id="capStats"></div>
  </section>

  <div class="grid-2">
    <section class="card">
      <h2>Discount Band Profitability Cliff</h2>
      <p class="desc">Orders discounted above 20% flip sharply negative — 100% of &gt;40% lines lose money.</p>
      <table>
        <thead><tr><th>Discount Band</th><th class="num">Lines</th><th class="num">Sales</th><th class="num">Profit</th><th class="num">Margin</th><th class="num">% Red</th></tr></thead>
        <tbody id="discBody"></tbody>
      </table>
    </section>

    <section class="card">
      <h2>FY2014 → FY2015 PVM Profit Bridge</h2>
      <p class="desc">Exact mathematical reconciliation across all 17 sub-categories (diff = $0.00).</p>
      <table>
        <thead><tr><th>Bridge Component</th><th class="num">Amount ($)</th></tr></thead>
        <tbody id="pvmBody"></tbody>
      </table>
    </section>
  </div>

  <div class="grid-2">
    <section class="card">
      <h2>Regional &amp; Manager Scorecard</h2>
      <p class="desc">Star-schema join across Orders, Customer, People, and Returns tables.</p>
      <table>
        <thead><tr><th>Region / Manager</th><th class="num">Sales</th><th class="num">Profit</th><th class="num">Margin</th><th class="num">Return %</th></tr></thead>
        <tbody id="regBody"></tbody>
      </table>
    </section>

    <section class="card">
      <h2>Service-Level vs. Cost Efficient Frontier</h2>
      <p class="desc">EOQ = {D['inventory_meta']['eoq_units']} units | Real ship lead time = {D['inventory_meta']['lead_time_mean_days']} ± {D['inventory_meta']['lead_time_std_days']} days.</p>
      <table>
        <thead><tr><th>Service Level</th><th class="num">Safety Stock</th><th class="num">ROP</th><th class="num">Holding</th><th class="num">Stockout</th><th class="num">Total Cost</th></tr></thead>
        <tbody id="ssBody"></tbody>
      </table>
    </section>
  </div>
</main>
<footer>MBA Analytics Portfolio · Source: SampleSuperstore 5-table workbook · Reproducible via <code>src/run_project_02.py</code></footer>
<script>
const D = {json.dumps(D)};
const $m = n => (n<0?"-$":"$") + Math.abs(Math.round(n)).toLocaleString();

document.getElementById("kpis").innerHTML = [
  ["4-Yr Total Sales", $m(D.baseline_sql.total_sales), "5,009 order lines | 1,729 SKUs", ""],
  ["Gross Margin %", D.baseline_sql.gross_margin_pct + "%", $m(D.baseline_sql.total_profit) + " profit", "amber"],
  ["20% Cap Profit Lift", "+" + $m(D.cap_20_highlight.incremental_profit), "Margin → " + D.cap_20_highlight.projected_margin_pct + "%", "teal"],
  [">40% Discount Loss", $m(D.discount_bands[5].total_profit), "100% unprofitable lines", "coral"],
  ["Best Forecast WAPE", D.forecast_comparison[0].wape_pct + "%", "Ridge ML (Lags+Fourier)", "teal"],
  ["Optimal Service Lvl", D.optimal_service_level.service_level_pct + "%", "EOQ = " + D.inventory_meta.eoq_units + " units", ""],
].map(([l,v,s,c]) => `<div class="kpi ${{c}}"><div class="lbl">${{l}}</div><div class="val">${{v}}</div><div class="sub">${{s}}</div></div>`).join("");

const capBtns = document.getElementById("capBtns");
function showCap(capPct) {{
  const r = D.discount_cap_sim.find(x => x.discount_cap_pct === capPct);
  document.querySelectorAll("#capBtns .btn").forEach(b => b.classList.toggle("active", +b.dataset.c === capPct));
  document.getElementById("capStats").innerHTML = [
    ["Lines Affected", `${{r.lines_affected}} (${{r.pct_lines_affected}}%)`],
    ["Projected Sales", $m(r.projected_sales)],
    ["Projected Profit", $m(r.projected_profit)],
    ["Incremental Lift", "+" + $m(r.incremental_profit)],
    ["New Margin %", r.projected_margin_pct + "%"],
  ].map(([k,v]) => `<div class="cell"><div class="k">${{k}}</div><div class="v">${{v}}</div></div>`).join("");
}}
capBtns.innerHTML = D.discount_cap_sim.map(x => `<button class="btn" data-c="${{x.discount_cap_pct}}" onclick="showCap(${{x.discount_cap_pct}})">Cap ≤ ${{x.discount_cap_pct}}%</button>`).join("");
showCap(20);

document.getElementById("discBody").innerHTML = D.discount_bands.map(d => `
  <tr><td><strong>${{d.discount_band.split("_").slice(1).join(" ")}}</strong></td>
  <td class="num">${{d.order_lines}}</td><td class="num">${{$m(d.total_sales)}}</td>
  <td class="num"><strong>${{$m(d.total_profit)}}</strong></td>
  <td class="num"><span class="badge ${{d.margin_pct>=0?'b-teal':'b-coral'}}">${{d.margin_pct.toFixed(1)}}%</span></td>
  <td class="num">${{d.pct_unprofitable_lines.toFixed(1)}}%</td></tr>`).join("");

const b = D.pvm_bridge;
document.getElementById("pvmBody").innerHTML = [
  ["FY2014 Gross Profit", b.fy_base_profit, true],
  ["Volume Effect", b.volume_effect, false],
  ["Category Mix Effect", b.mix_effect, false],
  ["Price / Discount Effect", b.price_discount_effect, false],
  ["Unit Cost Effect", b.cost_effect, false],
  ["FY2015 Gross Profit", b.fy_curr_profit, true],
].map(([l,v,bold]) => `<tr style="${{bold?'background:#F1F5F9;font-weight:700':''}}"><td>${{l}}</td><td class="num">${{(!bold&&v>0?'+':'')+$m(v)}}</td></tr>`).join("");

document.getElementById("regBody").innerHTML = D.regional_scorecard.map(r => `
  <tr><td><strong>${{r.region}}</strong><br><span style="color:#64748B;font-size:11.5px">${{r.regional_manager}}</span></td>
  <td class="num">${{$m(r.total_sales)}}</td><td class="num">${{$m(r.total_profit)}}</td>
  <td class="num">${{r.margin_pct.toFixed(1)}}%</td><td class="num">${{r.return_rate_pct.toFixed(1)}}%</td></tr>`).join("");

document.getElementById("ssBody").innerHTML = D.safety_stock_frontier.map(s => `
  <tr style="${{s.service_level_pct===D.optimal_service_level.service_level_pct?'background:#E6F4F1;font-weight:700':''}}">
  <td>${{s.service_level_pct}}%</td><td class="num">${{s.safety_stock_units}}</td><td class="num">${{s.reorder_point_units}}</td>
  <td class="num">${{$m(s.annual_ss_holding_cost)}}</td><td class="num">${{$m(s.expected_stockout_cost)}}</td><td class="num">${{$m(s.total_risk_adjusted_cost)}}</td></tr>`).join("");
</script>
</body>
</html>
"""
OUT.write_text(html, encoding="utf-8")
print("Wrote", OUT)
