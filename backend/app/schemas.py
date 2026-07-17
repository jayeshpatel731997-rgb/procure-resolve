from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class CaseOut(ORM):
    id: str
    title: str
    exception_type: str
    severity: str
    supplier_id: str
    purchase_order_id: str | None
    reference: str
    dollars_at_risk: float
    confidence: float
    workflow_state: str
    summary: str
    synthetic: bool
    correlation_id: str


class EvidenceOut(ORM):
    id: str
    evidence_type: str
    title: str
    content: str
    source: str
    status: str


class RecommendationOut(ORM):
    id: str
    case_id: str
    version: int
    status: str
    summary: str
    actions: list[dict[str, Any]]
    communication: dict[str, Any]
    payload_hash: str


class ApprovalIn(BaseModel):
    model_config = ConfigDict(extra="forbid")


class RejectIn(BaseModel):
    reason: str = Field(min_length=3, max_length=500)


class EditIn(BaseModel):
    actions: list[dict[str, Any]] = Field(min_length=1, max_length=10)


class ExecuteIn(BaseModel):
    approved_action_id: str


class PolicyOut(ORM):
    id: str
    exception_type: str
    name: str
    version: int
    status: str
    playbook: dict[str, Any]


class PolicyUpdate(BaseModel):
    playbook: dict[str, Any]


class AgentRoleOutput(BaseModel):
    role: str
    reasoning: str
    facts: list[str]
    assumptions: list[str]
    actions: list[dict[str, Any]] = Field(default_factory=list)


class ToolResult(BaseModel):
    status: Literal["succeeded", "failed"]
    simulated: bool = True
    message: str
    details: dict[str, Any] = Field(default_factory=dict)
    retryable: bool = False


class ErrorDetail(BaseModel):
    code: str
    message: str
    correlation_id: str | None = None


class ErrorEnvelope(BaseModel):
    error: ErrorDetail


class AgentApprovalRequestIn(BaseModel):
    recommendation_id: str = Field(min_length=1, max_length=64)
    recommendation_version: int = Field(ge=1)
    payload_hash: str = Field(pattern=r"^[a-f0-9]{64}$")


class AgentDecisionIn(AgentApprovalRequestIn):
    decision: Literal["approve", "reject", "edit"]
    buyer_email: str = Field(min_length=3, max_length=255)
    rejection_reason: str | None = Field(default=None, min_length=3, max_length=500)
    edited_actions: list[dict[str, Any]] | None = Field(default=None, min_length=1, max_length=10)


class AgentExecuteIn(BaseModel):
    approved_action_id: str = Field(min_length=1, max_length=64)
    recommendation_version: int = Field(ge=1)
    payload_hash: str = Field(pattern=r"^[a-f0-9]{64}$")
    payload: dict[str, Any]
