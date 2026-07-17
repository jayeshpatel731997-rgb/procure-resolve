from __future__ import annotations

import hashlib
import json
from datetime import date
from typing import Any, Protocol

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from . import models as m
from .schemas import AgentRoleOutput, ToolResult

TRANSITIONS = {
    m.WorkflowState.PENDING: {m.WorkflowState.INVESTIGATING, m.WorkflowState.CANCELLED},
    m.WorkflowState.INVESTIGATING: {
        m.WorkflowState.RECOMMENDATION_READY,
        m.WorkflowState.FAILED,
        m.WorkflowState.CANCELLED,
    },
    m.WorkflowState.RECOMMENDATION_READY: {
        m.WorkflowState.AWAITING_APPROVAL,
        m.WorkflowState.INVESTIGATING,
        m.WorkflowState.CANCELLED,
    },
    m.WorkflowState.AWAITING_APPROVAL: {
        m.WorkflowState.APPROVED,
        m.WorkflowState.RECOMMENDATION_READY,
        m.WorkflowState.CANCELLED,
    },
    m.WorkflowState.APPROVED: {m.WorkflowState.EXECUTING, m.WorkflowState.CANCELLED},
    m.WorkflowState.EXECUTING: {m.WorkflowState.COMPLETED, m.WorkflowState.FAILED},
    m.WorkflowState.FAILED: {
        m.WorkflowState.INVESTIGATING,
        m.WorkflowState.EXECUTING,
        m.WorkflowState.CANCELLED,
    },
}


def calculate_dollars_at_risk(quantity: int, unit_value: float, downtime_cost: float = 0) -> float:
    return round(max(quantity, 0) * max(unit_value, 0) + max(downtime_cost, 0), 2)


def calculate_severity(exposure: float, days_to_impact: int) -> str:
    if exposure >= 100_000 or days_to_impact <= 3:
        return "critical"
    if exposure >= 50_000 or days_to_impact <= 7:
        return "high"
    if exposure >= 20_000 or days_to_impact <= 14:
        return "medium"
    return "low"


def payload_hash(payload: Any) -> str:
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def transition(case: m.ProcurementCase, target: m.WorkflowState) -> None:
    current = m.WorkflowState(case.workflow_state)
    if target not in TRANSITIONS.get(current, set()):
        raise ValueError(f"Cannot transition {current} to {target}")
    case.workflow_state = target


def audit(
    db: Session,
    case: m.ProcurementCase | None,
    event_type: str,
    actor: str = "system",
    details: dict | None = None,
) -> m.AuditEvent:
    event = m.AuditEvent(
        case_id=case.id if case else None,
        event_type=event_type,
        actor=actor,
        correlation_id=case.correlation_id if case else m.uid(),
        details=details or {},
    )
    db.add(event)
    return event


class AgentProvider(Protocol):
    name: str

    def run_role(self, role: str, context: dict[str, Any]) -> AgentRoleOutput: ...


class MockProvider:
    name = "mock"

    def run_role(self, role: str, context: dict[str, Any]) -> AgentRoleOutput:
        case = context["case"]
        policy = context["policy"]
        narratives = {
            "intake": "Linked the supplier, purchase order, line, and available communication evidence.",
            "triage": f"Classified {case.exception_type} as {case.severity} with ${case.dollars_at_risk:,.0f} at risk.",
            "resolution_planner": "Selected the governed playbook and ordered actions by production-risk reduction.",
            "communication": "Drafted a factual supplier recovery request with assumptions called out separately.",
        }
        actions = policy.playbook["recommended_actions"] if role == "resolution_planner" else []
        return AgentRoleOutput(
            role=role,
            reasoning=narratives[role],
            facts=[case.summary, f"Exposure: ${case.dollars_at_risk:,.0f}"],
            assumptions=["Supplier response timing remains unconfirmed"],
            actions=actions,
        )


class OpenAIProvider:
    name = "openai"

    def run_role(self, role: str, context: dict[str, Any]) -> AgentRoleOutput:
        try:
            from agents import Agent, Runner
        except ImportError as exc:
            raise RuntimeError("Install the optional openai dependency") from exc
        agent = Agent(
            name=role,
            instructions="Return only grounded procurement analysis. Never execute actions.",
            output_type=AgentRoleOutput,
        )
        safe = {"case": context["case"].summary[:4000], "policy": context["policy"].playbook}
        return Runner.run_sync(agent, json.dumps(safe), max_turns=3).final_output


def run_workflow(db: Session, case: m.ProcurementCase, provider: AgentProvider) -> m.Recommendation:
    if case.workflow_state not in (
        m.WorkflowState.PENDING,
        m.WorkflowState.RECOMMENDATION_READY,
        m.WorkflowState.FAILED,
    ):
        raise ValueError("Case is not ready for investigation")
    resuming_failed_run = case.workflow_state == m.WorkflowState.FAILED
    if case.workflow_state == m.WorkflowState.RECOMMENDATION_READY:
        transition(case, m.WorkflowState.INVESTIGATING)
    else:
        transition(case, m.WorkflowState.INVESTIGATING)
    policy = db.scalar(
        select(m.Policy).where(
            m.Policy.exception_type == case.exception_type, m.Policy.status == "active"
        )
    )
    if not policy:
        raise ValueError("No active playbook for exception type")
    run = None
    outputs: list[AgentRoleOutput] = []
    if resuming_failed_run:
        run = db.scalar(
            select(m.AgentRun)
            .where(m.AgentRun.case_id == case.id, m.AgentRun.status == "failed")
            .order_by(m.AgentRun.created_at.desc())
        )
        if run:
            completed = list(
                db.scalars(
                    select(m.AgentStep)
                    .where(m.AgentStep.run_id == run.id, m.AgentStep.status == "completed")
                    .order_by(m.AgentStep.created_at)
                )
            )
            outputs = [AgentRoleOutput.model_validate(step.output_payload) for step in completed]
            run.status = "running"
            run.error = None
    if run is None:
        run = m.AgentRun(
            case_id=case.id,
            status="running",
            provider=provider.name,
            correlation_id=case.correlation_id,
        )
        db.add(run)
        db.flush()
    audit(db, case, "agent_workflow_start")
    try:
        roles = ("intake", "triage", "resolution_planner", "communication")
        for role in roles[len(outputs) :]:
            if role == "triage":
                line = db.scalar(
                    select(m.PurchaseOrderLine)
                    .join(m.PurchaseOrder)
                    .where(m.PurchaseOrder.id == case.purchase_order_id)
                )
                material_value = line.quantity * line.unit_price if line else 0
                case.dollars_at_risk = calculate_dollars_at_risk(
                    line.quantity if line else 0,
                    line.unit_price if line else 0,
                    max(case.dollars_at_risk - material_value, 0),
                )
                po = (
                    db.get(m.PurchaseOrder, case.purchase_order_id)
                    if case.purchase_order_id
                    else None
                )
                days_to_impact = (
                    max((date.fromisoformat(po.promised_date) - date.today()).days, 0)
                    if po
                    else {
                        "quality_hold": 2,
                        "supplier_capacity_risk": 6,
                        "expiring_supplier_certificate": 14,
                        "moq_conflict": 21,
                        "unanswered_rfq": 21,
                    }.get(case.exception_type, 14)
                )
                case.severity = calculate_severity(case.dollars_at_risk, days_to_impact)
            out = provider.run_role(role, {"case": case, "policy": policy, "prior": outputs})
            outputs.append(out)
            db.add(
                m.AgentStep(
                    run_id=run.id,
                    role=role,
                    status="completed",
                    input_payload={"case_id": case.id, "policy_version": policy.version},
                    output_payload=out.model_dump(),
                    reasoning=out.reasoning,
                )
            )
            audit(db, case, "agent_step", details={"role": role})
        actions = outputs[2].actions
        communication = {
            "recipient": "supplier@example.test",
            "subject": f"Action required: {case.reference}",
            "body": f"Facts: {case.summary}\n\nRequested actions: Please provide a recovery plan and confirmed dates.\n\nAssumption: response timing is unconfirmed.",
        }
        rec = m.Recommendation(
            case_id=case.id,
            run_id=run.id,
            summary=outputs[2].reasoning,
            actions=actions,
            communication=communication,
            payload_hash=payload_hash(actions),
        )
        db.add(rec)
        db.flush()
        db.add(
            m.Communication(
                case_id=case.id,
                recommendation_id=rec.id,
                channel="email",
                recipient=communication["recipient"],
                subject=communication["subject"],
                body=communication["body"],
            )
        )
        transition(case, m.WorkflowState.RECOMMENDATION_READY)
        run.status = "completed"
        audit(db, case, "recommendation_generation", details={"recommendation_id": rec.id})
        db.commit()
        return rec
    except Exception as exc:
        run.status = "failed"
        run.error = str(exc)[:500]
        transition(case, m.WorkflowState.FAILED)
        audit(db, case, "failure", details={"stage": "agent_workflow"})
        db.commit()
        raise


class SimulatedTools:
    supported = {
        "draft_supplier_email",
        "send_supplier_email",
        "update_po_promise_date",
        "create_buyer_follow_up_task",
        "create_supplier_escalation",
        "request_alternate_supplier_quote",
        "place_po_on_review_hold",
    }

    def execute(self, action: m.ApprovedAction, attempt: int) -> ToolResult:
        if action.action_type not in self.supported:
            return ToolResult(
                status="failed", message="Unsupported simulated tool", retryable=False
            )
        if action.payload.get("fail_once") and attempt == 1:
            return ToolResult(
                status="failed",
                message="Synthetic supplier gateway timeout",
                retryable=True,
                details={"failure_code": "DEMO_TIMEOUT"},
            )
        return ToolResult(
            status="succeeded",
            message=f"Simulated {action.action_type.replace('_', ' ')} completed",
            details={
                "record_id": f"SIM-{action.id[:8]}",
                "label": "SIMULATED — no external system changed",
            },
        )


def execute_action(
    db: Session, action: m.ApprovedAction, key: str, tools: SimulatedTools
) -> m.ExecutionAttempt:
    existing = db.scalar(
        select(m.ExecutionAttempt).where(m.ExecutionAttempt.idempotency_key == key)
    )
    if existing:
        if existing.approved_action_id != action.id:
            raise ValueError("Idempotency key belongs to a different action")
        return existing
    approval = db.get(m.ApprovalRequest, action.approval_request_id)
    case = db.get(m.ProcurementCase, action.case_id)
    if case is None:
        raise ValueError("Action case no longer exists")
    if action.status == "succeeded":
        prior = db.scalar(
            select(m.ExecutionAttempt)
            .where(
                m.ExecutionAttempt.approved_action_id == action.id,
                m.ExecutionAttempt.status == "succeeded",
            )
            .order_by(m.ExecutionAttempt.attempt_number.desc())
        )
        if prior:
            return prior
    if action.status not in ("approved", "failed") or case.workflow_state not in (
        m.WorkflowState.APPROVED,
        m.WorkflowState.FAILED,
        m.WorkflowState.EXECUTING,
    ):
        raise ValueError("Action is not executable in its current state")
    if (
        not approval
        or approval.status != "approved"
        or approval.payload_hash != action.payload_hash
    ):
        raise ValueError("Approved payload does not match execution payload")
    claimed = db.execute(
        update(m.ApprovedAction)
        .where(
            m.ApprovedAction.id == action.id,
            m.ApprovedAction.status.in_(("approved", "failed")),
        )
        .values(status="executing")
    )
    if getattr(claimed, "rowcount", 0) != 1:
        db.rollback()
        raise ValueError("Action is already executing")
    db.commit()
    db.refresh(action)
    attempt_no = (
        db.scalar(
            select(func.count())
            .select_from(m.ExecutionAttempt)
            .where(m.ExecutionAttempt.approved_action_id == action.id)
        )
        or 0
    ) + 1
    if case.workflow_state in (m.WorkflowState.APPROVED, m.WorkflowState.FAILED):
        transition(case, m.WorkflowState.EXECUTING)
    try:
        result = tools.execute(action, attempt_no)
    except Exception as exc:
        result = ToolResult(
            status="failed",
            message="Simulated tool raised an unexpected error",
            details={"error_type": type(exc).__name__},
            retryable=True,
        )
    if attempt_no > 1:
        audit(db, case, "retry", details={"action_id": action.id, "attempt": attempt_no})
    attempt = m.ExecutionAttempt(
        approved_action_id=action.id,
        attempt_number=attempt_no,
        idempotency_key=key,
        status=result.status,
        input_payload=action.payload,
        output_payload=result.model_dump() if result.status == "succeeded" else None,
        error=result.message if result.status == "failed" else None,
    )
    db.add(attempt)
    action.execution_result = result.model_dump()
    action.status = result.status
    if result.status == "failed":
        action.failure_information = result.message
        transition(case, m.WorkflowState.FAILED)
        audit(db, case, "failure", details={"action_id": action.id, "retryable": result.retryable})
    else:
        remaining = (
            db.scalar(
                select(func.count())
                .select_from(m.ApprovedAction)
                .where(
                    m.ApprovedAction.case_id == case.id,
                    m.ApprovedAction.id != action.id,
                    m.ApprovedAction.status != "succeeded",
                )
            )
            or 0
        )
        if remaining == 0:
            transition(case, m.WorkflowState.COMPLETED)
            audit(db, case, "completion", details={"verified": True})
        audit(db, case, "action_execution", details={"action_id": action.id, "simulated": True})
    db.commit()
    return attempt
