# Migration and Retirement Agent

Use this agent when a product team is moving customers off a legacy experience, reducing support for an older feature or considering retirement. The input is a dated body of evidence about customers, replacement parity and the conditions for moving forward. The output is a cohort-level proposal for the next decision. A PM can bring that proposal to a migration review, challenge a readiness assumption and decide whether to expand, pause or prepare recovery. The accountable owner authorizes customer communications, migrations and any sunset.

## Four reasons to review migration as a product decision

| Problem | Why it matters | Benefit to the PM |
| --- | --- | --- |
| An aggregate migration rate obscures the customers who depend most heavily on a legacy task. | A small remaining population can represent disproportionate support needs or contractual commitments. | Inspect cohorts and their eligibility rather than relying on one portfolio-wide percentage. |
| A new experience appears feature-complete while a critical workflow still fails. | Forcing migration can create downtime or cause customers to abandon the task altogether. | Put parity and evidence of task success into the migration decision. |
| A rollout proposal leaves recovery conditions implicit. | A concerning early signal can grow while teams negotiate authority and next steps. | Specify how a wave will be observed and what the owner should do if the outcome crosses a threshold. |
| A sunset date becomes a substitute for customer readiness. | Teams can retire a capability while exceptions remain unresolved or affected customers have had little chance to respond. | Review remaining exposures and record the human decision and the conditions for the next checkpoint. |

## From cohort facts to a controlled next step

Use `brief` to state the legacy capability, replacement and decision that needs review. Use identified `evidence` records to summarize the basis for the supplied cohorts, parity observations and recovery constraints. The exact `facts` structure is illustrated by the [example](example.json). Make the cohort definition explicit before comparing movement or success rates across waves.

The [domain rule](../../pm_agents/domains/migration_retirement.py) validates the case and computes its disposition from the migration facts. The [agent contract](spec.json) defines the output sections the model must produce. The [runtime](../../pm_agents/runtime.py) validates structure, source references and the case's decision gate before a run is committed to local history. The [HTML packet](../../pm_agents/artifacts.py) places factual cohort information beside the proposed operating decision. This lets a reviewer distinguish uncertainty about the cohort from a dispute about how aggressively to move it.

### Which condition gets priority

Supply `requested_action` (`next_wave` or `sunset`), a `sunset_owner`, `recovery_tested`, minimum task-success percentage, maximum critical incidents and identified cohorts. Each cohort has eligible and migrated customers, task attempts and successes, parity status, incidents and a source. A breached outcome threshold takes precedence and yields `REVIEW_ROLLBACK`. Untested recovery or incomplete parity yields `HOLD_MIGRATION`. Migrated customers lacking observed task attempts trigger a measurement hold. Sunset review additionally requires complete migration and observed attempts in each cohort. In the sample, four observed successes for the advanced cohort coexist with incomplete parity. The parity gap keeps the gate on hold.

## Run and review a pilot

```sh
python3 -m pm_agents run migration-retirement --input agents/migration-retirement/example.json --html migration-review.html
```

Run from the repository root. Use `python3 -m pm_agents serve` to edit a fictional case and compare it with the [synthetic verification record](../../verification/migration-retirement.json). In a review, check that every included population is defined, each critical parity question has an evidence source, and the next wave has a measurable hold or recovery condition. Ask who can authorize expansion and what evidence is still required before a final sunset. A synthetic model run demonstrates packet generation and decision handling. Operational success requires measured behavior of actual cohorts.

## Measure retained value through retirement

Record PM and analyst hours required to prepare each wave review and reconcile exceptions. Measure completed migrations divided by eligible customers in each cohort. Alongside this, measure post-migration success on the critical task for customers who attempt it. Track excess support contacts, reversals and churn over a fixed follow-up period against a comparable cohort. For innovation, identify which legacy workflows revealed genuine unmet needs and prompted a change to the replacement. For business speed, compare time between wave decisions and calendar time to safe retirement, accounting for planned customer-notice periods and unresolved parity work.
