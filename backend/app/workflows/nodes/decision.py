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
            as_of=f["submitted_at"],
        )
        # Resolve ownership for the bounded evidence set in one DB round trip.
        linked = (
            db.execute(
                """select distinct on (m.id) m.id memory_id,t.id,t.status,t.github_issue_number,a.developer_id,
             (select min(s.created_at) from ticket_sync s where s.ticket_id=t.id and s.state='open'
              and s.created_at < %s and s.created_at > (select max(c.created_at) from ticket_sync c
                where c.ticket_id=t.id and c.state='closed' and c.created_at < %s)) reopened_at
             from memories m join tickets t on t.feedback_id=m.feedback_id
             left join assignments a on a.ticket_id=t.id and a.approved_by is not null
             where m.id=any(%s::uuid[]) and (m.category <> 'resolution' or
                 exists(select 1 from resolutions r where r.id=m.source_id and r.ticket_id=t.id))
             order by m.id,t.created_at desc,t.id""",
                (f["submitted_at"], f["submitted_at"], [doc["id"] for doc in docs]),
            ).fetchall()
            if docs
            else []
        )
        by_doc = {r["memory_id"]: r for r in linked}
        for doc in docs:
            row = by_doc.get(doc["id"])
            if row:
                doc["metadata"].update(
                    ticket_id=str(row["id"]),
                    owner_id=str(row["developer_id"]),
                    status=row["status"],
                    issue_number=row["github_issue_number"],
                    reopened_at=row["reopened_at"],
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
            rec = analyze(issue, current, docs, reported_at=f["submitted_at"])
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
