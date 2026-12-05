#!/usr/bin/env python3
"""Build a review ledger from a proposal and operator-supplied public evidence."""

import argparse
from collections import Counter
from datetime import date
import ipaddress
import json
from pathlib import Path
import re
import sys
from urllib.parse import urlsplit


class InputError(ValueError):
    pass


def obj(value, fields, label):
    if not isinstance(value, dict) or set(value) != set(fields.split()):
        raise InputError(f"{label} must contain exactly: {fields}")
    return value


def words(value, label):
    if not isinstance(value, str) or not value.strip() or value.strip() != value:
        raise InputError(f"{label} must be a non-empty string without surrounding whitespace")
    return value


def token(value, label):
    if not re.fullmatch(r"[a-z][a-z0-9_.-]{0,79}", words(value, label)):
        raise InputError(f"invalid identifier for {label}: {value!r}")
    return value


def number(value, label, minimum=0):
    if type(value) is not int or value < minimum:
        raise InputError(f"{label} must be an integer >= {minimum}")
    return value


def calendar_day(value):
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise InputError("dates must use YYYY-MM-DD")
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise InputError(f"invalid calendar date: {value}") from exc


def rows(value, label, nonempty=False):
    if not isinstance(value, list) or (nonempty and not value):
        raise InputError(f"{label} must be {'a non-empty list' if nonempty else 'a list'}")
    return value


def distinct(values, label):
    if len(values) != len(set(values)):
        raise InputError(f"duplicate {label}")


def valid_host(value):
    if not isinstance(value, str) or value.lower() != value or len(value) > 253:
        return False
    parts = value.split(".")
    if len(parts) < 2 or parts[-1] in {"local", "internal", "localhost", "lan", "home", "arpa"}:
        return False
    try:
        ipaddress.ip_address(value)
        return False
    except ValueError:
        pass
    return (parts[-1].isalpha() and len(parts[-1]) >= 2
            and all(re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", part)
                    for part in parts))


CONTEXT = ("provider", "api", "purpose")
KINDS = ("permission", "retention", "consent", "expiry")


def validate(data):
    obj(data, "version proposal evidence", "case")
    if type(data["version"]) is not int or data["version"] != 1:
        raise InputError("unsupported case version")
    p = obj(data["proposal"],
            "id provider api purpose public_docs_hosts permissions datasets access_days owners",
            "proposal")
    for name in ("id", *CONTEXT):
        token(p[name], name)
    hosts = rows(p["public_docs_hosts"], "public_docs_hosts", True)
    if not all(valid_host(host) for host in hosts):
        raise InputError("public_docs_hosts must contain exact lowercase DNS host names")
    distinct(hosts, "documentation host")
    scopes = rows(p["permissions"], "permissions", True)
    for scope in scopes:
        token(scope, "permission")
    distinct(scopes, "permission")
    datasets = rows(p["datasets"], "datasets", True)
    for d in datasets:
        obj(d, "name retention_days prior_consent", "dataset")
        token(d["name"], "dataset")
        number(d["retention_days"], "retention_days")
        if type(d["prior_consent"]) is not bool:
            raise InputError("prior_consent must be true or false")
    distinct([d["name"] for d in datasets], "dataset")
    number(p["access_days"], "access_days", 1)
    for owner in obj(p["owners"], " ".join(KINDS), "owners").values():
        words(owner, "owner")
    evidence = rows(data["evidence"], "evidence")
    for e in evidence:
        obj(e, "id provider api purpose url captured_on recheck_on interpreted_by excerpt kind subject value",
            "evidence item")
        for name in ("id", *CONTEXT, "subject"):
            token(e[name], name)
        for name in ("url", "interpreted_by", "excerpt"):
            words(e[name], name)
        calendar_day(e["captured_on"])
        calendar_day(e["recheck_on"])
        k, v = e["kind"], e["value"]
        if k == "permission" and v in ("allow", "deny"):
            continue
        if k == "consent" and v in ("required", "optional"):
            continue
        if k in ("retention", "expiry"):
            number(v, k, int(k == "expiry"))
            continue
        raise InputError(f"unsupported kind or value in {e['id']}")
    distinct([e["id"] for e in evidence], "evidence ID")


def read_case(path):
    def unique(pairs):
        result = {}
        for k, v in pairs:
            if k in result:
                raise InputError(f"duplicate JSON key: {k}")
            result[k] = v
        return result
    return json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=unique)


def source_issues(e, p, as_of):
    issues = []
    try:
        u = urlsplit(e["url"])
        proper_url = (u.scheme == "https" and u.netloc in p["public_docs_hosts"]
                      and bool(u.path.strip("/")) and not u.query and not u.fragment
                      and not any(c.isspace() or c == "\\" or ord(c) < 32 for c in e["url"]))
    except ValueError:
        proper_url = False
    if not proper_url:
        issues.append("Use a direct HTTPS document path on an exact declared provider host.")
    for field in CONTEXT:
        if e[field] != p[field]:
            issues.append(f"The source {field} differs from the proposal.")
    start, end = calendar_day(e["captured_on"]), calendar_day(e["recheck_on"])
    if not start <= as_of < end:
        issues.append("The assessment date falls outside the evidence review window.")
    return issues


def text_support(e):
    """Narrow literal anchors. Qualifiers or unmatched text require human interpretation."""
    s = re.escape(e["subject"])
    k, v = e["kind"], e["value"]
    if k == "permission":
        verb = "may" if v == "allow" else "must not"
        pattern = rf"(?:apps|applications) {verb} request (?:the )?{s}(?: scope)?"
    elif k == "retention":
        pattern = rf"(?:apps|applications) may retain {s} for (?:up to|at most) {v} days?"
    elif k == "consent":
        requirement = "required" if v == "required" else "optional"
        pattern = rf"prior consent is {requirement} for {s}"
    else:
        pattern = rf"access grants expire after {v} days?"
    return bool(re.fullmatch(pattern + r"\.?", " ".join(e["excerpt"].split()), re.IGNORECASE))


def controls(p):
    for scope in sorted(p["permissions"]):
        yield "permission", scope, "allow"
    for d in sorted(p["datasets"], key=lambda item: item["name"]):
        yield "retention", d["name"], d["retention_days"]
        yield "consent", d["name"], d["prior_consent"]
    yield "expiry", "access-grant", p["access_days"]


def comparison(kind, planned, limit):
    if kind == "permission":
        return limit == "allow", "Remove the prohibited scope or redesign the operation."
    if kind == "consent":
        return limit == "optional" or planned, "Add prior consent for this dataset and reassess."
    correction = ("Shorten storage time and update the deletion design." if kind == "retention"
                  else "Shorten the grant lifetime and update the expiration design.")
    return planned <= limit, correction


def assess(data, as_of):
    validate(data)
    p, evidence = data["proposal"], data["evidence"]
    ledger, used = [], set()
    for kind, subject, planned in controls(p):
        evaluation = []
        accepted = []
        uncertain = []
        for e in sorted(evidence, key=lambda item: item["id"]):
            if (e["kind"], e["subject"]) != (kind, subject):
                continue
            used.add(e["id"])
            issues = source_issues(e, p, as_of)
            if issues:
                quality = "excluded"
            elif not text_support(e):
                quality = "interpretation_needed"
                issues = ["The supplied excerpt does not unambiguously match the annotated rule."]
                uncertain.append(e["id"])
            else:
                quality = "usable"
                accepted.append(e["value"])
            evaluation.append({**e, "quality": quality, "issues": issues})
        limits = sorted(set(accepted))
        if len(limits) > 1:
            status, reason, action = ("review", "Current matching sources give conflicting rules.",
                                      "Reconcile versions and applicability with the provider documentation.")
        elif limits and not comparison(kind, planned, limits[0])[0]:
            status, reason, action = ("hold", "The proposal exceeds a documented restriction.",
                                      comparison(kind, planned, limits[0])[1])
        elif uncertain:
            status, reason, action = ("review", "At least one relevant excerpt needs interpretation.",
                                      "Read the full cited clause and resolve qualifications or annotation errors.")
        elif not limits:
            status, reason, action = ("hold", "No current, matching evidence establishes this control.",
                                      "Supply a dated, applicable provider excerpt for this requirement.")
        else:
            status, reason, action = ("supported", "The planned setting fits the supplied evidence.",
                                      "Confirm the cited terms and implementation during human review.")
        ledger.append({"id": f"{kind}/{subject}", "kind": kind, "subject": subject,
                       "planned": planned, "evidence_values": limits, "status": status,
                       "reason": reason, "owner": p["owners"][kind], "next_step": action,
                       "evidence": evaluation})
    counts = Counter(row["status"] for row in ledger)
    if counts["hold"]:
        decision = "hold"
    elif counts["review"]:
        decision = "needs_human_review"
    else:
        decision = "ready_for_human_review"
    return {"version": 1, "proposal": p["id"], "as_of": as_of.isoformat(), "decision": decision,
            "human_decision": "pending", "counts": {k: counts[k] for k in ("hold", "review", "supported")},
            "ledger": ledger,
            "unused_evidence": sorted(e["id"] for e in evidence if e["id"] not in used)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", type=Path)
    parser.add_argument("--as-of", required=True, metavar="YYYY-MM-DD")
    args = parser.parse_args()
    try:
        result = assess(read_case(args.case), calendar_day(args.as_of))
    except (OSError, ValueError) as exc:
        parser.exit(2, f"Invalid case: {exc}\n")
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
