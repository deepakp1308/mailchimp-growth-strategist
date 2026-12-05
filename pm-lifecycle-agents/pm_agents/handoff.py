"""Convert a completed agent recommendation into a source for another case."""


def as_evidence(record):
    result = record["result"]
    run_id = record["id"]
    # Include the original citation IDs so the recipient can inspect the originating
    # case. Send one representative statement per section with a bounded payload.
    lines = [
        f"Prior agent recommendation, not independent evidence. Source agent: {record['agent']}. Run: {run_id}.",
        f"Decision: {result['decision'][:2400]}",
    ]
    for key, items in result["sections"].items():
        if items:
            item = items[0]
            refs = ", ".join(item["evidence_ids"])
            line = f"{key}: {item['text'][:700]} [source-run evidence: {refs}]"
            if sum(map(len, lines)) + len(line) + len(lines) > 11900:
                break
            lines.append(line)
    return {"id": "run-" + run_id, "text": "\n".join(lines)}
