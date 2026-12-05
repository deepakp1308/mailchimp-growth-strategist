# Positioning and Messaging Agent

Use this agent when a PM or product marketer knows the target buyer and needs a message the buyer can understand and believe. Its work product connects an audience and its current alternative to a value proposition, evidence for specific claims and a plan for testing comprehension. Product marketing owns the final wording. A launch owner can reuse approved messaging in enablement once the claims have been reviewed.

## Why these decisions matter

| Problem | Cost to the business | PM or product marketing use |
| --- | --- | --- |
| A feature list starts with the implementation instead of the buyer's job. | A buyer may recognize individual features and still fail to understand why they should change how they work. | Start the message from the audience and its existing alternative. Test whether buyers can explain the benefit in their own words. |
| Differentiation depends on a claim with no defensible proof. | Unsupported claims create launch rework, undermine credibility and make downstream content hard to approve. | Examine the evidence attached to each claim, qualify uncertain wording and identify additional proof needed. |
| Reviewers rewrite copy based on their own preferences. | The team spends several cycles polishing a message without learning which promise a buyer understands. | Draft testable message alternatives and define a common comprehension task and evaluation context. |
| Approved wording and its limitations get separated during handoff. | Enablement teams can repeat an expanded or outdated promise in the field. | Preserve the source and status of claims beside the proposed narrative. |

## From buyer evidence to a message brief

Capture the decision in `brief`, for example the launch positioning question the team is trying to settle. Give each buyer observation, comparable alternative or permissible supporting record an ID under `evidence`. Use the [sample input](example.json) for the exact `facts` structure. A reference to a customer observation is evidence that the observation occurred. A claim about population-wide performance needs evidence appropriate to that wider claim.

The [domain rule](../../pm_agents/domains/positioning_messaging.py) validates the claim inputs and computes a review disposition. The [writing contract](spec.json) tells the model which sections the PM needs and how to connect statements to the case. The [runtime](../../pm_agents/runtime.py) checks citations, section minimums and the output gate. The [HTML artifact](../../pm_agents/artifacts.py) pairs the structured facts with candidate wording, supporting sources and open questions. This separation gives a reviewer two useful levers. They can revise the language without changing the underlying proof, or add evidence and rerun the claim review.

### Claim-level review

Under `facts`, supply `buyer`, `alternative` and uniquely identified `claims`. Each claim has a statement and a `proof` evidence ID, or null when supporting material is absent. Without any supported claim the gate is `HOLD_FOR_PROOF`. With at least one, the result can be `READY_FOR_BLIND_TEST`. Unsupported entries remain research hypotheses. In the sample, showing both local times has supporting evidence while the promised 50% time reduction has none. Review the two message variants for accidental repetition of the unproven promise as a fact.

## Use, review and handoff

```sh
python3 -m pm_agents run positioning-messaging --input agents/positioning-messaging/example.json --html message-brief.html
```

Run from the repository root. Use `python3 -m pm_agents serve` for the editable intake and a visual review. Inspect the [synthetic verification](../../verification/positioning-messaging.json). An acceptable brief names the buyer, describes the current alternative, carries evidence for its factual claims and specifies how to observe comprehension. Ask a reviewer to remove a supporting fact and check that the result exposes the evidence gap. Human reviewers authorize public wording and conduct any customer or channel test.

## How to measure success

Measure PM and PMM hours from evidence collection to approval, including corrections. In a blinded comparison, ask target buyers to identify the intended audience and value without repeating the copy back to them. Report correct interpretations divided by eligible participants for each variant. For innovation, count distinct value propositions that receive enough evidence to advance or be rejected. For speed to market, track elapsed time to approved launch copy and the fraction of downstream assets reopened because the claim or audience changed. In a live test, use qualified conversion with a defined denominator and comparable traffic.
