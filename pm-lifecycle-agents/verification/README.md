# Acceptance evidence

Seven independently runnable agents were exercised in sequence on fictional scheduling-product cases on December 5, 2026. Each receipt includes the full case, generated result, HTML packet, model identity, provider audit, input digest and run ID. Each model-output item links back to case evidence. The outputs received an additional case-specific review against the conditions below.

| Agent and receipt | Computed disposition | OpenAI model | Model attempts |
| --- | --- | --- | --- |
| [Customer Research Planner](research-planner.json) | `HOLD_FIELDWORK` | gpt-6-sol | 1 |
| [Concept and Prototype Agent](concept-prototype.json) | `READY_FOR_CONCEPT_TEST` | gpt-6-sol | 1 |
| [Requirements and Acceptance Agent](requirements-acceptance.json) | `HOLD_FOR_CLARIFICATION` | gpt-6-sol | 1 |
| [Delivery Blocker Agent](delivery-blocker.json) | `ESCALATE` | gpt-6-sol | 1 |
| [Positioning and Messaging Agent](positioning-messaging.json) | `READY_FOR_BLIND_TEST` | gpt-6-sol | 1 |
| [Launch Readiness and Enablement Agent](launch-readiness.json) | `HOLD_LAUNCH` | gpt-6-sol | 1 |
| [Migration and Retirement Agent](migration-retirement.json) | `HOLD_MIGRATION` | gpt-6-sol | 1 |

## Case-specific review

### Customer Research Planner

The proposed study holds fieldwork and tests rival explanations for a redesign before committing to it.

- Disposition is HOLD_FIELDWORK and consent is pending.
- Two participants are available against a returning-coordinator quota of three, and the report identifies a shortfall of one.
- Four proposed interview prompts ask about a recent event or an actual workaround; they avoid assuming a purchase or prescribing a feature.
- The design names two competing explanations, existing workarounds and calendar-access failures.

### Concept and Prototype Agent

The open-ideation input yielded different interaction mechanisms with the same measurable task and a counterbalanced comparison.

- The input offered no approach names. Two candidate concepts were generated.
- The first route guides setup before slot selection; the second opens an immediately editable preview. Each has three ordered screens.
- Both final screens explicitly use simulated confirmation with no calendar write.
- The comparison specifies an identical unassisted task and counterbalances presentation order.

### Requirements and Acceptance Agent

The contract preserves the agreed preview behavior and explicitly retains the unknown-time-zone behavior as a proposed criterion for human decision.

- The output holds for clarification and identifies the owner of REQ-2 as Scheduling PM.
- Both requirement IDs appear in Given/When/Then checks; the unknown-zone tests are explicitly provisional.
- Scope retains both invitation sending and bulk events as exclusions.

### Delivery Blocker Agent

The escalation distinguishes an overdue owned dependency from an unassigned request and leaves both closures open.

- The case is dated December 5. The December 3 quota issue is overdue and remains with the Integration lead.
- BLK-2 identifies its owner as unassigned and describes December 8 as the ownership-request deadline.
- A separate closure test exists for each blocker. Both still require evidence.

### Positioning and Messaging Agent

The two message drafts retain prototype-scoped preview evidence and reserve the 50% speed claim for separate proof.

- The claim audit marks CLM-1 as observed only in the prototype and CLM-2 as unsupported.
- Two distinct wording variants use CLM-1, with neither including the unproven halved-time claim.
- The blind test proposes randomized presentation order, unaided paraphrase and a decision threshold of 70% comprehension plus a 10-point lead.

### Launch Readiness and Enablement Agent

The release holds for the missing critical Support review and retains the ready rollback item and noncritical notes as separate states.

- HOLD_LAUNCH is driven by missing SUPPORT; marketing NOTES are separately reported as missing and noncritical.
- The readiness record identifies ROLLBACK as ready and preserves the rehearsal observation that existing appointments stay intact.
- Rollback monitoring retains the supplied greater-than-1%-per-rolling-hour condition and identifies the on-call engineer.

### Migration and Retirement Agent

The report correctly holds the requested sunset on incomplete ADVANCED parity and distinguishes healthy STANDARD performance from completed migration.

- The STANDARD review reproduces 36/40 migrated and 76/80 successful tasks (95%) with zero critical incidents.
- The ADVANCED review reproduces 2/12 migrated and 4/4 observed tasks and reports missing custom work-week parity.
- The requested sunset is held; both proposed waves retain a 90% per-cohort performance floor and zero-tolerance guardrail for critical incidents.
- The sunset proposal names the Scheduling service owner and calls for approval before the next transition.

## Browser-to-model acceptance

A second fictional launch case was submitted through the running browser workbench. After a distinct support attestation was supplied to resolve the original hold, the server returned HTTP 201, saved the run to SQLite and displayed the validated deliverable in its sandboxed artifact viewer. The decision was predefined as a **human go/no-go review**, which still requires the release owner to decide.

- Run ID: `755c6e2b32ea4dd69fef463f3bf4abaa`
- Model: `gpt-6-sol`
- Decision: READY_FOR_GO_NO_GO_REVIEW — Proposed HOLD for the customer pilot until Product marketing's notes are reviewed and the scheduling lead makes the human go/no-go decision. Both designated critical checks are ready; customer-facing notes remain missing.
- Canonical input SHA-256: `b95f94affc83e72d650502c8b2cc44f25e59b0f1235358cb97658fa7875bd37f`

## Reproduce the checks

```sh
python3 -m unittest discover -s tests -v
python3 -m pm_agents serve --port 8765
```

The offline suite checks boundary and malformed cases, independent closure references, no-proof messaging, readiness and rollback thresholds, model rejection and retry, concurrency, UI/API contracts, GitHub source validation, and saved pilot replay. The recorded browser checks cover all seven workspaces, responsive navigation, source import wiring, downloads and cross-agent handoff. Read-only GitHub issue imports were also exercised against both supported hosts. Imported issue bodies are excluded from these examples.

A single successful pilot per agent does not estimate real-world accuracy. Research quality, actual customer behavior, engineering or legal approval, business outcomes and elapsed time saved should be measured in the intended operating team.
