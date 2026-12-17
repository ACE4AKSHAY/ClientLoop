from uuid import uuid4

from app.agents.extraction.service import minimize


def records(api):
    c = api.post("/api/v1/clients", json={"name": str(uuid4()), "industry": "Retail"}).json()
    p = api.post("/api/v1/projects", json={"name": "Shop", "client_id": c["id"]}).json()
    return {"client_id": c["id"], "project_id": p["id"]}


def test_original_and_confirmation(api):
    ids = records(api)
    data = {**ids, "source": "chat", "original_content": "   My original feedback\n"}
    assert api.post("/api/v1/feedback", json=data).status_code == 409
    r = api.post("/api/v1/feedback", json={**data, "confirmed": True})
    assert r.status_code == 201
    assert (
        api.get("/api/v1/feedback/" + r.json()["id"]).json()["original_content"]
        == data["original_content"]
    )
    data["client_id"] = records(api)["client_id"]
    assert api.post("/api/v1/feedback", json={**data, "confirmed": True}).status_code == 404


def test_developer(api):
    ids = records(api)
    d = api.post(
        "/api/v1/developers",
        json={"name": "Rahul", "skills": ["performance"], "project_ids": [ids["project_id"]]},
    ).json()
    assert api.get("/api/v1/developers/" + d["id"]).json()["project_ids"] == [ids["project_id"]]


def test_minimization():
    assert minimize("from me@example.org password=test123") == "from [email] [redacted]"
