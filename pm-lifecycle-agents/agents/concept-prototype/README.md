# Concept and Prototype Agent

Give this agent a customer problem that the team has already selected. It creates two alternative experiences and a common evaluation task so a PM and designer can decide what to test. Its prototype is a pair of expandable HTML screen walkthroughs. Each describes the interaction the participant should see and the evidence behind the design choice. A product team can use the walkthroughs to decide where a higher-fidelity prototype would be worth the investment.

## What changes for the product team

| Problem | Consequence | How to use the output |
| --- | --- | --- |
| The first plausible solution becomes the default before the team explores competing approaches. | Engineering can invest in an interaction pattern when a different mechanism would solve the same job more directly. | Compare how the two concepts reach the customer outcome. Ask which design assumption would have to be true for each to succeed. |
| Prototype reviews compare artifacts of different fidelity, for different tasks. | Reviewers can prefer polish or a simpler task and mistake it for product value. | Give both walkthroughs the same starting conditions, observable task and completion criteria. |
| An attractive demonstration quietly assumes unavailable data or a customer behavior nobody has observed. | Teams discover a feasibility or desirability problem after they have already committed the work. | Follow citations on assumptions and put the least-supported one in front of participants first. |
| A review ends with two designs and no decision. | Another iteration adds screens without generating information. | Record the evidence that would advance, revise or stop a concept and who will make the call. |

## How a case becomes a prototype

Use the [example case](example.json) to see how to submit one `brief`, an `evidence` list of ID/text pairs, and structured `facts`. Summarize the customer, target outcome and current alternative in the brief. Give source material separate IDs so the reviewer can distinguish an observed constraint from an inferred preference. The [domain module](../../pm_agents/domains/concept_prototype.py) validates structured facts and determines the review gate.

The [agent contract](spec.json) defines the expected sections, including separate ordered steps for the two alternatives. The [runtime](../../pm_agents/runtime.py) asks the selected model to generate the proposal and checks its structure and evidence IDs. The [HTML renderer](../../pm_agents/artifacts.py) builds each walkthrough from the accepted step array, creates an expandable panel per screen and links the evidence notes to the material in the same artifact. A reviewer can inspect the result without network access after export.

### Intake and expected behavior

The example uses `user_job` to hold the customer outcome constant, `approaches` for the two mechanisms, `constraints` for design limits and `observable_success` for the shared task. Leave `approaches` empty to have the agent invent two mechanisms, as in the scheduling pilot, or supply exactly two distinct approach names for it to elaborate. Each walkthrough has at least three screen steps. The comparison should explain how the same user would demonstrate success in either design and which observation would invalidate each hypothesis. A structurally acceptable pair reaches `READY_FOR_CONCEPT_TEST`. That gate identifies a packet ready for researcher review. Participant sessions, accessibility evaluation and engineering review establish preference, access and feasibility separately.

## Try the comparison

```sh
python3 -m pm_agents run concept-prototype --input agents/concept-prototype/example.json --html concept-comparison.html
```

Run this from the repository root. For an editable workbench use `python3 -m pm_agents serve` and select the concept agent. Open each screen in order, identify the two different mechanisms, and try to falsify the stated assumptions from the supplied evidence. Read the [synthetic verification record](../../verification/concept-prototype.json) alongside the example to determine exactly what the run exercised.

## Acceptance and measurement

Accept a design packet when each alternative addresses the same customer job, offers a materially different interaction, identifies a risk the team can test, and has an observable end state. A researcher should be able to reuse the comparison task across both alternatives. Real customer preference and task success require participant sessions. Engineering assesses feasibility separately before committing to a build.

For productivity, compare elapsed design and PM hours through the first reviewable pair of concepts, including revision time. For innovation, record the share of reviews in which a second mechanism exposed a previously untested assumption or changed the selected approach. For speed to market, measure days from choosing a customer problem to agreeing on the next experiment. In participant testing, report task completions divided by attempts for each concept with the sample size, recruitment mix and assistance provided.
