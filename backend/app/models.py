from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from uuid import uuid4

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from .database import Base


def now() -> datetime:
    return datetime.now(UTC)


def uid() -> str:
    return str(uuid4())


class WorkflowState(StrEnum):
    PENDING = "pending"
    INVESTIGATING = "investigating"
    RECOMMENDATION_READY = "recommendation_ready"
    AWAITING_APPROVAL = "awaiting_approval"
    APPROVED = "approved"
    EXECUTING = "executing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class Timestamped:
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, onupdate=now)


class User(Timestamped, Base):
    __tablename__ = "users"
    name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(255), unique=True)
    status: Mapped[str] = mapped_column(String(30), default="active")


class Supplier(Timestamped, Base):
    __tablename__ = "suppliers"
    name: Mapped[str] = mapped_column(String(160))
    code: Mapped[str] = mapped_column(String(30), unique=True)
    status: Mapped[str] = mapped_column(String(30), default="active")
    risk_score: Mapped[float] = mapped_column(Float, default=0)


class PurchaseOrder(Timestamped, Base):
    __tablename__ = "purchase_orders"
    po_number: Mapped[str] = mapped_column(String(40), unique=True)
    supplier_id: Mapped[str] = mapped_column(ForeignKey("suppliers.id"))
    facility: Mapped[str] = mapped_column(String(120))
    status: Mapped[str] = mapped_column(String(30))
    promised_date: Mapped[str] = mapped_column(String(20))


class PurchaseOrderLine(Timestamped, Base):
    __tablename__ = "purchase_order_lines"
    purchase_order_id: Mapped[str] = mapped_column(ForeignKey("purchase_orders.id"))
    part_number: Mapped[str] = mapped_column(String(80))
    description: Mapped[str] = mapped_column(String(200))
    quantity: Mapped[int] = mapped_column(Integer)
    unit_price: Mapped[float] = mapped_column(Float)
    status: Mapped[str] = mapped_column(String(30), default="open")


class ProcurementCase(Timestamped, Base):
    __tablename__ = "procurement_cases"
    title: Mapped[str] = mapped_column(String(220))
    exception_type: Mapped[str] = mapped_column(String(60))
    severity: Mapped[str] = mapped_column(String(20))
    supplier_id: Mapped[str] = mapped_column(ForeignKey("suppliers.id"))
    purchase_order_id: Mapped[str | None] = mapped_column(
        ForeignKey("purchase_orders.id"), nullable=True
    )
    reference: Mapped[str] = mapped_column(String(60))
    dollars_at_risk: Mapped[float] = mapped_column(Float)
    confidence: Mapped[float] = mapped_column(Float)
    workflow_state: Mapped[str] = mapped_column(String(40), default=WorkflowState.PENDING)
    summary: Mapped[str] = mapped_column(Text)
    synthetic: Mapped[bool] = mapped_column(Boolean, default=True)
    correlation_id: Mapped[str] = mapped_column(String(36), default=uid)


class CaseEvent(Timestamped, Base):
    __tablename__ = "case_events"
    case_id: Mapped[str] = mapped_column(ForeignKey("procurement_cases.id"))
    event_type: Mapped[str] = mapped_column(String(60))
    status: Mapped[str] = mapped_column(String(30), default="recorded")
    payload: Mapped[dict] = mapped_column(JSON, default=dict)


class CaseEvidence(Timestamped, Base):
    __tablename__ = "case_evidence"
    case_id: Mapped[str] = mapped_column(ForeignKey("procurement_cases.id"))
    evidence_type: Mapped[str] = mapped_column(String(40))
    title: Mapped[str] = mapped_column(String(180))
    content: Mapped[str] = mapped_column(Text)
    source: Mapped[str] = mapped_column(String(100))
    status: Mapped[str] = mapped_column(String(30), default="verified")


class AgentRun(Timestamped, Base):
    __tablename__ = "agent_runs"
    case_id: Mapped[str] = mapped_column(ForeignKey("procurement_cases.id"))
    status: Mapped[str] = mapped_column(String(30))
    provider: Mapped[str] = mapped_column(String(30))
    correlation_id: Mapped[str] = mapped_column(String(36))
    error: Mapped[str | None] = mapped_column(Text, nullable=True)


class AgentStep(Timestamped, Base):
    __tablename__ = "agent_steps"
    run_id: Mapped[str] = mapped_column(ForeignKey("agent_runs.id"))
    role: Mapped[str] = mapped_column(String(60))
    status: Mapped[str] = mapped_column(String(30))
    input_payload: Mapped[dict] = mapped_column(JSON)
    output_payload: Mapped[dict] = mapped_column(JSON)
    reasoning: Mapped[str] = mapped_column(Text)


class Recommendation(Timestamped, Base):
    __tablename__ = "recommendations"
    case_id: Mapped[str] = mapped_column(ForeignKey("procurement_cases.id"))
    run_id: Mapped[str] = mapped_column(ForeignKey("agent_runs.id"))
    version: Mapped[int] = mapped_column(Integer, default=1)
    status: Mapped[str] = mapped_column(String(30), default="proposed")
    summary: Mapped[str] = mapped_column(Text)
    actions: Mapped[list] = mapped_column(JSON)
    communication: Mapped[dict] = mapped_column(JSON)
    payload_hash: Mapped[str] = mapped_column(String(64))


class ApprovalRequest(Timestamped, Base):
    __tablename__ = "approval_requests"
    case_id: Mapped[str] = mapped_column(ForeignKey("procurement_cases.id"))
    recommendation_id: Mapped[str] = mapped_column(ForeignKey("recommendations.id"))
    status: Mapped[str] = mapped_column(String(30), default="pending")
    approver_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    approved_payload: Mapped[list | None] = mapped_column(JSON, nullable=True)
    payload_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)


class ApprovedAction(Timestamped, Base):
    __tablename__ = "approved_actions"
    approval_request_id: Mapped[str] = mapped_column(ForeignKey("approval_requests.id"))
    recommendation_id: Mapped[str] = mapped_column(ForeignKey("recommendations.id"))
    case_id: Mapped[str] = mapped_column(ForeignKey("procurement_cases.id"))
    action_type: Mapped[str] = mapped_column(String(80))
    version: Mapped[int] = mapped_column(Integer)
    payload: Mapped[dict] = mapped_column(JSON)
    payload_hash: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(30), default="approved")
    execution_result: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    failure_information: Mapped[str | None] = mapped_column(Text, nullable=True)


class Communication(Timestamped, Base):
    __tablename__ = "communications"
    case_id: Mapped[str] = mapped_column(ForeignKey("procurement_cases.id"))
    recommendation_id: Mapped[str] = mapped_column(ForeignKey("recommendations.id"))
    channel: Mapped[str] = mapped_column(String(30))
    recipient: Mapped[str] = mapped_column(String(255))
    subject: Mapped[str] = mapped_column(String(220))
    body: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(30), default="draft")


class ExecutionAttempt(Timestamped, Base):
    __tablename__ = "execution_attempts"
    approved_action_id: Mapped[str] = mapped_column(ForeignKey("approved_actions.id"))
    attempt_number: Mapped[int] = mapped_column(Integer)
    idempotency_key: Mapped[str] = mapped_column(String(120), unique=True)
    status: Mapped[str] = mapped_column(String(30))
    input_payload: Mapped[dict] = mapped_column(JSON)
    output_payload: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    simulated: Mapped[bool] = mapped_column(Boolean, default=True)


class Policy(Timestamped, Base):
    __tablename__ = "policies"
    exception_type: Mapped[str] = mapped_column(String(60), unique=True)
    name: Mapped[str] = mapped_column(String(160))
    version: Mapped[int] = mapped_column(Integer, default=1)
    status: Mapped[str] = mapped_column(String(30), default="active")
    playbook: Mapped[dict] = mapped_column(JSON)


class AuditEvent(Timestamped, Base):
    __tablename__ = "audit_events"
    case_id: Mapped[str | None] = mapped_column(ForeignKey("procurement_cases.id"), nullable=True)
    event_type: Mapped[str] = mapped_column(String(60))
    actor: Mapped[str] = mapped_column(String(120))
    correlation_id: Mapped[str] = mapped_column(String(36))
    details: Mapped[dict] = mapped_column(JSON, default=dict)
