# Requirements and Acceptance Agent

Use this agent once the team has a selected product bet and needs an agreement about what engineering will build. The PM supplies the decision, supporting evidence, scope boundaries and known constraints. The agent prepares requirements and observable acceptance checks for review by engineering and design. Once reviewers accept the contract, a delivery team can split it into independently valuable work. The PM retains responsibility for scope changes and unresolved decisions.

## Problems worth solving

| Problem | Impact on a real delivery | What to look for in the contract |
| --- | --- | --- |
| A request describes the desired feature without naming the underlying user outcome. | The team can deliver exactly what the ticket says and still fail the customer's task. | Each requirement can be traced to evidence of a user need and an observable intended result. |
| Exceptions and failure states emerge after implementation starts. | Rework consumes capacity, delays the first release and makes estimation less useful. | Review normal behavior, failure behavior and how a user can recover. Give each an observable acceptance condition. |
| Stakeholders infer different scope from the same phrase. | A small release grows while design and engineering work against different expectations. | Separate delivery scope from explicit exclusions. Keep unresolved choices visible for an owner to decide. |
| A polished PRD can conceal weak evidence. | Teams treat an assumption as a requirement and prematurely rule out a better solution. | Inspect source references and open questions before marking the contract ready for decomposition. |

## Architecture and review boundaries

Start with the [input example](example.json). Use `brief` for the agreed objective and its decision context, `evidence` for source items with stable IDs, and `facts` for the exact structured inputs consumed by the [requirements rule](../../pm_agents/domains/requirements_acceptance.py). A GitHub issue can contribute one evidence item. Importing an issue gives the agent the request as written. The PM still decides whether it is an accepted commitment.

The [requirements specification](spec.json) defines the expected work product. The model converts the intake into sections for human review, while domain code determines the gate from the supplied facts. The [runtime](../../pm_agents/runtime.py) checks section coverage, enforces references to existing evidence and admits a result to local history only after output validation. The [artifact renderer](../../pm_agents/artifacts.py) packages the facts, recommended disposition, evidence-linked contract and open questions in a portable HTML document. A reviewer can follow an evidence link and challenge the interpretation without losing the thread of the acceptance check.

### What the gate enforces

Under `facts`, provide a `decision_owner`, disjoint `in_scope` and `out_of_scope` lists, and uniquely identified `requirements`. Each requirement records a behavior, an agreement state and a source ID. In the fictional scheduling case, dual time-zone display has agreement while unknown attendee time-zone handling is unresolved. The latter requires `HOLD_FOR_CLARIFICATION` and an open question. When every requirement is agreed the gate becomes `READY_FOR_ENGINEERING_REVIEW`. The accepted output includes a scope contract, at least three acceptance tests, risks and an engineering handoff.

## Run and accept a contract

```sh
python3 -m pm_agents run requirements-acceptance --input agents/requirements-acceptance/example.json --html acceptance-contract.html
```

Use the repository root as the working directory. The local prototype is available through `python3 -m pm_agents serve`. Review the exported synthetic contract against the [recorded pilot](../../verification/requirements-acceptance.json). At handoff, an engineer should be able to determine how to exercise each proposed behavior and what visible result constitutes success. The requester should be able to point to excluded scope, unverified assumptions and the decision owner. Engineering acceptance is a separate human outcome.

## Measuring value

Pilot on a matched set of previously approved requests and have engineering reviewers score both the existing and agent-assisted contracts against the same rubric. Record PM drafting and revision minutes and the fraction accepted at the first engineering review. During delivery, count tickets reopened for ambiguous requirements per accepted request. For innovation, track assumptions identified for an experiment before the team made a costly commitment. For speed to market, measure the median time from an approved bet to an engineering-accepted first slice, separating reviewer queue time from document preparation.
