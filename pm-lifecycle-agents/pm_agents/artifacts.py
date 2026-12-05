"""Generate portable evidence-linked reports without active scripts or external assets."""

from html import escape
from .rules import domain


def e(value):
    return escape(str(value), quote=True)


def concept_walkthrough(sections):
    panels = []
    for arm, heading in (
        ("concept_a_steps", "Concept A"),
        ("concept_b_steps", "Concept B"),
    ):
        pages = []
        for i, item in enumerate(sections[arm], 1):
            pages.append(
                f"<details><summary>Screen {i}</summary><p>{e(item['text'])}</p></details>"
            )
        panels.append(
            "<article><h3>" + heading + "</h3>" + "".join(pages) + "</article>"
        )
    return (
        '<section><h2>Screen walkthroughs</h2><div class="alternatives">'
        + "".join(panels)
        + "</div></section>"
    )


def render_artifact(slug, case, result):
    headers, rows = domain(slug).table(case["facts"])
    header = "".join('<th scope="col">' + e(k) + "</th>" for k in headers)
    body = "".join(
        "<tr>" + "".join("<td>" + e(v) + "</td>" for v in row) + "</tr>" for row in rows
    )
    evidence = case["evidence"]
    positions = {item["id"]: i for i, item in enumerate(evidence, 1)}
    sections = []
    for title, items in result["sections"].items():
        lines = []
        for item in items:
            refs = " ".join(
                f'<a href="#src-{positions[k]}">{e(k)}</a>'
                for k in item["evidence_ids"]
            )
            lines.append(f"<li>{e(item['text'])} <small>{refs}</small></li>")
        sections.append(
            f"<h2>{e(title.replace('_', ' ').title())}</h2><ul>{''.join(lines)}</ul>"
        )
    sources = "".join(
        f'<li id="src-{i}"><b>{e(item["id"])}</b> — {e(item["text"])}</li>'
        for i, item in enumerate(evidence, 1)
    )
    qs = (
        "".join("<li>" + e(v) + "</li>" for v in result["open_questions"])
        or "<li>No open questions recorded.</li>"
    )
    concepts = (
        concept_walkthrough(result["sections"]) if slug == "concept-prototype" else ""
    )
    title = e(slug.replace("-", " ").title())
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{title}</title>
<style>body{{font:16px/1.55 system-ui;color:#183c38;max-width:960px;margin:auto;padding:2rem;background:#fcfbf7}}h1,h2{{line-height:1.2}}h2{{margin-top:2rem}}table{{border-collapse:collapse;width:100%}}td,th{{border:1px solid #abbcb1;padding:.5rem;text-align:left;overflow-wrap:anywhere}}.table{{overflow:auto}}a{{color:#07594c}}li{{margin:.5rem 0}}summary{{cursor:pointer}}.alternatives{{display:grid;gap:1rem;grid-template-columns:repeat(auto-fit,minmax(230px,1fr))}}article,details{{border:1px solid #b3c5bb;padding:.6rem}}small{{white-space:normal}}@media print{{body{{max-width:none;padding:0}}}}</style></head>
<body><h1>{title}</h1><p>{e(case["brief"])}</p><h2>Recommendation</h2><p>{e(result["decision"])}</p><h2>Case facts</h2><div class="table"><table><thead><tr>{header}</tr></thead><tbody>{body}</tbody></table></div>{concepts}{"".join(sections)}<h2>Open questions</h2><ul>{qs}</ul><h2>Evidence supplied</h2><ol>{sources}</ol></body></html>"""
