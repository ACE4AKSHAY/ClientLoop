import json
from hashlib import sha256
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from psycopg.types.json import Jsonb
from pydantic import Field

from app.agents.extraction.service import minimize
from app.core.config import cfg
from app.integrations.github.client import GitHub, Rejected
from app.repositories.db import audit, one, session
from app.schemas.intake import Form, Repository
from app.security.auth import admin, identity, work_scope

router = APIRouter()


class Destination(Form):
    repository: Repository


class Approval(Form):
    approved: bool
    preview: str | None = Field(default=None, max_length=64)
    reviewed: bool = False
    assign: bool = False
    assignee: str | None = Field(default=None, max_length=39)


def preview(t, dest):
    content = json.dumps(
        [
            str(t["id"]),
            t["title"],
            t["body"],
            str(t["publication_id"]),
            dest["id"],
            dest["repository"],
            dest["visibility"],
        ]
    )
    return sha256(content.encode()).hexdigest()


def connection(db):
    return one(db, "select settings from organizations")["settings"].get("github")


@router.get("/integrations/github/status")
def status(state=work_scope):
    db, a = state
    return {
        "connection": connection(db),
        "allowed": cfg.github_repository
        if cfg.github_organization_id == str(a.organization_id)
        else None,
    }


@router.post("/integrations/github/connect")
def connect(data: Destination, state=Depends(admin)):
    db, a = state
    gh = GitHub(a.organization_id)
    if data.repository != gh.repo:
        raise HTTPException(409, "Select the server-approved repository.")
    result = gh.inspect()
    db.execute("update organizations set settings=settings || %s", (Jsonb({"github": result}),))
    audit(db, a, "connected", "github", a.organization_id)
    return result


@router.delete("/integrations/github")
def disconnect(state=Depends(admin)):
    db, a = state
    db.execute("update organizations set settings=settings-'github'")
    audit(db, a, "disconnected", "github", a.organization_id)
    return {"connected": False}


TICKET = """select t.*, f.client_id,f.project_id,c.name client,p.name project,e.structured_data issue
 from tickets t join feedback f on f.id=t.feedback_id join clients c on c.id=f.client_id
 join projects p on p.id=f.project_id join extracted_issues e on e.id=t.issue_id"""


def ticket_summaries(db):
    """Fetch issue bodies and model output only when a ticket is opened."""
    return db.execute(
        """select t.id,t.title,t.priority,t.status,t.feedback_id,f.client_id,c.name client
           from tickets t join feedback f on f.id=t.feedback_id join clients c on c.id=f.client_id
           order by t.created_at desc,t.id desc"""
    ).fetchall()


@router.get("/tickets")
def tickets(state=work_scope):
    return state[0].execute(TICKET + " order by t.created_at desc").fetchall()


@router.get("/tickets/{tid}")
def ticket(tid: UUID, state=work_scope):
    db, a = state
    t = one(db, TICKET + " where t.id=%s", tid)
    t["preview"] = None
    if a.role == "admin" and t["status"] in ("draft", "review") and connection(db):
        try:
            gh, _ = check_destination(db, a, t)
            dest = gh.destination()
            t["preview"] = preview(t, dest)
            t["destination"] = dest
        except HTTPException as exc:
            t["preview_error"] = exc.detail
    t["assignments"] = db.execute(
        "select a.*,d.name,d.github_username from assignments a join developers d on d.id=a.developer_id where a.ticket_id=%s",
        (tid,),
    ).fetchall()
    t["resolutions"] = db.execute(
        "select * from resolutions where ticket_id=%s order by resolved_at desc,id desc", (tid,)
    ).fetchall()
    t["sync"] = db.execute(
        "select * from ticket_sync where ticket_id=%s order by created_at desc", (tid,)
    ).fetchall()
    return t


@router.post("/tickets/{tid}/reject")
def reject(tid: UUID, state=Depends(admin)):
    db, a = state
    row = one(
        db,
        "update tickets set status='rejected' where id=%s and status in ('draft','review') returning *",
        tid,
    )
    audit(db, a, "rejected", "ticket", tid)
    return row


def check_destination(db, a, t):
    gh = GitHub(a.organization_id)
    info = connection(db)
    if (
        not info
        or info["repository"].lower() != gh.repo.lower()
        or (t["repository"] and t["repository"].lower() != gh.repo.lower())
    ):
        raise HTTPException(409, "Check the project and connected GitHub repository.")
    return gh, info


def record(db, a, t, r):
    if not all(r.get(k) for k in ["id", "number", "html_url", "state"]) or "pull_request" in r:
        raise HTTPException(502, "No issue confirmation.")
    if t["github_id"] and t["github_id"] != r["id"]:
        raise HTTPException(409, "GitHub issue identity changed. Check the repository.")
    new = "closed" if r["state"] == "closed" else "open"
    if t["status"] in ("resolved", "verified", "confirmed"):
        new = t["status"]
    assignees = [x["login"] for x in r.get("assignees", [])]
    out = one(
        db,
        """update tickets set github_issue_number=%s,github_issue_url=%s,github_id=%s,github_assignees=%s,status=%s,
        sync_status=%s,last_error=null where id=%s returning *""",
        r["number"],
        r["html_url"],
        r["id"],
        assignees,
        new,
        r["state"],
        t["id"],
    )
    db.execute(
        "insert into ticket_sync(organization_id,ticket_id,state,created_at) values (%s,%s,%s,clock_timestamp())",
        (a.organization_id, t["id"], r["state"]),
    )
    audit(db, a, "synchronized", "ticket", t["id"])
    return out


@router.post("/tickets/{tid}/approve")
def approve(tid: UUID, data: Approval, subject: UUID = Depends(identity)):
    if not data.approved:
        raise HTTPException(409, "Explicit approval required.")
    with session(subject) as (db, a):
        if a.role != "admin":
            raise HTTPException(403, "Admin required.")
        t = one(db, "select * from tickets where id=%s for update", tid)
        if t["github_id"]:
            return t
        if t["status"] not in ("draft", "review"):
            raise HTTPException(409, "Cannot post again. Use Sync to reconcile.")
        if t["status"] == "review" and not data.reviewed:
            raise HTTPException(409, "Review uncertain extraction before approving.")
        gh, info = check_destination(db, a, t)
        author = gh.request("/user").get("id")
        if not author:
            raise HTTPException(503, "Cannot confirm the publishing account. Review again later.")
        if data.preview != preview(t, gh.destination()):
            raise HTTPException(
                409,
                "The draft, repository or visibility changed. Reload and review before publishing.",
            )
        assignee = None
        if data.assignee:
            if data.assignee not in info["collaborators"] or data.assign:
                raise HTTPException(409, "Choose one connected GitHub collaborator.")
            assignee = data.assignee
            db.execute(
                """update assignments a set approved_by=%s from developers d
                       where a.ticket_id=%s and d.id=a.developer_id and d.active_status
                       and d.available and lower(d.github_username)=lower(%s)""",
                (a.id, tid, assignee),
            )
        elif data.assign:
            dev = one(
                db,
                "select d.* from assignments a join developers d on d.id=a.developer_id where a.ticket_id=%s",
                tid,
            )
            assignee = dev["github_username"]
            if (
                not dev["available"]
                or not dev["active_status"]
                or assignee not in info["collaborators"]
            ):
                raise HTTPException(
                    409, "Choose an available mapped collaborator or publish unassigned."
                )
            db.execute("update assignments set approved_by=%s where ticket_id=%s", (a.id, tid))
        reserved = one(
            db,
            """update tickets set repository=%s,status='publishing',approved_by=%s,reviewed=true,
               publication_id=gen_random_uuid(),publication_author=%s,publication_started_at=clock_timestamp(),
               last_error=null where id=%s returning *""",
            gh.repo,
            a.id,
            author,
            tid,
        )
        audit(db, a, "approved", "ticket", tid)
    # Commit the reservation before the only permitted remote POST.
    try:
        with session(subject) as (db, a):
            if a.role != "admin":
                raise Rejected(403, "Admin approval is no longer valid.")
            current = one(db, "select * from tickets where id=%s for update", tid)
            if current["github_id"]:
                return current
            if (
                current["status"] != "publishing"
                or current["publication_id"] != reserved["publication_id"]
            ):
                raise HTTPException(409, "Submission changed. Check the current ticket.")
            # Recovery takes this same row lock. Keep it from the final check through dispatch.
            try:
                gh, _ = check_destination(db, a, current)
                if preview(t, gh.destination()) != data.preview:
                    raise HTTPException(409, "GitHub visibility changed. Review the draft again.")
            except HTTPException as exc:
                raise Rejected(exc.status_code, exc.detail) from exc
            r = gh.create(current, assignee)
            return record(db, a, current, r)
    except Rejected as e:
        with session(subject) as (db, a):
            current = one(db, "select * from tickets where id=%s for update", tid)
            if current["github_id"]:
                return current
            if (
                current["publication_id"] == reserved["publication_id"]
                and current["status"] == "publishing"
            ):
                release(db, a, tid, t["repository"], t["status"], e.detail)
        raise
    except HTTPException as e:
        with session(subject) as (db, a):
            changed = db.execute(
                """update tickets set status='uncertain',last_error=%s where id=%s and github_id is null
                and publication_id=%s and status='publishing'""",
                (e.detail, tid, reserved["publication_id"]),
            )
            if changed.rowcount:
                audit(db, a, "publish unconfirmed", "ticket", tid)
        raise


def release(db, a, tid, repo, status, message):
    db.execute(
        """update tickets set repository=%s,status=%s,approved_by=null,
               reviewed=false,last_error=%s where id=%s""",
        (repo, status, message, tid),
    )
    db.execute("update assignments set approved_by=null where ticket_id=%s", (tid,))
    audit(db, a, "publication released", "ticket", tid)


class Recovery(Form):
    publication_id: UUID
    checked_repository: bool


@router.post("/tickets/{tid}/recover")
def recover(tid: UUID, data: Recovery, state=Depends(admin)):
    db, a = state
    t = one(
        db,
        """select *, publication_started_at < clock_timestamp()-interval '5 minutes' as cooled
              from tickets where id=%s for update""",
        tid,
    )
    if (
        not data.checked_repository
        or not t["cooled"]
        or t["github_id"]
        or not t["approved_by"]
        or t["status"] not in ("publishing", "uncertain")
        or t["publication_id"] != data.publication_id
    ):
        raise HTTPException(
            409, "Check the current attempt in GitHub and wait five minutes before recovery."
        )
    gh, _ = check_destination(db, a, t)
    if gh.find(t):
        raise HTTPException(409, "Issue found. Use Sync GitHub instead.")
    release(
        db,
        a,
        tid,
        t["repository"],
        "review",
        "No issue found after manual review. Check the draft again.",
    )
    audit(db, a, "confirmed no GitHub issue", "publication", data.publication_id)
    return {"status": "review"}


@router.post("/tickets/{tid}/sync")
def sync(tid: UUID, state=Depends(admin)):
    db, a = state
    t = one(db, "select * from tickets where id=%s for update", tid)
    if not t["approved_by"]:
        raise HTTPException(409, "No approved submission.")
    gh, _ = check_destination(db, a, t)
    r = (
        gh.request("/issues/" + str(t["github_issue_number"]))
        if t["github_issue_number"]
        else gh.find(t)
    )
    if not r:
        raise HTTPException(409, "No matching issue found. Check GitHub before manual recovery.")
    return record(db, a, t, r)


class Draft(Form):
    title: str = Field(min_length=3, max_length=180)
    body: str = Field(min_length=3, max_length=30000)


@router.patch("/tickets/{tid}")
def edit(tid: UUID, data: Draft, state=Depends(admin)):
    db, a = state
    row = one(
        db,
        "update tickets set title=%s,body=%s where id=%s and status in ('draft','review') returning *",
        minimize(data.title),
        minimize(data.body),
        tid,
    )
    audit(db, a, "edited", "ticket", tid)
    return row
