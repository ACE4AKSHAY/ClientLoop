from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException

from app.repositories.db import audit, one
from app.schemas.intake import Capacity, Client, Contact, Developer, Intake, Project
from app.security.auth import admin, workspace

router = APIRouter()


@router.get("/clients")
def clients(state=Depends(workspace)):
    return (
        state[0]
        .execute("""select c.*, m.enabled,m.retention_days,
    (select count(*) from feedback f where f.client_id=c.id) feedback_count
    from clients c join memory_settings m on m.client_id=c.id order by c.name""")
        .fetchall()
    )


@router.post("/clients", status_code=201)
def create_client(data: Client, state=Depends(workspace)):
    db, a = state
    c = one(
        db,
        "insert into clients(organization_id,name,industry,preferences) values (%s,%s,%s,%s) returning *",
        a.organization_id,
        data.name,
        data.industry,
        data.preferences,
    )
    db.execute(
        "insert into memory_settings(organization_id,client_id) values (%s,%s)",
        (a.organization_id, c["id"]),
    )
    audit(db, a, "created", "client", c["id"])
    return c


@router.get("/clients/{cid}")
def profile(cid: UUID, state=Depends(workspace)):
    db, _ = state
    c = one(
        db,
        "select c.*,m.enabled,m.retention_days from clients c join memory_settings m on m.client_id=c.id where c.id=%s",
        cid,
    )
    c["projects"] = db.execute("select * from projects where client_id=%s", (cid,)).fetchall()
    c["contacts"] = db.execute(
        "select * from client_contacts where client_id=%s", (cid,)
    ).fetchall()
    c["resolutions"] = db.execute(
        """select r.*,d.name developer from resolutions r join developers d on d.id=r.developer_id join tickets t on t.id=r.ticket_id
        join feedback f on f.id=t.feedback_id where f.client_id=%s order by resolved_at desc""",
        (cid,),
    ).fetchall()
    return c


@router.post("/clients/{cid}/contacts", status_code=201)
def contact(cid: UUID, data: Contact, state=Depends(admin)):
    db, a = state
    r = one(
        db,
        "insert into client_contacts(organization_id,client_id,name,email,role,is_verified) values (%s,%s,%s,%s,%s,%s) returning *",
        a.organization_id,
        cid,
        data.name,
        data.email,
        data.role,
        data.is_verified,
    )
    audit(db, a, "registered", "contact", r["id"])
    return r


@router.post("/projects", status_code=201)
def new_project(data: Project, state=Depends(workspace)):
    db, a = state
    r = one(
        db,
        "insert into projects(organization_id,client_id,name,repository_url) values (%s,%s,%s,%s) returning *",
        a.organization_id,
        data.client_id,
        data.name,
        data.repository_url,
    )
    audit(db, a, "created", "project", r["id"])
    return r


@router.get("/projects")
def projects(state=Depends(workspace)):
    return state[0].execute("select * from projects order by name").fetchall()


DEV = """select d.*,array(select project_id from developer_projects where developer_id=d.id) as project_ids,
(select count(*) from resolutions where developer_id=d.id and verified) verified_count,
(select count(*) from assignments a join tickets t on t.id=a.ticket_id where a.developer_id=d.id and a.approved_by is not null and t.status='open') active_tickets
from developers d"""


@router.get("/developers")
def developers(state=Depends(workspace)):
    return state[0].execute(DEV + " order by d.name").fetchall()


@router.get("/developers/{did}")
def developer(did: UUID, state=Depends(workspace)):
    db, _ = state
    dev = one(db, DEV + " where d.id=%s", did)
    dev["assignments"] = db.execute(
        "select a.*,t.title,t.status from assignments a join tickets t on t.id=a.ticket_id where a.developer_id=%s",
        (did,),
    ).fetchall()
    dev["resolutions"] = db.execute(
        "select * from resolutions where developer_id=%s and verified", (did,)
    ).fetchall()
    return dev


@router.post("/developers", status_code=201)
def new_developer(data: Developer, state=Depends(admin)):
    db, a = state
    dev = one(
        db,
        "insert into developers(organization_id,name,github_username,skills,available,workload) values (%s,%s,%s,%s,%s,%s) returning *",
        a.organization_id,
        data.name,
        data.github_username,
        data.skills,
        data.available,
        data.workload,
    )
    for project in set(data.project_ids):
        db.execute(
            "insert into developer_projects(organization_id,developer_id,project_id,repo_owner) values (%s,%s,%s,%s)",
            (a.organization_id, dev["id"], project, data.repo_owner),
        )
    audit(db, a, "registered", "developer", dev["id"])
    return dev


FEED = """select f.*,c.name client,p.name project,t.id ticket_id,t.priority,t.status ticket_status,t.title
from feedback f join clients c on c.id=f.client_id join projects p on p.id=f.project_id
left join lateral (select * from tickets where feedback_id=f.id order by created_at desc limit 1) t on true"""


@router.get("/feedback")
def feedback(state=Depends(workspace)):
    return state[0].execute(FEED + " order by f.submitted_at desc").fetchall()


@router.get("/clients/{cid}/history")
def history(cid: UUID, state=Depends(workspace)):
    return (
        state[0]
        .execute(FEED + " where f.client_id=%s order by f.submitted_at desc", (cid,))
        .fetchall()
    )


@router.get("/feedback/{fid}")
def detail(fid: UUID, state=Depends(workspace)):
    db, _ = state
    f = one(db, FEED + " where f.id=%s", fid)
    f["runs"] = db.execute(
        "select * from agent_runs where feedback_id=%s order by started_at desc", (fid,)
    ).fetchall()
    f["tickets"] = db.execute(
        "select * from tickets where feedback_id=%s order by created_at desc", (fid,)
    ).fetchall()
    return f


@router.post("/feedback", status_code=201)
def create_feedback(data: Intake, state=Depends(workspace)):
    db, a = state
    if not data.original_content.strip():
        raise HTTPException(422, "Feedback is empty.")
    one(db, "select id from projects where id=%s and client_id=%s", data.project_id, data.client_id)
    verified = False
    if data.contact_id:
        verified = one(
            db,
            "select is_verified from client_contacts where id=%s and client_id=%s",
            data.contact_id,
            data.client_id,
        )["is_verified"]
    if not verified and not data.confirmed:
        raise HTTPException(409, "Confirm this client and project before saving.")
    f = one(
        db,
        """insert into feedback(organization_id,client_id,project_id,submitted_by,contact_id,source,original_content,external_reference,attachments)
      values (%s,%s,%s,%s,%s,%s,%s,%s,%s) returning *""",
        a.organization_id,
        data.client_id,
        data.project_id,
        a.id,
        data.contact_id,
        data.source,
        data.original_content,
        data.external_reference,
        data.attachments,
    )
    audit(db, a, "submitted", "feedback", f["id"])
    return f


@router.patch("/developers/{did}")
def capacity(did: UUID, data: Capacity, state=Depends(admin)):
    db, a = state
    result = one(
        db,
        "update developers set workload=%s,available=%s where id=%s returning *",
        data.workload,
        data.available,
        did,
    )
    audit(db, a, "capacity updated", "developer", did)
    return result
