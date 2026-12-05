# Developer Portal Benchmark

This independently built public edition answers a practical documentation question. Given the same developer tasks, which answers can a reader recover from the supplied guides, and where does a correct answer lack evidence? A product manager can compare two snapshots before commissioning a documentation change, then score a revised snapshot using the same tasks.

## What the benchmark measures

- **A guide can describe a feature without explaining the first working request.** Ask for the method and path together. The model must return an answer and quote its source.
- **Missing authorization details slow down integration.** Ask for the permission name and check it against a reference answer. An answer inferred from common API conventions receives no credit without a supporting passage.
- **Troubleshooting guidance can disappear between revisions.** Include a concrete recovery task, such as identifying the advertised rate-limit response header. Preserve the model's abstention when the guide omits it.
- **Comparisons can favor a familiar portal.** Each snapshot receives the same tasks in a separate inference call. The model sees only that portal’s page excerpts and the questions. The case author supplies a reference answer for each task and checks that it is current.

## Run a comparison

Use Python 3.10 or newer. From this directory in the published repository, authenticate the Codex CLI with an OpenAI account, then run the following commands.

```sh
python3 benchmark.py example.json --provider codex > my-run.json
python3 benchmark.py example.json --replay my-run.json
python3 -m unittest -v test_benchmark
```

The alternative `--provider responses` uses `OPENAI_API_KEY`. You can specify a model with `--model`. Both providers send the supplied task questions and page excerpts to OpenAI. Use only material you may share. The shared provider is in the [lifecycle workbench](../../pm-lifecycle-agents/pm_agents/providers.py). When running the folder separately, pass `--provider-lib /path/to/pm-lifecycle-agents`. Replaying a receipt and running the unit tests only need the Python standard library.

## Input and architecture

The [example](example.json) contains two fictional guides and three identical tasks. Each portal has a unique ID, pages with stable IDs and captured text, and a reference value for every task. Use short literal values for this edition. Save a new case file for each revision. The agent evaluates supplied snapshots and makes no requests to the portals.

1. The CLI rejects duplicate identifiers, empty pages and gaps in the reference answers. Each call receives an allowlisted payload of questions and the current snapshot.
2. The transport requests a structured answer containing the task ID, short answer, page ID and exact supporting quotation. Reference answers are kept out of the model request.
3. The scorer requires an answer for every task. A supported answer must match the reference after case and whitespace normalization, quote text present in the named page, and include the reference value in that quote. It records a wrong value, unsupported evidence or an unanswered task separately. The quote check is literal. A human reviewer should examine ambiguous or negated passages.
4. The receipt contains a case hash, per-snapshot input hashes, model-call records, submitted answers, quotes and scores. Replay checks the case hash and recomputes each scorecard. It provides a reproducible check on scoring; it does not authenticate the author of the receipt.

## How to use the result

Supported-answer rate is the count of answers with matching evidence divided by the number of tasks. Compare rates together with the individual misses. Assign a documentation issue for each material miss, revise the page, and rerun the same tasks. Measure the change in supported tasks, the number of fixes confirmed on the next run, and reviewer agreement on a sample. To evaluate business impact, separately observe first successful integration time and documentation-related support volume for comparable developer cohorts.

## Verification

The [unit tests](test_benchmark.py) cover missing cases, bad citations, duplicate tasks, oracle isolation, per-portal calls and rejected tool use. The [saved OpenAI pilot](pilot.json) can be replayed with `python3 benchmark.py example.json --replay pilot.json`. The fixture exercises documentation findability on a fictional API. Production developer task success requires separate observation.

In the saved run, Aster supported all three answers. Birch supported two. Its guide described the rate limit but omitted the response header, and the model left that task unanswered. The two OpenAI calls used separate snapshots.
