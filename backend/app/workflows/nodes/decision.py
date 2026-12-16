from time import perf_counter

from app.agents.developer_matching.rank import rank
from app.agents.prioritization.rules import assess
from app.agents.recurrence.score import analyze
from app.agents.ticket_generation.render import render
from app.memory.service import recall
from app.repositories.db import session
from app.workflows.state.model import RunState


def retrieve(state: RunState):
    if not state["memory"]:
        return {"documents": []}
    f = state["feedback"]
    query = " ".join(i["feature"] + " " + i["summary"] for i in state["issues"])[:700]
    with session(state["subject"]) as (db, _):
        docs, _ = recall(
            db,
            f["client_id"],
            f["project_id"],
            query + " Prior complaints, open promises and verified engineering fixes.",
            f["id"],
        )
        for doc in docs:
            row = db.execute(
                """select t.id,t.status,t.github_issue_number,a.developer_id from tickets t left join assignments a on a.ticket_id=t.id and a.approved_by is not null
                where t.feedback_id=%s order by t.created_at desc limit 1""",
                (doc["feedback_id"],),
            ).fetchone()
            if row:
                doc["metadata"].update(
                    ticket_id=str(row["id"]),
                    owner_id=str(row["developer_id"]),
                    status=row["status"],
                    issue_number=row["github_issue_number"],
                )
    return {"documents": docs}


def assess_cases(state: RunState):
    f = state["feedback"]
    with session(state["subject"]) as (db, _):
        devs = db.execute(
            """select d.*,p.repo_owner,(select count(*) from assignments a join tickets t on t.id=a.ticket_id
           where a.developer_id=d.id and a.approved_by is not null and t.status='open') open_count from developer_projects p
           join developers d on d.id=p.developer_id where p.project_id=%s""",
            (f["project_id"],),
        ).fetchall()

    def decide(docs):
        out = []
        for issue in state["issues"]:
            current = f["original_content"] if len(state["issues"]) == 1 else issue["description"]
            rec = analyze(issue, current, docs)
            priority = assess(issue, rec)
            choices = rank(issue, devs, docs, rec)
            ticket = render(f, issue, docs, rec, priority, choices)
            out.append(
                {
                    "issue": issue,
                    "recurrence": rec,
                    "priority": priority,
                    "developers": choices,
                    "ticket": ticket,
                }
            )
        return out

    before = perf_counter()
    off = decide([]) if state["experiment"] else []
    off_ms = int(1000 * (perf_counter() - before))
    return {
        "decisions": decide(state["documents"]),
        "paired": {"decisions": off, "evidence": [], "latency_ms": off_ms + state["model_ms"]}
        if off
        else {},
    }
