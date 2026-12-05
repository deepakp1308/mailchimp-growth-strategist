# Product management lifecycle agents

Seven workflows turn a product decision and its evidence into a reviewable deliverable. Each has an independent input contract, a Python decision policy, an OpenAI reasoning step, an acceptance validator, a browser workspace and an exportable HTML packet. A PM can use any one agent on its own or hand a completed result to another as cited evidence.

| Agent | Deliverable and decision owner |
| --- | --- |
| [Customer Research Planner](agents/research-planner/README.md) | A sampling plan, neutral interview guide and consent/readiness check for the researcher. |
| [Concept and Prototype Agent](agents/concept-prototype/README.md) | Two competing interaction designs, expandable screen walkthroughs and a comparison task for product and design. |
| [Requirements and Acceptance Agent](agents/requirements-acceptance/README.md) | A scoped engineering contract with traceable requirements, happy-path and error-path acceptance tests. |
| [Delivery Blocker Agent](agents/delivery-blocker/README.md) | An owner-and-date register, escalation draft and evidence needed to close each impediment. |
| [Positioning and Messaging Agent](agents/positioning-messaging/README.md) | Two buyer-facing message drafts, a claim substantiation record and a blinded comprehension test for PMM. |
| [Launch Readiness and Enablement Agent](agents/launch-readiness/README.md) | A critical-check register, support and enablement handoffs, and a rollback decision packet for the launch owner. |
| [Migration and Retirement Agent](agents/migration-retirement/README.md) | A cohort parity and task-success review, wave or sunset recommendation, and recovery and communications plan. |

![Customer Research Planner workspace with editable case intake, linked evidence and provider selection](prototype/workbench.png)

## Run the workbench

From the **pm-lifecycle-agents** directory in the checkout, run the following command with Python 3.11 or newer. The application uses the Python standard library.

```sh
python3 -m pm_agents serve --port 8765
```

Open [the local workbench](http://127.0.0.1:8765). Choose an agent and inspect its recorded synthetic pilot immediately. For a new run, edit the brief, evidence and structured facts, then choose **Run agent**. Inspect the recommendation, source IDs, computed case table and open questions before exporting the deliverable. Move a finding into another workspace using the handoff control. Its run ID travels with the evidence, and the receiving case retains its own facts.

**Model connection.** The default transport uses an installed, signed-in OpenAI Codex CLI on the system path. An isolated, ephemeral turn requests a constrained JSON output; the run audit rejects tool activity. To use the OpenAI Responses API, make `OPENAI_API_KEY` available to the local process, select the API transport, and choose a model you can access that supports structured output. The Responses adapter calls the provider directly. A failure is surfaced to the operator. The included live pilots used the Codex transport.

**GitHub connection.** The optional issue importer uses an existing authenticated GitHub CLI installation. Select a readable issue URL, inspect the imported evidence and choose whether to include it in a model run. Importing reads the issue title, state and bounded body. The importer does not post to it. Both supported GitHub hosts use the login associated with their respective host. A file-based or hand-entered case works without GitHub connectivity.

**Data boundary.** Running inference sends the case supplied by the operator to the selected OpenAI service. The browser, SQLite history and artifact viewer run locally. Select source material appropriate for the account in use. The project contains fictional examples. A packet recommends a human action; contacting participants, accepting engineering scope, changing a feature flag, moving a customer or retiring a service remains with the authorized owner.

## Command-line use

```sh
python3 -m pm_agents list
python3 -m pm_agents run requirements-acceptance \
  --input agents/requirements-acceptance/example.json \
  --output /tmp/requirements-result.json --html /tmp/requirements-packet.html
python3 -m pm_agents import-issue https://github.com/OWNER/REPOSITORY/issues/NUMBER
python3 -m pm_agents evidence-from-run RUN_ID
python3 -m unittest discover -s tests -v
```

The JSON output includes the case, result, artifact, model identity, input digest, provider audit and run ID. Default history lives in `.local/runs.sqlite3`; use `--db` or `PM_AGENTS_DB` to select a different database. The HTML export is self-contained and remains readable offline. No external model call is required to replay the acceptance tests.

## Execution architecture

1. **Intake and source binding.** A case has a brief, uniquely identified evidence records, and domain-specific facts. The runtime validates their types and bounds. Domain policies check facts such as consent state, dates, eligibility denominators, attestation and proof references. [Runtime](pm_agents/runtime.py) · [Issue importer](pm_agents/sources.py)
2. **Decision policy.** The selected agent computes the permissible disposition before inference. Missing critical evidence, overdue blockers, or unfulfilled parity requirements have explicit outcomes. Human sign-off remains separate. [Decision rules](pm_agents/rules.py) · [Seven domain policies](pm_agents/domains/)
3. **Reasoning and acceptance.** The model sees its own agent contract, validated case and required decision prefix. Each output item must cite known evidence. The runtime checks the output sections, minimum content, unique items and case-specific invariants. An invalid result gets a bounded correction attempt before the run fails. [Providers](pm_agents/providers.py) · [Agent contracts](agents/)
4. **Persistence and handoff.** Valid results are recorded transactionally in SQLite and rendered into an escaped HTML packet. A handoff packages prior recommendations with provenance so a downstream PM can inspect the original decision. [Renderer](pm_agents/artifacts.py) · [Handoff](pm_agents/handoff.py) · [Local server](pm_agents/web.py)

## Acceptance and adoption

Each agent includes a fictional input, an actual signed-in OpenAI pilot receipt, and tests for its decision boundaries. The suite replays stored results against their current input digest, domain gate and evidence references. It also covers malformed inputs, failed provider calls, local storage, read-only source import, CLI and HTTP behavior. [Verification results](verification/README.md) · [Test suite](tests/)

For a team pilot, pair comparable manual and assisted cases. Record preparation and correction time, blind-review output quality, and follow the resulting decision to closure. Each agent guide defines a task-specific measure and guardrail. The recorded pilots demonstrate working software on the stated cases. Production approval, fieldwork outcomes, business lift and time saved require operational measurement.
