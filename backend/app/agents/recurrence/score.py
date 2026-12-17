"""Hindsight searches semantically. These conservative rules score the returned evidence."""

import re
from dataclasses import dataclass
from hashlib import sha256


@dataclass(frozen=True)
class Weights:
    frequency: float = 0.30
    similarity: float = 0.25
    feature: float = 0.20
    cause: float = 0.15
    status: float = 0.10


def words(text):
    aliases = {
        "slowness": "slow",
        "sluggish": "slow",
        "slowly": "slow",
        "latency": "slow",
        "lags": "slow",
        "lag": "slow",
        "loading": "load",
        "loads": "load",
        "payments": "payment",
        "timed": "timeout",
        "timeouts": "timeout",
        "freezes": "freeze",
        "freezing": "freeze",
    }
    return {aliases.get(x, x) for x in re.findall(r"[a-z0-9]{3,}", text.lower())} - {
        "the",
        "and",
        "our",
        "again",
        "for",
        "has",
        "with",
        "from",
        "when",
        "can",
        "are",
        "that",
        "now",
        "this",
    }


def fingerprint(content):
    return sha256(" ".join(content.casefold().split()).encode()).hexdigest()


def analyze(issue, content, docs, weights=Weights(), *, reported_at=None):
    terms = words(issue["summary"] + " " + content)
    feature = words(issue["feature"])
    matches = []
    for doc in docs:
        m = doc["metadata"]
        if reported_at is not None and (
            not doc.get("occurred_at") or doc["occurred_at"] >= reported_at
        ):
            continue
        if doc["category"] not in ("feedback", "resolution"):
            continue
        shared = bool(feature & words(m.get("feature", "")))
        other = words(doc["content"])
        overlap = len((terms & other) - feature)
        cause = bool(
            issue.get("root_cause")
            and issue["root_cause"].casefold() == m.get("root_cause", "").casefold()
        )
        exact = m.get("fingerprint") == fingerprint(content)
        if exact or cause or (shared and overlap) or (not feature and overlap >= 3):
            matches.append((doc, shared, min(1, overlap / 2), cause, exact))
    ids = list(dict.fromkeys(str(d["feedback_id"]) for d, *_ in matches))
    tickets = list(
        dict.fromkeys(
            d["metadata"]["ticket_id"] for d, *_ in matches if d["metadata"].get("ticket_id")
        )
    )
    fixes = [str(d["source_id"]) for d, *_ in matches if d["category"] == "resolution"]
    unresolved = any(
        d["metadata"].get("status")
        in ("open", "draft", "approved", "review", "publishing", "uncertain")
        for d, *_ in matches
    )
    duplicate = next(
        (
            m[0]["metadata"].get("ticket_id")
            for m in matches
            if m[4]
            and m[0]["metadata"].get("status")
            in ("open", "draft", "approved", "review", "publishing", "uncertain")
        ),
        None,
    )
    score = round(
        weights.frequency * min(1, len(ids) / 2)
        + weights.similarity * max((m[2] for m in matches), default=0)
        + weights.feature * any(m[1] for m in matches)
        + weights.cause * any(m[3] for m in matches)
        + weights.status * bool(unresolved or fixes),
        3,
    )
    kind = "new"
    if matches:
        kind = "similar"
    if len(ids) >= 2 and score >= 0.55:
        kind = "recurring unresolved" if unresolved else "recurring"
    if fixes and reported_at is not None and score >= 0.5:
        kind = "possible regression"
    if reported_at is not None and any(
        (observed := d["metadata"].get("reopened_at")) and observed < reported_at
        for d, *_ in matches
    ):
        kind = "reopened"
    if duplicate:
        kind = "duplicate"
    reason = f"Matching reports: {len(ids)}. Verified fixes: {len(fixes)}."
    if kind == "possible regression":
        reason += " The report followed a verified fix. Check the cause before reusing it."
    elif kind == "reopened":
        reason += " GitHub reports a previously closed issue as open again."
    return {
        "kind": kind,
        "score": score,
        "confidence": "high"
        if score >= 0.75
        else "moderate"
        if matches
        else "insufficient history",
        "feedback_ids": ids,
        "ticket_ids": tickets,
        "resolution_ids": fixes,
        "link_to": duplicate,
        "reason": reason,
    }
