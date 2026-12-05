# Launch Readiness and Enablement Agent

Use this agent when a release has a target audience and date, and the launch owner needs a defensible go-or-hold recommendation. It brings the launch conditions and their supporting records into one review. A reviewer can identify the critical gap, ask the right owner for evidence and understand what a controlled rollout would require. Product, support, engineering and any required specialist reviewers still make their own commitments. The launch owner makes the final decision.

## The operational problems

| Problem | Why it can change the launch outcome | What reviewers gain |
| --- | --- | --- |
| Different teams use “ready” to mean different things. | Engineering can finish development while support still lacks instructions or monitoring is unable to detect a material regression. | Explicit readiness items and traceable evidence that the relevant reviewer can confirm. |
| One unresolved critical item gets lost in a mostly green checklist. | A high completion percentage can hide the single issue that should stop release. | A deterministic gate that honors the facts for critical items before the model writes its recommendation. |
| Rollout and recovery conditions are vague. | Teams can spend the first hours of a bad launch debating who can pause or reverse it. | A reviewable rollout and recovery handoff linked to the conditions the team supplied. |
| Teams prepare enablement after publishing the feature. | Frontline staff can give inconsistent guidance and the first users can encounter avoidable friction. | A concrete list of missing enablement work that owners can resolve or explicitly accept before launch. |

## Architecture from intake to the launch review

Provide the target launch decision in `brief`. Put the evidence behind each state in `evidence` with stable IDs. Examples include a summarized test result, support readiness note or reference to a reviewed risk decision. Include the structured release conditions in `facts`, following the [checked-in case](example.json). The agent consumes supplied attestations. An assertion in the case can be challenged during review.

The [readiness rule](../../pm_agents/domains/launch_readiness.py) validates the structured inputs and evaluates the release gate. The [agent contract](spec.json) defines how the PM-facing recommendation, follow-up work and decision packet should be written. The [runtime](../../pm_agents/runtime.py) enforces source references and the expected output before saving a run. The [artifact](../../pm_agents/artifacts.py) presents the case facts with the narrative, so a reviewer can distinguish a factual readiness state from the model's proposed response.

A partner legal clearance packet can explain one review item. The launch owner still needs inputs from all functions required for this launch. The separation allows the same launch process to handle products with different review requirements and keeps the people responsible for resolving an exception identifiable.

### How critical items determine the gate

The case provides `release_owner`, `rollback_trigger`, `rollback_owner` and uniquely identified `checks`. Each check identifies the team, criticality, state and source. A ready check requires an evidence ID. A missing or blocked critical check yields `HOLD_LAUNCH`. A checklist with zero critical controls also holds. An attested set of ready critical checks can reach `READY_FOR_GO_NO_GO_REVIEW`. The synthetic case intentionally leaves a critical support item missing while engineering recovery is ready. Clear the support item with a valid source to exercise the alternate branch, then inspect the remaining noncritical work.

## Run and challenge the recommendation

```sh
python3 -m pm_agents run launch-readiness --input agents/launch-readiness/example.json --html launch-review.html
```

Run the command at the repository root or use `python3 -m pm_agents serve` to select the launch workspace. Read the [recorded synthetic run](../../verification/launch-readiness.json) and rerun with a changed critical item. For acceptance, a reviewer should be able to trace every material gap, identify an owner, describe how the team will watch the launch and recognize the recovery condition. Verify any claimed approval against the responsible person's record before taking an external action.

## Measuring launch impact

For comparable launches, log the PM coordination hours from intake to go/no-go, including time spent checking evidence. Review critical items still open at the decision and classify first-week incidents by whether a readiness check would reasonably have detected them. For innovation, measure how often a small controlled rollout produces a usable product decision before broad availability. For speed to market, compare elapsed days from release candidate to authorized rollout and report the frequency of subsequent rollback or emergency remediation alongside any time saved.
