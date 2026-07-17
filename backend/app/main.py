import hmac
from datetime import UTC, datetime
from typing import Annotated

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from . import models as m
from .config import get_settings
from .database import Base, engine, get_db
from .schemas import (
    AgentApprovalRequestIn,
    AgentDecisionIn,
    AgentExecuteIn,
    ApprovalIn,
    CaseOut,
    EditIn,
    EvidenceOut,
    ExecuteIn,
    PolicyOut,
    PolicyUpdate,
    RecommendationOut,
    RejectIn,
)
from .seed import reset_and_seed
from .services import (
    MockProvider,
    OpenAIProvider,
    SimulatedTools,
    audit,
    execute_action,
    payload_hash,
    run_workflow,
    transition,
)

settings = get_settings()
app = FastAPI(
    title="ProcureResolve API",
    version="0.1.0",
    description="Agent-native procurement exception resolution. Phase 1 integrations are simulated.",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)
Db = Annotated[Session, Depends(get_db)]


def require_gateway_key(
    x_procure_resolve_gateway_key: Annotated[
        str | None, Header(alias="X-ProcureResolve-Gateway-Key")
    ] = None,
):
    if settings.gateway_auth_mode != "demo-service":
        raise HTTPException(503, "Gateway authentication mode is not configured")
    if not x_procure_resolve_gateway_key or not hmac.compare_digest(
        x_procure_resolve_gateway_key, settings.gateway_service_key
    ):
        raise HTTPException(401, "Invalid gateway service credential")


@app.exception_handler(ValueError)
async def value_error(_: Request, exc: ValueError):
    return JSONResponse(
        status_code=409, content={"error": {"code": "invalid_state", "message": str(exc)}}
    )


@app.on_event("startup")
def startup():
    Base.metadata.create_all(engine)


@app.get("/api/health")
def health():
    return {"status": "ok", "mode": "demo" if settings.demo_mode else "configured"}


@app.get("/api/ready")
def ready(db: Db):
    db.scalar(select(1))
    return {"status": "ready"}


@app.get("/api/dashboard")
def dashboard(db: Db):
    cases = list(db.scalars(select(m.ProcurementCase)))
    open_cases = [c for c in cases if c.workflow_state not in ("completed", "cancelled")]
    by_type = {
        k: sum(c.dollars_at_risk for c in cases if c.exception_type == k)
        for k in sorted({c.exception_type for c in cases})
    }
    funnel = {s: sum(c.workflow_state == s for c in cases) for s in m.WorkflowState}
    approvals = (
        db.scalar(
            select(func.count())
            .select_from(m.ApprovalRequest)
            .where(m.ApprovalRequest.status == "pending")
        )
        or 0
    )
    completed = (
        db.scalar(
            select(func.count())
            .select_from(m.ExecutionAttempt)
            .where(m.ExecutionAttempt.status == "succeeded")
        )
        or 0
    )
    current_time = datetime.now(UTC)
    ages = [
        max(
            (
                current_time
                - (
                    case.created_at.replace(tzinfo=UTC)
                    if case.created_at.tzinfo is None
                    else case.created_at
                )
            ).days,
            0,
        )
        for case in open_cases
    ]
    return {
        "open_exceptions": len(open_cases),
        "critical_exceptions": sum(c.severity == "critical" for c in open_cases),
        "dollars_at_risk": sum(c.dollars_at_risk for c in open_cases),
        "average_exception_age_days": round(sum(ages) / len(ages), 1) if ages else 0,
        "approval_queue_count": approvals,
        "completed_actions": completed,
        "risk_by_type": by_type,
        "funnel": funnel,
        "aging": [
            {"bucket": "0–3 days", "count": sum(age <= 3 for age in ages)},
            {"bucket": "4–7 days", "count": sum(4 <= age <= 7 for age in ages)},
            {"bucket": "8–14 days", "count": sum(8 <= age <= 14 for age in ages)},
            {"bucket": "15+ days", "count": sum(age >= 15 for age in ages)},
        ],
    }


@app.get("/api/cases")
def cases(
    db: Db,
    q: str | None = None,
    severity: str | None = None,
    state: str | None = None,
    exception_type: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    stmt = select(m.ProcurementCase)
    if q:
        stmt = stmt.where(
            or_(
                m.ProcurementCase.title.ilike(f"%{q[:100]}%"),
                m.ProcurementCase.reference.ilike(f"%{q[:100]}%"),
            )
        )
    if severity:
        stmt = stmt.where(m.ProcurementCase.severity == severity)
    if state:
        stmt = stmt.where(m.ProcurementCase.workflow_state == state)
    if exception_type:
        stmt = stmt.where(m.ProcurementCase.exception_type == exception_type)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    items = list(
        db.scalars(
            stmt.order_by(m.ProcurementCase.dollars_at_risk.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    )
    return {
        "items": [CaseOut.model_validate(x) for x in items],
        "page": page,
        "page_size": page_size,
        "total": total,
    }


def case_or_404(db: Session, case_id: str):
    case = db.get(m.ProcurementCase, case_id)
    if not case:
        raise HTTPException(404, {"code": "not_found", "message": "Case not found"})
    return case


@app.get("/api/cases/{case_id}", response_model=CaseOut)
def case_detail(case_id: str, db: Db):
    return case_or_404(db, case_id)


@app.get("/api/cases/{case_id}/evidence", response_model=list[EvidenceOut])
def evidence(case_id: str, db: Db):
    case_or_404(db, case_id)
    return list(db.scalars(select(m.CaseEvidence).where(m.CaseEvidence.case_id == case_id)))


@app.get("/api/cases/{case_id}/timeline")
def timeline(case_id: str, db: Db):
    case = case_or_404(db, case_id)
    return list(
        db.scalars(
            select(m.AuditEvent)
            .where(m.AuditEvent.case_id == case.id)
            .order_by(m.AuditEvent.created_at.desc())
        )
    )


@app.post("/api/cases/{case_id}/run", response_model=RecommendationOut)
def run(case_id: str, db: Db):
    return run_workflow(
        db,
        case_or_404(db, case_id),
        OpenAIProvider() if settings.agent_provider == "openai" else MockProvider(),
    )


@app.get("/api/cases/{case_id}/recommendations", response_model=list[RecommendationOut])
def recommendations(case_id: str, db: Db):
    case_or_404(db, case_id)
    return list(
        db.scalars(
            select(m.Recommendation)
            .where(m.Recommendation.case_id == case_id)
            .order_by(m.Recommendation.version.desc())
        )
    )


@app.post("/api/recommendations/{rec_id}/edit", response_model=RecommendationOut)
def edit(rec_id: str, data: EditIn, db: Db):
    original = db.get(m.Recommendation, rec_id)
    if not original:
        raise HTTPException(404, "Recommendation not found")
    version = (
        db.scalar(
            select(func.max(m.Recommendation.version)).where(
                m.Recommendation.case_id == original.case_id
            )
        )
        or 0
    ) + 1
    rec = m.Recommendation(
        case_id=original.case_id,
        run_id=original.run_id,
        version=version,
        summary=original.summary,
        actions=data.actions,
        communication=original.communication,
        payload_hash=payload_hash(data.actions),
    )
    db.add(rec)
    db.flush()
    audit(
        db,
        db.get(m.ProcurementCase, original.case_id),
        "recommendation_generation",
        actor="demo:maya",
        details={"edited_from": original.id, "version": version},
    )
    db.commit()
    return rec


@app.post("/api/recommendations/{rec_id}/request-approval")
def request_approval(rec_id: str, db: Db):
    rec = db.get(m.Recommendation, rec_id)
    if not rec:
        raise HTTPException(404, "Recommendation not found")
    case = case_or_404(db, rec.case_id)
    transition(case, m.WorkflowState.AWAITING_APPROVAL)
    req = m.ApprovalRequest(case_id=case.id, recommendation_id=rec.id)
    db.add(req)
    db.flush()
    audit(db, case, "approval_request", details={"approval_request_id": req.id})
    db.commit()
    return req


@app.get("/api/approvals")
def approvals(db: Db, status: str = "pending"):
    requests = list(
        db.scalars(
            select(m.ApprovalRequest)
            .where(m.ApprovalRequest.status == status)
            .order_by(m.ApprovalRequest.created_at.desc())
        )
    )
    return [
        {
            "id": req.id,
            "case_id": req.case_id,
            "recommendation_id": req.recommendation_id,
            "status": req.status,
            "recommendation": RecommendationOut.model_validate(
                db.get(m.Recommendation, req.recommendation_id)
            ),
        }
        for req in requests
    ]


@app.post("/api/approvals/{approval_id}/approve")
def approve(approval_id: str, data: ApprovalIn, db: Db):
    req = db.get(m.ApprovalRequest, approval_id)
    if not req or req.status != "pending":
        raise HTTPException(409, "Approval is not pending")
    rec = db.get(m.Recommendation, req.recommendation_id)
    case = case_or_404(db, req.case_id)
    user = db.scalar(select(m.User).where(m.User.email == "maya.chen@procure-resolve.demo"))
    if rec is None or user is None:
        raise HTTPException(409, "Approval dependencies are unavailable")
    approved = rec.actions
    req.status = "approved"
    req.approver_id = user.id
    req.decided_at = datetime.now(UTC)
    req.approved_payload = approved
    req.payload_hash = payload_hash(approved)
    for item in approved:
        db.add(
            m.ApprovedAction(
                approval_request_id=req.id,
                recommendation_id=rec.id,
                case_id=case.id,
                action_type=item["type"],
                version=rec.version,
                payload=item,
                payload_hash=req.payload_hash,
                status="approved",
            )
        )
    transition(case, m.WorkflowState.APPROVED)
    audit(
        db,
        case,
        "approval",
        actor=f"demo:{user.email}",
        details={"approval_request_id": req.id, "payload_hash": req.payload_hash},
    )
    db.commit()
    return req


@app.post("/api/approvals/{approval_id}/reject")
def reject(approval_id: str, data: RejectIn, db: Db):
    req = db.get(m.ApprovalRequest, approval_id)
    case = case_or_404(db, req.case_id if req else "")
    if not req or req.status != "pending":
        raise HTTPException(409, "Approval is not pending")
    req.status = "rejected"
    req.reason = data.reason
    req.decided_at = datetime.now(UTC)
    transition(case, m.WorkflowState.RECOMMENDATION_READY)
    audit(db, case, "rejection", actor="demo:maya", details={"reason": data.reason})
    db.commit()
    return req


@app.get("/api/cases/{case_id}/approved-actions")
def approved_actions(case_id: str, db: Db):
    case_or_404(db, case_id)
    return list(db.scalars(select(m.ApprovedAction).where(m.ApprovedAction.case_id == case_id)))


@app.post("/api/actions/execute")
def execute(
    data: ExecuteIn,
    db: Db,
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key", min_length=8, max_length=120)],
):
    action = db.get(m.ApprovedAction, data.approved_action_id)
    if not action:
        raise HTTPException(404, "Approved action not found")
    return execute_action(db, action, idempotency_key, SimulatedTools())


@app.get("/api/policies", response_model=list[PolicyOut])
def policies(db: Db):
    return list(db.scalars(select(m.Policy).order_by(m.Policy.name)))


@app.put("/api/policies/{policy_id}", response_model=PolicyOut)
def update_policy(policy_id: str, data: PolicyUpdate, db: Db):
    policy = db.get(m.Policy, policy_id)
    if not policy:
        raise HTTPException(404, "Policy not found")
    policy.playbook = data.playbook
    policy.version += 1
    db.commit()
    return policy


@app.get("/api/audit-events")
def audit_events(db: Db, q: str | None = None, limit: int = Query(100, ge=1, le=500)):
    stmt = select(m.AuditEvent)
    if q:
        stmt = stmt.where(m.AuditEvent.event_type.ilike(f"%{q[:80]}%"))
    return list(db.scalars(stmt.order_by(m.AuditEvent.created_at.desc()).limit(limit)))


@app.post("/api/demo/reset")
def reset(db: Db):
    if not settings.demo_mode:
        raise HTTPException(403, "Demo reset is disabled")
    reset_and_seed(db)
    return {"status": "seeded", "synthetic_cases": 8}


GatewayAuth = Annotated[None, Depends(require_gateway_key)]


def _public_recommendation(db: Session, case_id: str):
    return db.scalar(
        select(m.Recommendation)
        .where(m.Recommendation.case_id == case_id)
        .order_by(m.Recommendation.version.desc())
    )


def _agent_case_snapshot(db: Session, case: m.ProcurementCase):
    supplier = db.get(m.Supplier, case.supplier_id)
    rec = _public_recommendation(db, case.id)
    approval = db.scalar(
        select(m.ApprovalRequest)
        .where(m.ApprovalRequest.case_id == case.id)
        .order_by(m.ApprovalRequest.created_at.desc())
    )
    actions = list(db.scalars(select(m.ApprovedAction).where(m.ApprovedAction.case_id == case.id)))
    return {
        "case": CaseOut.model_validate(case),
        "supplier": {"name": supplier.name if supplier else "Unknown"},
        "evidence": [
            EvidenceOut.model_validate(item)
            for item in db.scalars(select(m.CaseEvidence).where(m.CaseEvidence.case_id == case.id))
        ],
        "recommendation": RecommendationOut.model_validate(rec) if rec else None,
        "approval": (
            {
                "id": approval.id,
                "status": approval.status,
                "recommendation_id": approval.recommendation_id,
                "payload_hash": approval.payload_hash,
                "reason": approval.reason,
            }
            if approval
            else None
        ),
        "approved_actions": [
            {
                "id": item.id,
                "status": item.status,
                "action_type": item.action_type,
                "version": item.version,
                "payload": item.payload,
                "payload_hash": item.payload_hash,
                "execution_result": item.execution_result,
                "failure_information": item.failure_information,
            }
            for item in actions
        ],
        "simulated": True,
        "correlation_id": case.correlation_id,
    }


@app.get("/api/agent/v1/cases", dependencies=[Depends(require_gateway_key)])
def agent_cases(
    db: Db,
    q: str | None = Query(default=None, max_length=100),
    severity: str | None = None,
    state: str | None = None,
    supplier: str | None = Query(default=None, max_length=100),
    exception_type: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=50),
):
    stmt = select(m.ProcurementCase, m.Supplier).join(m.Supplier)
    if q:
        stmt = stmt.where(
            or_(
                m.ProcurementCase.title.ilike(f"%{q}%"),
                m.ProcurementCase.reference.ilike(f"%{q}%"),
                m.ProcurementCase.summary.ilike(f"%{q}%"),
            )
        )
    if severity:
        stmt = stmt.where(m.ProcurementCase.severity == severity)
    if state:
        stmt = stmt.where(m.ProcurementCase.workflow_state == state)
    if supplier:
        stmt = stmt.where(m.Supplier.name.ilike(f"%{supplier}%"))
    if exception_type:
        stmt = stmt.where(m.ProcurementCase.exception_type == exception_type)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.execute(
        stmt.order_by(m.ProcurementCase.dollars_at_risk.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return {
        "items": [
            {**CaseOut.model_validate(case).model_dump(), "supplier_name": supplier_row.name}
            for case, supplier_row in rows
        ],
        "page": page,
        "page_size": page_size,
        "total": total,
    }


@app.get("/api/agent/v1/cases/{case_id}", dependencies=[Depends(require_gateway_key)])
def agent_case(case_id: str, db: Db):
    return _agent_case_snapshot(db, case_or_404(db, case_id))


@app.get("/api/agent/v1/cases/{case_id}/timeline", dependencies=[Depends(require_gateway_key)])
def agent_timeline(case_id: str, db: Db):
    case = case_or_404(db, case_id)
    events = list(
        db.scalars(
            select(m.AuditEvent)
            .where(m.AuditEvent.case_id == case.id)
            .order_by(m.AuditEvent.created_at)
        )
    )
    return {
        "case_id": case.id,
        "correlation_id": case.correlation_id,
        "events": [
            {
                "id": event.id,
                "event_type": event.event_type,
                "actor": event.actor,
                "created_at": event.created_at,
                "details": event.details,
            }
            for event in events
        ],
    }


@app.post("/api/agent/v1/cases/{case_id}/investigate", dependencies=[Depends(require_gateway_key)])
def agent_investigate(case_id: str, db: Db):
    case = case_or_404(db, case_id)
    if case.workflow_state not in ("pending", "failed", "recommendation_ready"):
        existing = _public_recommendation(db, case.id)
        if existing:
            return _agent_case_snapshot(db, case)
    run_workflow(db, case, MockProvider())
    return _agent_case_snapshot(db, case)


@app.post(
    "/api/agent/v1/cases/{case_id}/approval-requests", dependencies=[Depends(require_gateway_key)]
)
def agent_request_approval(case_id: str, data: AgentApprovalRequestIn, db: Db):
    case = case_or_404(db, case_id)
    rec = db.get(m.Recommendation, data.recommendation_id)
    if not rec or rec.case_id != case.id or rec.version != data.recommendation_version:
        raise HTTPException(409, "Recommendation version is stale or mismatched")
    current = _public_recommendation(db, case.id)
    if not current or current.id != rec.id:
        raise HTTPException(409, "Only the current recommendation version may be approved")
    if not hmac.compare_digest(rec.payload_hash, data.payload_hash):
        raise HTTPException(409, "Recommendation payload hash does not match")
    existing = db.scalar(
        select(m.ApprovalRequest).where(
            m.ApprovalRequest.recommendation_id == rec.id,
            m.ApprovalRequest.status == "pending",
        )
    )
    if not existing:
        request_approval(rec.id, db)
    return _agent_case_snapshot(db, case)


@app.post(
    "/api/agent/v1/approvals/{approval_id}/decision", dependencies=[Depends(require_gateway_key)]
)
def agent_decide(approval_id: str, data: AgentDecisionIn, db: Db):
    req = db.get(m.ApprovalRequest, approval_id)
    rec = db.get(m.Recommendation, data.recommendation_id)
    if not req or not rec or req.recommendation_id != rec.id:
        raise HTTPException(409, "Approval is not bound to this recommendation")
    if rec.version != data.recommendation_version or not hmac.compare_digest(
        rec.payload_hash, data.payload_hash
    ):
        raise HTTPException(409, "Recommendation version or payload is stale")
    current = _public_recommendation(db, rec.case_id)
    if not current or current.id != rec.id:
        raise HTTPException(409, "Approval refers to a stale recommendation version")
    if data.buyer_email != settings.gateway_buyer_email:
        raise HTTPException(403, "Demo buyer is not authorized")
    if data.decision == "reject":
        if not data.rejection_reason:
            raise HTTPException(422, "Rejection reason is required")
        reject(approval_id, RejectIn(reason=data.rejection_reason), db)
    elif data.decision == "edit":
        if not data.edited_actions:
            raise HTTPException(422, "Edited actions are required")
        new_rec = edit(rec.id, EditIn(actions=data.edited_actions), db)
        case = case_or_404(db, new_rec.case_id)
        req.status = "superseded"
        req.reason = "A buyer edit created a new recommendation version"
        transition(case, m.WorkflowState.RECOMMENDATION_READY)
        audit(
            db,
            case,
            "approval_superseded",
            actor="demo:maya",
            details={"approval_request_id": req.id, "new_recommendation_id": new_rec.id},
        )
        db.commit()
        return _agent_case_snapshot(db, case)
    else:
        approve(approval_id, ApprovalIn(), db)
    return _agent_case_snapshot(db, case_or_404(db, req.case_id))


@app.post("/api/agent/v1/actions/execute", dependencies=[Depends(require_gateway_key)])
def agent_execute(
    data: AgentExecuteIn,
    db: Db,
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key", min_length=8, max_length=120)],
):
    action = db.get(m.ApprovedAction, data.approved_action_id)
    if not action or action.version != data.recommendation_version:
        raise HTTPException(409, "Approved action version is stale or mismatched")
    if not hmac.compare_digest(action.payload_hash, data.payload_hash):
        raise HTTPException(409, "Approved payload hash does not match")
    if action.payload != data.payload:
        raise HTTPException(409, "Execution payload differs from approved payload")
    attempt = execute_action(db, action, idempotency_key, SimulatedTools())
    snapshot = _agent_case_snapshot(db, case_or_404(db, action.case_id))
    return {
        **snapshot,
        "attempt": {
            "attempt_id": attempt.id,
            "status": attempt.status,
            "simulated": attempt.simulated,
            "retryable": bool(attempt.output_payload and attempt.output_payload.get("retryable")),
            "idempotency_key": attempt.idempotency_key,
            "correlation_id": snapshot["correlation_id"],
        },
    }


@app.post("/api/agent/v1/actions/retry", dependencies=[Depends(require_gateway_key)])
def agent_retry(
    data: AgentExecuteIn,
    db: Db,
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key", min_length=8, max_length=120)],
):
    action = db.get(m.ApprovedAction, data.approved_action_id)
    existing = db.scalar(
        select(m.ExecutionAttempt).where(m.ExecutionAttempt.idempotency_key == idempotency_key)
    )
    if existing:
        if not action or existing.approved_action_id != action.id:
            raise HTTPException(409, "Idempotency key belongs to a different action")
        return agent_execute(data, db, idempotency_key)
    if not action or action.status != "failed":
        raise HTTPException(409, "Only a previously failed approved action may be retried")
    last_attempt = db.scalar(
        select(m.ExecutionAttempt)
        .where(m.ExecutionAttempt.approved_action_id == action.id)
        .order_by(m.ExecutionAttempt.attempt_number.desc())
    )
    if (
        not last_attempt
        or not last_attempt.output_payload
        or not last_attempt.output_payload.get("retryable")
    ):
        raise HTTPException(409, "The previous execution failure is not retryable")
    return agent_execute(data, db, idempotency_key)
