def assess(issue, recur):
    level = issue["severity"]
    reason = "Based on reported impact."
    if level != "critical" and recur["kind"] in (
        "recurring unresolved",
        "recurring",
        "possible regression",
        "reopened",
    ):
        level = "high"
        reason = "Escalate because of repeat reports or a verified past fix."
    elif level not in ("critical", "high") and issue["urgency"] == "high":
        level = "high" if level == "medium" else "medium"
        reason = "Time pressure increases priority."
    return {"level": level, "reason": reason}
