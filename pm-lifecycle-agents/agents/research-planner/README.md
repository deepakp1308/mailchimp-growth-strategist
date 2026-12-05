# Customer Research Planner

Use this agent when an upcoming product decision depends on something the team has yet to learn from customers. A PM provides the decision, who owns it, the proposed participants, and the evidence that led the team to ask the question. The agent prepares a study for researcher review. The useful handoff is a guide another person could use to learn something that would actually change the decision. The researcher handles recruitment, consent and interviews. Completed observations can then feed a separate synthesis workflow.

## Where the plan earns its time

| Problem | Why it matters | What the PM gets |
| --- | --- | --- |
| A feature request has turned into a study topic before anyone has stated the uncertainty. | Interviews can confirm that customers like an idea while leaving the original investment choice unresolved. | A link from the pending decision to a question that could change it. |
| Convenient participants dominate the proposed sample. | A team can spend a sprint learning about people who would never face the problem. | Recruitment segments, target counts, availability and visible shortfalls that a researcher can challenge. |
| Questions describe the proposed feature or imply a preferred answer. | Agreement can look like evidence and steer the team away from a simpler intervention. | A draft guide that asks about recent behavior and invites an example that contradicts the team's belief. |
| Consent or recruitment readiness is assumed. | Scheduling sessions prematurely creates avoidable rescheduling and can erode customer trust. | A fieldwork gate grounded in the supplied consent state and available participants. |

## From intake to a researcher-ready packet

The shared intake has three parts. Use `brief` for the live decision and deadline. Use `evidence` for discrete observations with stable IDs, such as a research request or a summarized support pattern. Under `facts`, provide `decision_owner`, `consent` and `segments`. Each segment has a name, a target quota, the number available, and a source ID. The [example](example.json) shows the exact types and a fictional case.

The [domain rule](../../pm_agents/domains/research_planner.py) computes shortfall separately for each segment. Pending consent or too few available participants in any segment yields `HOLD_FIELDWORK`. Otherwise the result can be `READY_FOR_RESEARCHER_REVIEW`. A surplus in one segment cannot cover a shortfall in another. The [agent specification](spec.json) gives the model the writing task and defines the required output sections. The [runtime](../../pm_agents/runtime.py) checks the case, validates each section and checks its source IDs before recording a successful run. The HTML artifact puts the segment arithmetic beside the plan for review.

### Read the sample before fieldwork

The fictional case targets four first-time coordinators and three returning coordinators. It lists six and two available, respectively. The second segment is short by one and consent is pending. The expected gate is `HOLD_FIELDWORK`. Use the study design to review the competing explanations, the sample plan to resolve the shortfall and the four or more interview prompts to check for leading language. The final handoff should explain how anonymized notes reach the researcher responsible for synthesis.

## Use and acceptance

From the repository root, try the synthetic case.

```sh
python3 -m pm_agents run research-planner --input agents/research-planner/example.json --html research-plan.html
```

For visual review, run `python3 -m pm_agents serve`, select the planner and inspect the saved example or edit the intake for a fresh model run. A researcher should be able to name the decision owner, reconstruct each sample target, identify what would disconfirm the hypothesis and use the guide without improvising the central research question. As a negative check, change consent to `pending` or reduce availability below a segment's quota and confirm that fieldwork is held. Review the checked-in [synthetic run](../../verification/research-planner.json) for the execution boundary.

## Measure the benefit in a pilot

Across four comparable studies, record PM and researcher minutes from intake to an approved guide, including revisions. Have a second researcher count leading questions and score whether each guide could resolve the original decision. For innovation, measure the fraction of completed studies that surface evidence changing a product assumption. For speed to market, compare elapsed days from request to the first qualified, consented session. Sampling and participant response time can dominate elapsed time, so record those waits separately from drafting time.
