# Delivery Blocker Agent

This agent helps a delivery lead move an already committed work item out of a blocked state. The PM provides a dated snapshot of the problem and the evidence available to the team. The output is a proposed disposition and follow-through plan that reviewers can put into their normal tracking system. It covers ownership after commitment. An intake or dependency evaluator can still decide whether a new request merits capacity.

## Problems that slow delivery

| Problem | Why the team should care | How the agent helps |
| --- | --- | --- |
| An issue is marked blocked without a person accountable for the next step. | Every function can assume another one is acting. A dependency can sit idle for an entire planning cycle. | Identify the ownership gap and propose a concrete action for assignment. |
| Status notes use relative dates and broad phrases such as “waiting for feedback.” | The delivery lead cannot tell whether a dependency is progressing, overdue or ready for escalation. | Review a dated snapshot, an explicit next action and an escalation path together. |
| Teams close a blocker when someone promises a fix. | The dependent team can resume prematurely and repeat the same work when the fix does not resolve its actual problem. | Separate a proposed resolution from evidence that the dependent work can continue. |
| All blockers are escalated with the same urgency. | Excess escalations consume leadership attention and hide issues that need a timely decision. | Make the reason for escalation reviewable against the current case facts and supporting records. |

## How the workflow operates

Describe the commitment and impacted work in `brief`. In `evidence`, use short, identified updates or issue records that a reviewer can inspect. The `facts` object supplies the structured snapshot used by the [blocker rule](../../pm_agents/domains/delivery_blocker.py). The [example case](example.json) provides the exact field names and types. Use an explicit as-of date so another reviewer can reproduce a deadline assessment later.

The [agent specification](spec.json) defines the expected recommendations and handoff. It gives the model the evidence and asks for actionable follow-through. The deterministic portion evaluates the supplied blocker state and exposes the underlying facts for inspection. The [runtime](../../pm_agents/runtime.py) rejects unknown source references and incomplete output before saving a run. The [exported artifact](../../pm_agents/artifacts.py) lets the PM compare the recommendation with the original issue evidence. An owner can then update the work tracker, escalate to a named decision-maker or request stronger proof of closure.

### Reading an escalation

Each blocker carries `id`, `summary`, `owner`, `raised`, `due`, `state`, `source` and `closure_source`. An open blocker without an owner or with a due date earlier than `as_of` yields `ESCALATE`. An owned, open item due today remains in `FOLLOW_UP`. Closing an item requires a named owner and a separate source confirming closure. If all items meet those conditions, the package is `CLOSED_WITH_EVIDENCE`. The agent writes an action register, escalation draft and closure checks. In the pilot an overdue quota request and an unassigned copy task both require attention, for different reasons.

## Acceptance in the prototype

```sh
python3 -m pm_agents run delivery-blocker --input agents/delivery-blocker/example.json --html blocker-review.html
```

From the repository root, use the command above or run `python3 -m pm_agents serve` and open the blocker workspace. The [synthetic run](../../verification/delivery-blocker.json) provides a repeatable point of comparison. Reviewers should be able to answer who acts next, by when, what triggers escalation and what would demonstrate resolution. During a review, withhold closure evidence from a purportedly resolved case. The resulting review should expose that gap. A recommendation to assign an owner or escalate has business effect when the responsible person accepts and acts on it.

## Pilot metrics

Compare consecutive planning cycles with similar teams and work types. Track median elapsed time from detection to accepted ownership, and from detection to verified closure. Count reopened blockers as a fraction of blockers marked closed and adjudicate a sample of escalations to estimate false alarms. Record PM follow-up minutes per blocker to measure administrative savings. For innovation, track whether faster resolution allows a delayed experiment to run while its decision is still relevant. For speed to market, attribute milestone delays to named blockers and compare delay days before and after adoption alongside workload and severity.
