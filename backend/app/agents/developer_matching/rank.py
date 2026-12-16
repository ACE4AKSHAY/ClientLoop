from app.agents.recurrence.score import words


def rank(issue, developers, evidence, recur):
    results = []
    terms = words(" ".join([issue["feature"], issue["summary"], issue["subcategory"] or ""]))
    for d in developers:
        if not d["available"] or not d["active_status"]:
            continue
        did = str(d["id"])
        proven = [
            str(x["source_id"])
            for x in evidence
            if str(x["source_id"]) in recur["resolution_ids"]
            and x["metadata"].get("developer_id") == did
        ]
        previous = any(
            str(x["feedback_id"]) in recur["feedback_ids"] and x["metadata"].get("owner_id") == did
            for x in evidence
        )
        skills = [s for s in d["skills"] if words(s) & terms]
        load = d["workload"] + d.get("open_count", 0)
        score = (
            30
            + 20 * min(2, len(skills))
            + 10 * d["repo_owner"]
            + 45 * bool(proven)
            + 10 * previous
            - 4 * min(10, load)
        )
        parts = ["Assigned to this project", f"workload {load}"]
        if d["repo_owner"]:
            parts.append("repository owner")
        if skills:
            parts.append("skills include " + ", ".join(skills))
        if previous:
            parts.append("prior ticket owner")
        if proven:
            parts.append(
                "verified a related fix"
                if len(proven) == 1
                else f"verified {len(proven)} related fixes"
            )
        results.append(
            {
                "id": did,
                "name": d["name"],
                "github_username": d["github_username"],
                "score": score,
                "confidence": round(max(0.1, min(0.97, score / 110)), 2),
                "reason": ", ".join(parts),
                "resolutions": proven,
                "approval_required": True,
            }
        )
    return sorted(results, key=lambda x: (-x["score"], x["name"]))[:4]
