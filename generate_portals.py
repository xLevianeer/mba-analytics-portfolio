"""Generate sleek offline interactive HTML dashboards for Projects 03, 04, 05 and a master portfolio index.html."""
import json
from pathlib import Path

BASE = Path(__file__).resolve().parent

STYLE = """
  :root { --navy:#0F2942; --teal:#0E8A7D; --coral:#D9534F; --amber:#E59A24; --bg:#F4F7FA; --card:#fff; --border:#E2E8F0; --muted:#64748B; }
  * { box-sizing:border-box; margin:0; padding:0; }
  body { font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif; background:var(--bg); color:#1E293B; line-height:1.5; }
  header { background:linear-gradient(135deg,var(--navy),#163B5C); color:#fff; padding:30px 36px; }
  .eyebrow { font-size:12px; letter-spacing:1.4px; text-transform:uppercase; color:#7DD3C8; font-weight:700; }
  header h1 { font-size:26px; margin-top:6px; } header p { font-size:14px; color:#CBD5E1; margin-top:4px; max-width:860px; }
  main { max-width:1240px; margin:24px auto; padding:0 24px 48px; }
  .kpis { display:grid; grid-template-columns:repeat(auto-fit,minmax(190px,1fr)); gap:16px; margin-bottom:24px; }
  .kpi { background:var(--card); border:1px solid var(--border); border-top:4px solid var(--navy); border-radius:10px; padding:16px 18px; }
  .kpi.teal { border-top-color:var(--teal); } .kpi.coral { border-top-color:var(--coral); } .kpi.amber { border-top-color:var(--amber); }
  .kpi .lbl { font-size:11.5px; color:var(--muted); text-transform:uppercase; font-weight:600; }
  .kpi .val { font-size:24px; font-weight:800; color:var(--navy); margin:4px 0 2px; }
  .kpi .sub { font-size:12px; color:var(--muted); }
  .grid-2 { display:grid; grid-template-columns:1fr 1fr; gap:20px; }
  @media(max-width:920px){ .grid-2{ grid-template-columns:1fr; } }
  .card { background:var(--card); border:1px solid var(--border); border-radius:10px; padding:20px 22px; margin-bottom:20px; box-shadow:0 2px 6px rgba(15,41,66,0.04); }
  .card h2 { font-size:16px; color:var(--navy); margin-bottom:6px; }
  .card .desc { font-size:12.5px; color:var(--muted); margin-bottom:12px; }
  table { width:100%; border-collapse:collapse; font-size:13px; }
  th { background:#F1F5F9; color:var(--navy); padding:8px 10px; text-align:left; font-size:11.5px; text-transform:uppercase; border-bottom:2px solid var(--border); }
  td { padding:8px 10px; border-bottom:1px solid var(--border); }
  td.num, th.num { text-align:right; font-variant-numeric:tabular-nums; }
  .badge { display:inline-block; padding:2px 8px; border-radius:999px; font-size:11px; font-weight:700; }
  .b-teal { background:#CCFBF1; color:#115E59; } .b-coral { background:#FEE2E2; color:#991B1B; }
  img.chart { width:100%; border-radius:8px; border:1px solid var(--border); margin-top:8px; }
  a.btn { display:inline-block; background:var(--teal); color:#fff; text-decoration:none; padding:8px 14px; border-radius:6px; font-size:13px; font-weight:600; margin-right:8px; margin-top:10px; }
  a.btn.sec { background:#fff; color:var(--navy); border:1px solid var(--border); }
  footer { text-align:center; font-size:12px; color:var(--muted); padding:16px; }
"""


def build_p3():
    p = BASE / "03_fintech_credit_risk_portfolio_sim"
    d = json.loads((p / "data/processed/summary_metrics.json").read_text(encoding="utf-8"))
    ps = d["policy_summary"]
    mc_rows = "".join(
        f"<tr><td><strong>{k}</strong></td><td class='num'>${v['mean_profit_m']:+.2f}M</td>"
        f"<td class='num'>${v['p5_var95_profit_m']:+.2f}M</td><td class='num'>${v['p1_tail_profit_m']:+.2f}M</td>"
        f"<td class='num'>{v['prob_loss_pct']:.1f}%</td></tr>"
        for k, v in ps["monte_carlo"].items()
    )
    gr_rows = "".join(
        f"<tr><td><strong>Grade {r['loan_grade']}</strong></td><td class='num'>{r['loans']:,}</td>"
        f"<td class='num'>{r['avg_apr_pct']:.1f}%</td><td class='num'>{r['default_rate_pct']:.1f}%</td>"
        f"<td class='num'><span class='badge {'b-teal' if r['est_net_spread_pct']>=0 else 'b-coral'}'>{r['est_net_spread_pct']:+.1f}%</span></td></tr>"
        for r in d["grade_risk_return"]
    )
    html = f"""<!DOCTYPE html><html lang='en'><head><meta charset='UTF-8'><meta name='viewport' content='width=device-width,initial-scale=1.0'>
<title>Project 03 | Fintech Credit Risk Dashboard</title><style>{STYLE}</style></head><body>
<header><div class='eyebrow'>MBA Analytics Portfolio · Project 03</div>
<h1>Fintech Credit Risk, Pricing &amp; Monte Carlo Stress Simulator</h1>
<p>Consumer lending risk engine across 32,574 loans ($312.3M exposure) combining SQL spread analytics, calibrated Gradient Boosting PD modeling (0.9306 AUC), profit-optimal cutoff policy, and 10,000-trial downturn stress tests.</p></header>
<main>
<section class='kpis'>
  <div class='kpi'><div class='lbl'>Portfolio Exposure</div><div class='val'>${d['baseline_sql']['total_exposure_dollars']/1e6:.1f}M</div><div class='sub'>32,574 clean loans</div></div>
  <div class='kpi coral'><div class='lbl'>Baseline Default %</div><div class='val'>{d['baseline_sql']['portfolio_default_rate_pct']}%</div><div class='sub'>Approve-all: ${ps['approve_all_profit_m']:+.2f}M</div></div>
  <div class='kpi teal'><div class='lbl'>Best Model (GB)</div><div class='val'>{ps['test_auc']:.4f}</div><div class='sub'>Gini {ps['test_gini']:.3f} | KS {ps['test_ks']:.3f}</div></div>
  <div class='kpi teal'><div class='lbl'>Optimal PD Cutoff</div><div class='val'>{ps['optimal_pd_cutoff']:.2f}</div><div class='sub'>{ps['optimal_approval_rate_pct']}% approved</div></div>
  <div class='kpi teal'><div class='lbl'>Net Profit Swing</div><div class='val'>+${ps['profit_improvement_m']:.2f}M</div><div class='sub'>Optimal: +${ps['optimal_profit_m']:.2f}M</div></div>
  <div class='kpi amber'><div class='lbl'>Severe VaR (95%)</div><div class='val'>${ps['monte_carlo']['Severe Recession (2.25x PD)']['p5_var95_profit_m']:.1f}M</div><div class='sub'>2.25x PD + LGD shock</div></div>
</section>
<div class='grid-2'>
  <div class='card'><h2>Loan Grade Risk–Return Spreads</h2><table><thead><tr><th>Grade</th><th class='num'>Loans</th><th class='num'>APR</th><th class='num'>Default %</th><th class='num'>Est. Spread</th></tr></thead><tbody>{gr_rows}</tbody></table></div>
  <div class='card'><h2>10,000-Trial Monte Carlo Stress Test</h2><table><thead><tr><th>Scenario</th><th class='num'>Mean</th><th class='num'>P5 VaR</th><th class='num'>P1 Tail</th><th class='num'>P(Loss)</th></tr></thead><tbody>{mc_rows}</tbody></table></div>
</div>
<div class='grid-2'>
  <div class='card'><h2>Approval Policy Cutoff Curve</h2><img class='chart' src='visuals/04_profit_approval_cutoff.png' alt='Profit cutoff'></div>
  <div class='card'><h2>Monte Carlo Profit Distributions</h2><img class='chart' src='visuals/05_monte_carlo_stress_test.png' alt='Monte Carlo'></div>
</div>
</main><footer>MBA Analytics Portfolio · Project 03 · <a href='../index.html'>← Back to Portfolio Index</a></footer></body></html>"""
    (p / "dashboard.html").write_text(html, encoding="utf-8")


def build_p4():
    p = BASE / "04_marketing_mix_attribution_ab_test"
    d = json.loads((p / "data/processed/summary_metrics.json").read_text(encoding="utf-8"))
    ab, mmm = d["ab_test"], d["mmm"]
    ch_rows = "".join(
        f"<tr><td><strong>{c['channel']}</strong></td><td class='num'>${c['current_spend_k']:.1f}K ({c['current_share_pct']}%)</td>"
        f"<td class='num'>${c['optimal_spend_k']:.1f}K ({c['optimal_share_pct']}%)</td>"
        f"<td class='num'><span class='badge {'b-teal' if c['spend_shift_pct']>=0 else 'b-coral'}'>{c['spend_shift_pct']:+.1f}%</span></td>"
        f"<td class='num'>{c['marginal_roi_at_curr_x']:.2f}x</td></tr>"
        for c in mmm["channels"]
    )
    html = f"""<!DOCTYPE html><html lang='en'><head><meta charset='UTF-8'><meta name='viewport' content='width=device-width,initial-scale=1.0'>
<title>Project 04 | MMM &amp; A/B Test Dashboard</title><style>{STYLE}</style></head><body>
<header><div class='eyebrow'>MBA Analytics Portfolio · Project 04</div>
<h1>Marketing Mix Modeling, Budget Optimization &amp; A/B Test Suite</h1>
<p>Rigorous readout of 290,584 clean e-commerce A/B users paired with Adstock + Hill-saturation MMM optimization across TV, Radio, and Newspaper media spend.</p></header>
<main>
<section class='kpis'>
  <div class='kpi'><div class='lbl'>Clean A/B Users</div><div class='val'>{ab['clean_users']:,}</div><div class='sub'>SRM p = {ab['srm_p_value']} (Pass)</div></div>
  <div class='kpi coral'><div class='lbl'>A/B Lift (pp)</div><div class='val'>{ab['abs_lift_pp']:+.3f}</div><div class='sub'>p = {ab['p_value_two_sided']} → DO NOT SHIP</div></div>
  <div class='kpi teal'><div class='lbl'>MMM Model R²</div><div class='val'>{mmm['mmm_r2']:.3f}</div><div class='sub'>VIF ≤ 1.15 (Clean)</div></div>
  <div class='kpi teal'><div class='lbl'>Flat-Budget Lift</div><div class='val'>+{mmm['incremental_sales_lift_pct']}%</div><div class='sub'>Zero extra media spend</div></div>
  <div class='kpi amber'><div class='lbl'>200-Period Contrib.</div><div class='val'>+${mmm['incremental_contrib_k_total_200p']/1000:.2f}M</div><div class='sub'>At $10 unit margin</div></div>
</section>
<div class='card'><h2>Constrained Media Reallocation (±35% Bounds, Flat Total Budget)</h2>
<table><thead><tr><th>Channel</th><th class='num'>Current Spend</th><th class='num'>Optimal Spend</th><th class='num'>Shift</th><th class='num'>Marginal ROI</th></tr></thead><tbody>{ch_rows}</tbody></table></div>
<div class='grid-2'>
  <div class='card'><h2>A/B Test Readout &amp; 95% CI</h2><img class='chart' src='visuals/01_ab_test_readout.png' alt='AB Readout'></div>
  <div class='card'><h2>MMM Budget Reallocation &amp; mROI</h2><img class='chart' src='visuals/04_mmm_budget_reallocation.png' alt='MMM'></div>
</div>
</main><footer>MBA Analytics Portfolio · Project 04 · <a href='../index.html'>← Back to Portfolio Index</a></footer></body></html>"""
    (p / "dashboard.html").write_text(html, encoding="utf-8")


def build_p5():
    p = BASE / "05_ai_voc_cost_to_serve_analytics"
    d = json.loads((p / "data/processed/summary_metrics.json").read_text(encoding="utf-8"))
    ne = d["nlp_evaluation"]
    an_rows = "".join(
        f"<tr><td>{a['date']}</td><td><strong>{a['airline']}</strong></td><td class='num'>{a['negative_tweets']}</td>"
        f"<td class='num'>{a['airline_daily_avg']}</td><td class='num'><span class='badge b-coral'>+{a['z_score']}σ</span></td></tr>"
        for a in d["anomalies"]
    )
    th_rows = "".join(
        f"<tr><td><strong>{t['issue_theme']}</strong></td><td class='num'>{int(t['complaint_volume']):,}</td>"
        f"<td class='num'>${t['est_total_dollars_at_risk']:,.0f}</td><td class='num'>${t['est_annualized_savings_usd']:,.0f}</td>"
        f"<td>{t['recommended_fix']}</td></tr>"
        for t in d["themes_roi"][:7]
    )
    html = f"""<!DOCTYPE html><html lang='en'><head><meta charset='UTF-8'><meta name='viewport' content='width=device-width,initial-scale=1.0'>
<title>Project 05 | AI VoC &amp; Cost-to-Serve Dashboard</title><style>{STYLE}</style></head><body>
<header><div class='eyebrow'>MBA Analytics Portfolio · Project 05</div>
<h1>AI-Powered Voice-of-Customer &amp; Cost-to-Serve Analytics</h1>
<p>14,640 real US Airline customer tweets classified with handle-stripped NLP models validated against human gold labels, joined to unit cost-to-serve economics, z-score anomaly briefs, and a To-Be process BRD.</p></header>
<main>
<section class='kpis'>
  <div class='kpi'><div class='lbl'>Tweets Analyzed</div><div class='val'>{d['total_tweets']:,}</div><div class='sub'>{d['negative_tweets']:,} negative</div></div>
  <div class='kpi teal'><div class='lbl'>Sentiment Accuracy</div><div class='val'>{ne['sentiment_accuracy_pct']}%</div><div class='sub'>Macro-F1: {ne['sentiment_macro_f1']}</div></div>
  <div class='kpi teal'><div class='lbl'>Theme Accuracy</div><div class='val'>{ne['theme_accuracy_pct']}%</div><div class='sub'>6 classes | wF1: {ne['theme_weighted_f1']}</div></div>
  <div class='kpi coral'><div class='lbl'>Dollars at Risk</div><div class='val'>${d['total_dollars_at_risk']/1000:.0f}K</div><div class='sub'>Modeled cost + churn</div></div>
  <div class='kpi amber'><div class='lbl'>Addressable Savings</div><div class='val'>${d['total_addressable_savings']/1000:.0f}K</div><div class='sub'>Automated deflection</div></div>
</section>
<div class='grid-2'>
  <div class='card'><h2>Top Issues Ranked by Dollars at Risk</h2><table><thead><tr><th>Theme</th><th class='num'>Vol</th><th class='num'>$ at Risk</th><th class='num'>Savings</th><th>Recommended Fix</th></tr></thead><tbody>{th_rows}</tbody></table></div>
  <div class='card'><h2>Detected Daily Complaint Spikes (z ≥ 1.8σ)</h2><table><thead><tr><th>Date</th><th>Carrier</th><th class='num'>Neg</th><th class='num'>Avg</th><th class='num'>Z</th></tr></thead><tbody>{an_rows}</tbody></table></div>
</div>
<div class='grid-2'>
  <div class='card'><h2>Naive Volume vs. MBA Dollars at Risk</h2><img class='chart' src='visuals/01_volume_vs_dollars_at_risk.png' alt='Volume vs Dollars'></div>
  <div class='card'><h2>CX Automation ROI Roadmap</h2><img class='chart' src='visuals/04_cx_roi_roadmap.png' alt='ROI Roadmap'></div>
</div>
</main><footer>MBA Analytics Portfolio · Project 05 · <a href='../index.html'>← Back to Portfolio Index</a></footer></body></html>"""
    (p / "dashboard.html").write_text(html, encoding="utf-8")


def build_index():
    cards = [
        ("01", "SaaS Retention, Churn & Unit Economics", "01_saas_retention_unit_economics",
         "7,043 IBM Telco accounts · SQLite MRR waterfall & cohorts · Gradient Boosting (0.847 AUC) · Profit-optimal 0.42 cutoff (+$135K/yr vs −$182K blanket) · 5-tab Excel model.",
         ["SQL", "Python ML", "Excel", "BI"]),
        ("02", "Retail Margin Bridge, Pricing & Inventory", "02_retail_margin_inventory_optimization",
         "5-table SampleSuperstore star schema ($1.10M sales) · Exact FY14→FY15 PVM bridge · 20% discount cap (+$93.9K profit) · Ridge demand forecast (12.3% WAPE) · EOQ/safety stock.",
         ["Star Schema SQL", "PVM", "Forecasting", "EOQ"]),
        ("03", "Fintech Credit Risk & Monte Carlo Stress", "03_fintech_credit_risk_portfolio_sim",
         "32,574 loans ($312.3M exposure) · Calibrated GB PD model (0.931 AUC, 0.719 KS) · PD ≤ 0.07 cutoff (+$17.5M profit swing) · 10,000-trial macro stress VaR.",
         ["Risk SQL", "PD ML", "Monte Carlo", "Excel"]),
        ("04", "Marketing Mix Modeling & A/B Test Suite", "04_marketing_mix_attribution_ab_test",
         "290,584 clean A/B users (SRM p=0.947, kill decision −0.16 pp) · Adstock + Hill-saturation MMM (R²=0.887) · SLSQP budget shift (+7.6% sales lift at flat spend).",
         ["A/B Testing", "SRM & Power", "MMM", "SLSQP"]),
        ("05", "AI Voice-of-Customer & Cost-to-Serve", "05_ai_voc_cost_to_serve_analytics",
         "14,640 airline tweets · Human-validated NLP sentiment (78.5% acc) & themes (72.4%) · $933.5K exposure / $298.6K savings · Zero-hallucination brief & To-Be BRD.",
         ["NLP", "SQL", "Anomaly Brief", "BRD"]),
    ]
    cards_html = []
    for num, title, folder, desc, tags in cards:
        badges = "".join(f"<span class='badge b-teal' style='margin-right:5px'>{t}</span>" for t in tags)
        cards_html.append(
            f"<div class='card'><div class='eyebrow' style='color:#0E8A7D'>Project {num}</div>"
            f"<h2 style='margin-top:4px;font-size:18px'>{title}</h2>"
            f"<p class='desc' style='margin:8px 0 12px'>{desc}</p>"
            f"<div style='margin-bottom:8px'>{badges}</div>"
            f"<a class='btn' href='{folder}/dashboard.html'>Open Dashboard</a>"
            f"<a class='btn sec' href='{folder}/README.md'>View README</a></div>"
        )
    c_html = "".join(cards_html)
    html = f"""<!DOCTYPE html><html lang='en'><head><meta charset='UTF-8'><meta name='viewport' content='width=device-width,initial-scale=1.0'>
<title>MBA Business &amp; Data Analytics Portfolio</title><style>{STYLE} .grid-p{{display:grid;grid-template-columns:repeat(auto-fit,minmax(340px,1fr));gap:20px;}}</style></head><body>
<header><div class='eyebrow'>Subrat Patra · Business &amp; Data Analytics Portfolio</div>
<h1>5 End-to-End MBA-Level Analytics Capstone Projects</h1>
<p>Reproducible multi-skill case studies spanning SaaS, Retail, Fintech, Marketing, and AI/CX Operations — every project delivers verified SQL, Python ML/optimization, formula-driven Excel models, executive memos/BRDs, and interactive dashboards.</p></header>
<main><div class='grid-p'>{c_html}</div></main>
<footer>Built with Python, SQLite, scikit-learn, SciPy, openpyxl, and Matplotlib · Hosted on GitHub</footer></body></html>"""
    (BASE / "index.html").write_text(html, encoding="utf-8")


if __name__ == "__main__":
    build_p3()
    build_p4()
    build_p5()
    build_index()
    print("Generated dashboards for Projects 03, 04, 05 and master index.html")
