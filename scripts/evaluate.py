"""Read a local synthetic comparison. No model, memory or publication writes."""

import json
import os
from hashlib import md5
from pathlib import Path
from uuid import UUID

import httpx
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env")
if os.environ.get("APP_MODE") != "local":
    raise SystemExit("Use a local demo database.")


def seed_id(name):
    """Match the deterministic IDs in database/seed/demo.sql."""
    return str(UUID(md5(name.encode(), usedforsecurity=False).hexdigest()))


def score_seed(feedback, data):
    """Count source matches for one labelled example, without scoring model prose."""
    expected = {
        ("feedback", seed_id("feedback1")),
        ("preference", seed_id("feedback2")),
        ("promise", seed_id("feedback3")),
        ("feedback", seed_id("feedback4")),
        ("resolution", seed_id("feedback1")),
    }
    if feedback["external_reference"] == "synthetic-post-verification-2":
        expected.update({("feedback", seed_id("feedback5")), ("resolution", seed_id("feedback5"))})
    relevant = {source for kind, source in expected if kind == "feedback"}
    hits = {(m["category"], m["feedback_id"]) for m in data["evidence"]}
    decision = data["decisions"][0]
    matched = set(decision["recurrence"]["feedback_ids"])
    return {
        "client_project_match": feedback["client_id"] == seed_id("client1")
        and feedback["project_id"] == seed_id("project1"),
        "category_match": decision["issue"]["category"] == "bug",
        "priority_match": decision["priority"]["level"] == "high",
        "evidence_precision": len(hits & expected) / len(hits) if hits else None,
        "evidence_recall": len(hits & expected) / len(expected),
        "report_precision": len(matched & relevant) / len(matched) if matched else None,
        "report_recall": len(matched & relevant) / len(relevant),
    }


def main():
    with httpx.Client(base_url="http://127.0.0.1:8000/api/v1/", timeout=15) as c:
        r = c.post("login", json={"password": os.environ["LOCAL_PASSWORD"]})
        c.headers["Authorization"] = "Bearer " + r.raise_for_status().json()["access_token"]

        def read(path):
            return c.get(path).raise_for_status().json()

        rows = read("feedback")
        f = next(
            (
                x
                for x in rows
                if x["source"] == "synthetic"
                and x.get("external_reference") == "synthetic-post-verification-2"
                and x["client_id"] == seed_id("client1")
            ),
            None,
        ) or next(
            (x for x in rows if x["source"] == "synthetic" and x["id"] == seed_id("feedback5")),
            None,
        )
        if not f:
            raise SystemExit("Load the synthetic dataset first.")
        runs = read("feedback/" + f["id"])["runs"]
        pair = next(
            (x for x in runs if x["experiment"] and x["execution_status"] == "complete"), None
        )
        if not pair:
            raise SystemExit("Run Compare memory for the selected Cedar report first.")
        data = pair["result"]
        report = {
            "run_id": pair["id"],
            "timeline_checked": data.get("timeline_checked", False),
            "model": data["model"],
            "provider": data["provider"],
            "shared_tokens": data["tokens"],
            "total_ms": data["latency_ms"],
            "cedar_seed": score_seed(f, data),
        }
        for key, x in [("off", data["off"]), ("on", data)]:
            d = x["decisions"][0]
            r = d["recurrence"]
            report[key] = {
                "category": d["issue"]["category"],
                "feature": d["issue"]["feature"],
                "documents": len(x["evidence"]),
                "matching_feedback": len(r["feedback_ids"]),
                "verified_fixes": len(r["resolution_ids"]),
                "recurrence": r["kind"],
                "priority": d["priority"]["level"],
                "owner": d["developers"][0]["name"] if d["developers"] else None,
                "ranking_score": d["developers"][0]["confidence"] if d["developers"] else None,
                "sections": d["ticket"]["sections"],
                "decision_ms": x.get("decision_ms", x["latency_ms"]),
            }
        print(json.dumps(report, indent=2))
        c.post("logout")
        if (
            report["off"]["documents"]
            or report["off"]["matching_feedback"]
            or report["off"]["verified_fixes"]
        ):
            raise SystemExit("Unexpected history in off mode")
        if not (
            report["timeline_checked"]
            and report["on"]["verified_fixes"]
            == (2 if f["external_reference"] == "synthetic-post-verification-2" else 1)
            and report["cedar_seed"]["category_match"]
            and report["on"]["sections"] == 5
            and report["on"]["owner"] == "Rahul"
            and report["on"]["recurrence"] == "possible regression"
            and report["cedar_seed"]["client_project_match"]
            and report["cedar_seed"]["priority_match"]
            and report["cedar_seed"]["report_precision"] == 1
            and report["cedar_seed"]["report_recall"] == 1
        ):
            raise SystemExit("Review retention and retrieval for Cedar's historical records.")


if __name__ == "__main__":
    main()
