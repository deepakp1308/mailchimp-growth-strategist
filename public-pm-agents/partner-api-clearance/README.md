# Partner API Clearance Agent

A product manager proposing an API integration has to answer four practical questions. Which scopes can the app request? How long can it keep each class of data? When does it need consent? When must access expire? This prototype turns a proposed design and human-supplied excerpts of public provider documentation into an evidence ledger for the people making that decision.

The ledger gives each control an owner, shows which citations support it, and flags the design changes or documentation lookups needed before a review meeting. A human reviewer retains the decision on launch. Legal interpretation belongs with the appropriate human reviewer.

## Try the offline example

Run these commands from this directory with Python 3.10 or newer. The core uses the standard library and reads one local JSON file.

```sh
python3 clearance.py examples/episode-index.json --as-of 2026-12-05
python3 -B -m unittest -v
```

Birchcast is a fictional podcast catalog. The pilot requests two read scopes, stores episode metadata for 21 days, plans prior consent and proposes 30-day grants. All example citations use the reserved `.example` domain.

| Control | Result in the demo | What the owner needs to do |
| --- | --- | --- |
| Episode and show read scopes | Supported | The integration PM can trace each requested scope to its own clause. |
| Episode metadata retention | Hold | The data engineer needs to bring storage within the documented 14-day limit. |
| Prior consent | Review | The product designer needs to establish whether the publisher entitlement exception applies. |
| Grant expiry | Hold | The platform engineer needs a source covering episode indexing. The supplied 30-day grant policy covers bulk export. |

The aggregate decision is **hold**. The full JSON output records two supported controls, two holds and one interpretation question. The separately documented write scope is listed as unused. [Sample case](examples/episode-index.json) · [Offline ledger](examples/offline-ledger.json)

## Input contract

Create a version 1 JSON object with `version`, `proposal` and `evidence`. The sample case provides a copyable input. The CLI requires an explicit assessment date so the same case can be replayed at a later date.

| Proposal field | Meaning |
| --- | --- |
| `id`, `provider`, `api`, `purpose` | Lowercase identifiers for the proposal and the exact API context to assess. Version the API identifier if the documentation is versioned. |
| `public_docs_hosts` | Exact provider documentation hosts the reviewer recognizes. Include each legitimate host separately. |
| `permissions` | All requested API scope identifiers. |
| `datasets` | Each dataset's `name`, planned nonnegative `retention_days` and boolean `prior_consent`. Zero days permits a proposal for transient handling. |
| `access_days` | Maximum proposed grant lifetime in positive whole days. |
| `owners` | Accountable roles for `permission`, `retention`, `consent` and `expiry`. |

Each evidence item has a unique `id`, the applicable `provider`, `api` and `purpose`, a direct HTTPS document `url`, the original policy `excerpt` and the person or role that interpreted it in `interpreted_by`. Record when the excerpt was checked in `captured_on` and when the reviewer wants it rechecked in `recheck_on`. Evidence is usable from its capture date through the day before the recheck date. Source dates and the assessment date use ISO calendar dates.

The remaining three fields identify a single documented rule.

| `kind` | `subject` | `value` |
| --- | --- | --- |
| `permission` | Requested scope | `allow` or `deny` |
| `retention` | Dataset name | Maximum whole days, including zero |
| `consent` | Dataset name | `required` or `optional` for prior consent |
| `expiry` | `access-grant` | Maximum positive whole days |

Omitted evidence produces an open issue. Missing required fields, duplicate identifiers, unknown fields, inconsistent JSON types and invalid calendar dates are input errors. A successful assessment writes JSON to standard output and exits 0, including when the business decision is a hold. Input errors use standard error and exit 2.

## How the assessment works

1. **Validate the design.** The CLI checks identifiers, dates, types and uniqueness before building one row per requested permission, two rows per dataset and one grant-expiry row.
2. **Establish relevance.** A citation must cover the exact kind, subject, provider, API and purpose. Its URL must be a direct HTTPS document path on a declared host. The audit records the cause when context, host or freshness checks exclude a candidate.
3. **Check the terms.** A small English grammar compares the entire supplied excerpt with the annotated rule. It recognizes simple affirmative and negative scope statements, maximum retention periods, prior consent requirements and grant durations. For example, “Apps may retain episode-metadata for up to 14 days.” supports a 14-day annotation. Added exceptions, different units, negated permissions and differing limits trigger review if the text does not support the annotation.
4. **Compare the plan.** The engine compares usable values with the proposal. It records contradictory current sources for a reviewer to reconcile. A known restriction exceeded by the plan yields a hold even when an additional clause is ambiguous.
5. **Route the work.** Any hold yields `hold`. With no holds, a conflict or unresolved interpretation yields `needs_human_review`. When all controls are supported, the result is `ready_for_human_review`. Every result carries `human_decision: pending`.

The operator supplies full, context-preserving excerpts and identifies the applicable public host and purpose. The tool performs offline structural and textual checks. Source authenticity, omitted exceptions, the completeness of the requested scope and dataset inventory, and behavior of the deployed integration still require human verification. Broader agreements and jurisdiction-specific obligations are outside the four controls in this edition. Record dates represent the reviewer's excerpt window.

## Optional OpenAI review agenda

The offline report already includes the work to resolve each issue. The optional model prioritizes those questions for a meeting. It receives only unresolved rows from the fixed fictional example, including their citation quality and a short set of question choices per control. The input file is pinned by SHA-256. To inspect the entire outgoing instruction, data and output schema locally, run the following command.

```sh
python3 model_review.py --show-input
```

The portfolio's shared `pm-lifecycle-agents` transport supplies the model connection. A signed-in Codex CLI can run the example from its normal location in the portfolio checkout.

```sh
python3 model_review.py --provider codex
```

For a standalone copy, point the command at a trusted local checkout of the released transport. The Responses transport also accepts an OpenAI API credential via its standard `OPENAI_API_KEY` environment variable.

```sh
python3 model_review.py --provider codex --provider-lib /path/to/pm-lifecycle-agents
python3 model_review.py --provider responses --provider-lib /path/to/pm-lifecycle-agents
```

The Codex transport runs in an empty temporary directory and audits its event stream. An accepted run has zero tool calls. The response schema lets the model reorder unresolved controls and select a question for each. A local validator requires every unresolved control exactly once, requires its original evidence IDs including excluded citations, rejects extra fields, and supplies the displayed owner and question text from the local ledger and question catalog. Decisions and human-review state always come from the offline assessment.

In the captured run, `gpt-6-sol` put the retention redesign first, followed by the missing expiry terms and the consent exception. It made zero tool calls and returned 146 output tokens. The receipt contains the model identifier, usage and fingerprints of the exact response, request components and deterministic report. The tests replay the saved response against the case and verify those fingerprints. Future runs can choose another valid ordering. [Captured run and receipt](examples/openai-review.json) · [Exact model response](examples/model-response.json)

## Evaluating the prototype

| Measure | How to evaluate it |
| --- | --- |
| Evidence coverage | Count supported, held and review rows against the expected inventory for a case. The example produces all five expected rows. |
| Incorrect readiness | Remove a required source, move it outside its review window or substitute a different purpose. A case with no other supporting source must stay on hold. |
| Interpretive uncertainty | Compare two current citations with incompatible limits or add a qualifying exception. The reviewer should see the conflict and its citations. |
| Actionability | Ask a reviewer to identify the owner, cited constraint and next action for each open row. Measure time to prepare a review agenda against their current workflow. |
| Model boundary | Replay model replies that invent citations, drop a blocker or change a decision. Each should fail local validation. |

The included tests exercise those decision boundaries and verify the checked-in outputs. Review preparation time, agreement with independent reviewers and production impact would require a separate study with representative cases.
