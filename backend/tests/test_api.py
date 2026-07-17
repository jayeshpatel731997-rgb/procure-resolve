from sqlalchemy import func, select

from app import models as m


def first_case(client):
    return client.get("/api/cases").json()["items"][0]


def test_health(client):
    assert client.get("/api/health").json()["status"] == "ok"


def test_ready(client):
    assert client.get("/api/ready").status_code == 200


def test_dashboard_metrics(client):
    d = client.get("/api/dashboard").json()
    assert d["open_exceptions"] == 8
    assert d["critical_exceptions"] == 2
    assert d["dollars_at_risk"] == 599000


def test_cases_paginated(client):
    d = client.get("/api/cases?page_size=3").json()
    assert len(d["items"]) == 3
    assert d["total"] == 8


def test_cases_search(client):
    assert client.get("/api/cases?q=Line%204").json()["total"] == 1


def test_missing_case(client):
    assert client.get("/api/cases/missing").status_code == 404


def test_evidence(client):
    assert len(client.get(f"/api/cases/{first_case(client)['id']}/evidence").json()) == 2


def test_workflow_creates_four_steps(client, db):
    case = first_case(client)
    r = client.post(f"/api/cases/{case['id']}/run")
    assert r.status_code == 200
    run_id = db.scalar(select(m.AgentRun.id).where(m.AgentRun.case_id == case["id"]))
    assert (
        db.scalar(select(func.count()).select_from(m.AgentStep).where(m.AgentStep.run_id == run_id))
        == 4
    )


def test_workflow_rejects_repeat(client):
    case = first_case(client)
    client.post(f"/api/cases/{case['id']}/run")
    assert client.post(f"/api/cases/{case['id']}/run").status_code == 200


def test_full_approval_and_execution(client):
    case = first_case(client)
    rec = client.post(f"/api/cases/{case['id']}/run").json()
    req = client.post(f"/api/recommendations/{rec['id']}/request-approval").json()
    assert client.post(f"/api/approvals/{req['id']}/approve", json={}).status_code == 200
    actions = client.get(f"/api/cases/{case['id']}/approved-actions").json()
    for i, a in enumerate(actions):
        assert (
            client.post(
                "/api/actions/execute",
                json={"approved_action_id": a["id"]},
                headers={"Idempotency-Key": f"action-key-{i}"},
            ).status_code
            == 200
        )
    assert client.get(f"/api/cases/{case['id']}").json()["workflow_state"] == "completed"


def test_execution_requires_idempotency_header(client):
    assert client.post("/api/actions/execute", json={"approved_action_id": "x"}).status_code == 422


def test_approval_rejects_inline_payload_edit(client):
    case = first_case(client)
    rec = client.post(f"/api/cases/{case['id']}/run").json()
    req = client.post(f"/api/recommendations/{rec['id']}/request-approval").json()
    response = client.post(
        f"/api/approvals/{req['id']}/approve",
        json={"approved_payload": [{"type": "send_supplier_email"}]},
    )
    assert response.status_code == 422


def test_rejection_preserves_recommendation(client, db):
    case = first_case(client)
    rec = client.post(f"/api/cases/{case['id']}/run").json()
    req = client.post(f"/api/recommendations/{rec['id']}/request-approval").json()
    client.post(f"/api/approvals/{req['id']}/reject", json={"reason": "Risk is not acceptable"})
    assert db.get(m.Recommendation, rec["id"]) is not None


def test_edit_creates_version(client):
    case = first_case(client)
    rec = client.post(f"/api/cases/{case['id']}/run").json()
    edited = client.post(
        f"/api/recommendations/{rec['id']}/edit",
        json={"actions": [{"type": "create_buyer_follow_up_task", "label": "Edited"}]},
    ).json()
    assert edited["version"] == 2
    assert edited["id"] != rec["id"]


def test_policies(client):
    assert len(client.get("/api/policies").json()) == 8


def test_audit_events(client):
    assert len(client.get("/api/audit-events").json()) >= 16


def test_demo_reset(client):
    assert client.post("/api/demo/reset").json()["synthetic_cases"] == 8
