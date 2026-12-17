from app.agents.extraction.service import minimize


def render(f, issue, docs, recur, priority, devs):
    owner = devs[0] if devs else None
    evidence = [
        m["category"] + " · " + str(m["source_id"]) + " — " + m["content"]
        for m in docs
        if str(m["feedback_id"]) in recur["feedback_ids"]
        or m["category"] in ("promise", "preference", "requirement", "decision")
    ]
    criteria = (
        issue["expected"] or "Confirm intended behavior with the reporter and document the result."
    )
    links = sorted(
        {
            f"#{m['metadata']['issue_number']}"
            for m in docs
            if str(m["feedback_id"]) in recur["feedback_ids"] and m["metadata"].get("issue_number")
        }
    )
    title = issue["summary"][:180]
    lines = [
        f"**{f['client']} · {f['project']}**",
        f"Feedback {f['id']}",
        "## Problem",
        issue["description"],
        "Symptoms — " + ("; ".join(issue["symptoms"]) or "Confirm with reporter."),
        "Reproduction — " + ("; ".join(issue["reproduction"]) or "Collect reproducible steps."),
        f"Severity {issue['severity']} · Urgency {issue['urgency']} · Priority {priority['level']}",
        priority["reason"],
        "## Historical context",
        recur["kind"].capitalize() + ". " + recur["reason"],
        "Related tickets — " + (", ".join(links + recur["ticket_ids"]) or "None retrieved"),
        *[("- " + x) for x in evidence],
        "## Suggested owner",
        owner["name"] + " — " + owner["reason"] if owner else "Unassigned. Check availability.",
        "## Investigation",
        "Reproduce the reported behavior. Check recent changes and validate any historical hypotheses.",
        "## Acceptance criteria",
        "- [ ] " + criteria,
        "- [ ] Attach a regression test or comparable verification evidence.",
    ]
    return {
        "title": minimize(title).replace("@", "＠"),
        "body": minimize("\n\n".join(lines)).replace("@", "＠"),
        "sections": sum(x.startswith("## ") for x in lines),
        "evidence_count": len(evidence),
    }
