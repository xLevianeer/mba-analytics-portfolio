# Business Requirements Document (BRD) & Process Map — Proactive Irregular-Ops CX Automation

## 1. Business Objective
Convert reactive social/support complaint handling into **proactive automated resolution**, targeting the top cost-to-serve drivers identified across **14,640 US Airline customer mentions** (**\$933.5K** modeled exposure; **\$298.6K** addressable savings).

## 2. As-Is vs. To-Be Operational Process Map

```mermaid
flowchart LR
    subgraph ASIS["As-Is (Reactive & High Cost)"]
      A1["Flight Delay / Bag Loss"] --> A2["Angry Customer Tweets / Calls"]
      A2 --> A3["Manual Triage & Queue Wait (45+ min)"]
      A3 --> A4["Manual Agent Rebook / Voucher"]
      A4 --> A5["High Churn + Viral Negativity"]
    end
    subgraph TOBE["To-Be (AI-Triage & Proactive Self-Serve)"]
      B1["Flight Ops Event Trigger"] --> B2["Automated SMS Waiver & Self-Rebook Link"]
      B2 --> B3{"Resolved?"}
      B3 -- "Yes (35-45%)" --> B4["Zero Agent Cost & Higher NPS"]
      B3 -- "No" --> B5["NLP Classifier Tags Theme + Priority"]
      B5 --> B6["LLM Agent-Assist Drafts Cited Response"]
    end
```

## 3. Functional Requirements & Acceptance Criteria
| ID | Requirement | Acceptance Criterion |
|---|---|---|
| **FR-1** | Real-time NLP ingestion classifies inbound text into sentiment + 6 operational themes | ≥75% sentiment accuracy & ≥70% weighted-F1 vs. monthly 200-item human audit sample |
| **FR-2** | Deterministic SQL joins themes to unit handling/voucher cost table | Automated brief pulls **100% SQL-computed figures** (zero LLM-invented KPIs) |
| **FR-3** | Z-score anomaly alert triggers on carrier/hub daily spike (`z ≥ 1.8σ`) | Alert routed to Ops Lead Slack/email within 15 minutes of threshold breach |
| **FR-4** | Self-service bag-claim & delay-rebooking SMS deflection flow | Deflects ≥25–35% of `Cancelled Flight`, `Late Flight`, and `Lost Luggage` inbound contacts |

## 4. Governance, Risks & Rollout
- **RACI:** VP CX (Accountable), Product/AI Eng (Responsible), Legal/Compliance (Consulted on voucher limits), Station Ops (Informed).
- **Guardrail Metric:** Escalation reopen rate must stay ≤ baseline and voucher leakage must remain capped within pre-approved policy tiers.
- **90-Day Pilot:** Launch on top 2 delay-prone hubs using an 80/20 holdout to verify true deflection % and CSAT lift before fleet-wide rollout.
