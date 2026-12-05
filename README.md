# Mailchimp Growth Strategist Agent

<!-- pm-agent-operating-guide:start -->
## Turning weekly analysis into product decisions

The Growth Strategist is a Cursor workflow for a product or growth lead preparing an investment review. It reconciles strategic commitments with delivery, examines experiment and cohort evidence, and ranks possible interventions. The decision is which bet to investigate, fund, revise or stop. A recommendation carries a prediction that a future review can check. [Orchestrator](.cursor/skills/mailchimp-growth-strategist/SKILL.md) · [Research agenda](program.md)

| Problem in a weekly review | Practical use |
| --- | --- |
| Strategy, experiment results and operating metrics use different time windows or definitions. PMs can spend a review reconciling numbers. | The workflow uses shared metric definitions, separates diagnostics and records contradictions. The team can spend review time on unresolved choices. |
| A plausible explanation for a trend can crowd out competing explanations. Funding it too soon can delay a better intervention. | Cohort diagnosis, competitive research and adversarial review give the PM alternatives and identify evidence that would change a decision. |
| Lists of promising ideas rarely say how much impact is plausible or when to look for it. | The growth tree and recommendation ranker connect proposed actions to assumptions and a forecast window, making it easier to compare bets and plan a small test. |

### What the workflow produces

The orchestrator assigns evidence collection and specialist analyses before synthesizing recommendations. The team controls the strategy, definitions and reference queries. Findings and predictions have append-only ledgers. A reviewer can trace a conclusion back through the analysis, compare it with the source definition and record contradictory evidence. The quality review checks numeric consistency and challenges the recommendation before publication. [Metric definitions](canon/metrics-canon.md) · [Ranking skill](.cursor/skills/mc-recommendation-ranker/SKILL.md) · [Quality review](.cursor/skills/mc-adversarial-reviewer/SKILL.md) · [Prediction grader](.cursor/skills/mc-prediction-grader/SKILL.md)

The W17 evidence includes the executive brief, diagnostic outputs, ranked recommendations and a quality report that lists the pipeline stages used. It was the first cycle, so no earlier predictions had matured for grading. Treat quality gates or overdue inputs recorded in a cycle as part of its evidence. A published recommendation does not establish adoption or financial impact. [W17 brief](analyses/2026-W17/00-executive-brief.md) · [W17 recommendations](analyses/2026-W17/07-recommendations.md) · [W17 quality report](analyses/2026-W17/08-qc-report.md)

### Component responsibilities and design choices

| Component | Input | Transformation and output |
| --- | --- | --- |
| Run framing | Research agenda, canonical definitions and earlier predictions | Establish the week's questions, identify prior predictions eligible for grading and preserve the baseline assumptions for later comparison. [Orchestrator contract](.cursor/skills/mailchimp-growth-strategist/SKILL.md) |
| Evidence assembly | Approved queries and source material for the period | Collect evidence against defined metrics and carry gaps into the analysis. The specialist query runner gives investigators a common data contract. [Query runner](.cursor/skills/mc-bigquery-runner/SKILL.md) |
| Diagnosis | Strategy commitments, evidence and eligible experiment results | Compare strategy with execution and synthesize experiment results. Their separate write-ups make it possible to challenge an explanation before it influences ranking. [Strategy reconciliation](.cursor/skills/mc-strategy-execution-reconciler/SKILL.md) · [Experiment synthesis](.cursor/skills/mc-experiment-synthesizer/SKILL.md) |
| Investment choice | Diagnostic findings and candidate actions | Use the growth tree to express assumptions. Rank recommendations by expected contribution and identify where the PM can act directly versus where another owner must decide. [Growth tree](.cursor/skills/mc-growth-tree-50m/SKILL.md) · [Ranker](.cursor/skills/mc-recommendation-ranker/SKILL.md) |
| Challenge and follow-through | Proposed brief, numeric claims and predictions | Recheck numbers and challenge recommendations. Retain time-bound predictions so a later cycle can compare expected and observed results. [Numeric checks](.cursor/skills/mc-numeric-round-tripper/SKILL.md) · [Prediction grading](.cursor/skills/mc-prediction-grader/SKILL.md) |

Editable analyses let the team revise interpretations quickly. Keeping canonical definitions under human control prevents a convenient interpretation from quietly changing its own baseline. Requiring a falsifiable prediction improves accountability but can favor interventions with short measurement windows. Review long-horizon bets on an appropriate maturity schedule.

**Expected effect on product development.** A consistent evidence packet should reduce manual preparation for portfolio reviews. Parallel diagnostic perspectives may surface an opportunity that a single funnel report would miss. Ranking by action and ownership could get one promising intervention into a test sooner. Follow recommendations through commissioning and experiment start to learn whether the workflow changes the pace of delivery.

### Measure value

- **Review preparation cost.** Log analyst and PM hours, including correction time, across comparable review periods. Track the share of sampled claims that a second reviewer can reproduce.
- **Time to a decision.** Measure days from a ranked recommendation to an owner recording a decision to test, fund, defer or stop. Keep the denominator of all recommendations visible.
- **Forecast performance.** Grade predictions after the specified window against the original definitions. Report graded versus eligible counts, directional accuracy and error in the predicted metric. Evaluate realized impact with a controlled comparison when the intervention allows one.
<!-- pm-agent-operating-guide:end -->

A Cursor-native, multi-agent **"Mailchimp Strategy & Growth Analyst"** that ingests FY26 strategy, launches, experiment results, BigQuery metrics, and Slack signal — then runs McKinsey-style strategic analysis on a recurring basis to:

1. **Reconcile plan vs. execution** — what we said we'd do vs. what we shipped
2. **Identify what worked / what didn't** — experiment portfolio synthesis
3. **Recommend the highest-leverage moves** to add **$50M incremental revenue**

## Quick start

```bash
# Trigger a full weekly run
cursor agent "run mailchimp-growth-strategist for this week"

# Ask a specific question
cursor agent "what should I work on this week to move active churn?"
cursor agent "did the Annual Plan experiment beat target?"
cursor agent "grade my open predictions from last week"
```

## Architecture

**Orchestrator + 7 specialist subagents + 4 QC subagents** following Anthropic's 2026 multi-agent guidance (orchestrator-worker primary, adversarial dual-analysis for QC, parallel fan-out for independent diagnostics).

```
mailchimp-growth-strategist (orchestrator)
├── ingestion (parallel fan-out)
│   ├── mc-slack-harvester
│   ├── mc-bigquery-runner
│   ├── mc-doc-parser
│   └── mc-external-researcher
├── diagnostic (parallel fan-out)
│   ├── mc-strategy-execution-reconciler
│   ├── mc-experiment-synthesizer
│   ├── mc-cohort-churn-diagnostician
│   ├── mc-gtm-lever-analyst
│   └── mc-competitive-intel-analyst
├── synthesis (sequential)
│   ├── mc-growth-tree-50m
│   └── mc-recommendation-ranker
└── qc (adversarial dual-analysis)
    ├── mc-self-eval-rubric
    ├── mc-adversarial-reviewer
    ├── mc-numeric-round-tripper
    └── mc-prediction-grader
```

## Repository layout

| Tier | Files | Who edits |
|---|---|---|
| **Human-only** | `program.md`, `canon/*`, `queries/*.sql` | Deepak only — agent reads but never writes |
| **Append-only** | `findings-ledger.jsonl`, `predictions-ledger.jsonl`, `knowledge/**` | Agent appends — never overwrites or deletes |
| **Agent-editable** | `analyses/YYYY-WW/*`, `dashboards/*`, `contradictions.md` | Agent regenerates freely |

Access tier separation enforced by `.git-hooks/pre-commit` (per G13).

## The falsifiable-prediction loop (borrowed from `karpathy/autoresearch`)

Every recommendation must include `{predicted_metric, predicted_delta, predicted_window_days}` written to `predictions-ledger.jsonl`. The next weekly run **grades open predictions before generating new ones**. Hit rate is reported in every executive brief; subagents with rolling hit rate <40% get auto-downgraded confidence.

## Outputs & cadence

- **On-demand**: Q&A inside Cursor chat
- **Weekly (Mon 7am PT)**: Executive brief (Slack DM + GH Pages dashboard + `analyses/YYYY-WW/`)
- **Monthly**: Strategy-vs-execution scorecard, Three-Horizons rebalance
- **Quarterly**: $50M Growth Tree re-baseline + FY26 narrative reality-check

## See also

- `program.md` — current research agenda (the single human-edited control surface)
- `canon/fy26-strategy.md` — the FY26 narrative distilled
- `canon/metrics-canon.md` — canonical metric definitions mapped to BigQuery
- `.cursor/skills/` — all 12 skill specifications

## Product management lifecycle agents

Seven OpenAI agents cover research planning, concept prototyping, acceptance criteria, delivery blockers, positioning, launch readiness and product retirement. The package includes a local browser workbench, detailed agent guides and recorded acceptance runs. [Open the agent suite](pm-lifecycle-agents/README.md) · [Review the verification results](pm-lifecycle-agents/verification/README.md)

## Public developer and integration review agents

[Developer Portal Benchmark and Partner API Clearance](public-pm-agents/README.md) include examples, tests and recorded pilot results.
