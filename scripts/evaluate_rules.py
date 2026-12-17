"""Small, deterministic decision fixtures. No provider calls or database required."""

import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app.agents.prioritization.rules import assess
from app.agents.recurrence.score import analyze, fingerprint

now = datetime(2026, 12, 17, tzinfo=UTC)
text = "Slow dashboard loading orders"
issue = {"summary": text, "feature": "dashboard", "severity": "medium", "urgency": "low"}


def record(key, category="feedback", days=-1, **metadata):
    return {
        "feedback_id": key,
        "source_id": key,
        "category": category,
        "occurred_at": now + timedelta(days=days),
        "metadata": {"feature": "dashboard", **metadata},
        "content": "Dashboard loads orders slowly",
    }


one = record("first")
two = record("second")
cases = [
    ([], "new", "medium"),
    ([{**one, "content": "Dashboard color changed"}], "new", "medium"),
    ([record("chat", "preference")], "new", "medium"),
    ([one], "similar", "medium"),
    ([one, two], "recurring", "high"),
    ([one, record("other", status="open")], "recurring unresolved", "high"),
    ([record("prior", "resolution")], "possible regression", "high"),
    ([record("later", "resolution", days=1)], "new", "medium"),
    ([record("same", "resolution", days=0)], "new", "medium"),
    ([record("again", status="open", reopened_at=now - timedelta(hours=1))], "reopened", "high"),
    (
        [record("earlier", status="open", ticket_id="t1", fingerprint=fingerprint(text))],
        "duplicate",
        "medium",
    ),
]


def main():
    repeat = {"recurring", "recurring unresolved", "possible regression", "reopened"}
    correct = agreed = tp = fp = fn = 0
    for docs, label, level in cases:
        result = analyze(issue, text, docs, reported_at=now)
        got = result["kind"]
        correct += got == label
        agreed += assess(issue, result)["level"] == level
        tp += got in repeat and label in repeat
        fp += got in repeat and label not in repeat
        fn += got not in repeat and label in repeat
        if got != label:
            print(f"Expected {label}, got {got}")
    print(
        f"Rule fixtures only · classification {correct}/{len(cases)} · priority {agreed}/{len(cases)}"
    )
    print(
        f"Repeat precision {tp / (tp + fp) if tp + fp else 0:.2f} · recall {tp / (tp + fn):.2f} · TP {tp}, FP {fp}, FN {fn}"
    )
    if correct != len(cases) or agreed != len(cases):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
