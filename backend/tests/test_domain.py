import pytest
from sqlalchemy import select

from app import models as m
from app.schemas import AgentRoleOutput
from app.services import (
    MockProvider,
    SimulatedTools,
    calculate_dollars_at_risk,
    calculate_severity,
    payload_hash,
    transition,
)


@pytest.mark.parametrize(
    ("quantity", "unit_value", "downtime", "expected"),
    [(100, 25, 0, 2500), (1200, 75, 95000, 185000), (-1, 50, -4, 0)],
)
def test_dollars_at_risk_rules(quantity, unit_value, downtime, expected):
    assert calculate_dollars_at_risk(quantity, unit_value, downtime) == expected


@pytest.mark.parametrize(
    ("exposure", "days", "expected"),
    [
        (100000, 20, "critical"),
        (1000, 2, "critical"),
        (50000, 20, "high"),
        (1000, 7, "high"),
        (20000, 30, "medium"),
        (1000, 30, "low"),
    ],
)
def test_severity_rules(exposure, days, expected):
    assert calculate_severity(exposure, days) == expected


@pytest.mark.parametrize("value", [{"a": 1}, [{"type": "email"}], {"nested": {"b": 2, "a": 1}}])
def test_payload_hash_is_stable(value):
    assert payload_hash(value) == payload_hash(value)


def test_payload_hash_ignores_key_order():
    assert payload_hash({"a": 1, "b": 2}) == payload_hash({"b": 2, "a": 1})


@pytest.mark.parametrize("target", [m.WorkflowState.INVESTIGATING, m.WorkflowState.CANCELLED])
def test_pending_allowed_transitions(db, target):
    case = db.scalar(select(m.ProcurementCase))
    transition(case, target)
    assert case.workflow_state == target


@pytest.mark.parametrize(
    "target",
    [
        m.WorkflowState.APPROVED,
        m.WorkflowState.EXECUTING,
        m.WorkflowState.COMPLETED,
        m.WorkflowState.FAILED,
    ],
)
def test_pending_forbidden_transitions(db, target):
    with pytest.raises(ValueError):
        transition(db.scalar(select(m.ProcurementCase)), target)


@pytest.mark.parametrize(
    "kind",
    [
        "late_purchase_order",
        "supplier_price_variance",
        "missing_asn",
        "expiring_supplier_certificate",
        "quality_hold",
        "moq_conflict",
        "unanswered_rfq",
        "supplier_capacity_risk",
    ],
)
def test_each_exception_has_policy_and_case(db, kind):
    assert db.scalar(select(m.Policy).where(m.Policy.exception_type == kind))
    assert db.scalar(select(m.ProcurementCase).where(m.ProcurementCase.exception_type == kind))


def test_seeded_data_is_synthetic(db):
    assert all(c.synthetic for c in db.scalars(select(m.ProcurementCase)))


def test_critical_demo_exposure(db):
    assert (
        db.scalar(
            select(m.ProcurementCase).where(m.ProcurementCase.reference == "PO-10482")
        ).dollars_at_risk
        == 185000
    )


@pytest.mark.parametrize("role", ["intake", "triage", "resolution_planner", "communication"])
def test_mock_provider_structured_roles(db, role):
    case = db.scalar(select(m.ProcurementCase))
    policy = db.scalar(select(m.Policy).where(m.Policy.exception_type == case.exception_type))
    out = MockProvider().run_role(role, {"case": case, "policy": policy})
    assert isinstance(out, AgentRoleOutput)
    assert out.role == role
    assert out.reasoning


@pytest.mark.parametrize("tool", sorted(SimulatedTools.supported))
def test_supported_tools_succeed(tool):
    action = m.ApprovedAction(
        id="12345678-0000-0000-0000-000000000000",
        approval_request_id="a",
        recommendation_id="r",
        case_id="c",
        action_type=tool,
        version=1,
        payload={},
        payload_hash="h",
    )
    result = SimulatedTools().execute(action, 1)
    assert result.status == "succeeded"
    assert result.simulated


def test_fail_once_is_retryable():
    action = m.ApprovedAction(
        id="12345678-0000-0000-0000-000000000000",
        approval_request_id="a",
        recommendation_id="r",
        case_id="c",
        action_type="create_supplier_escalation",
        version=1,
        payload={"fail_once": True},
        payload_hash="h",
    )
    assert SimulatedTools().execute(action, 1).retryable
    assert SimulatedTools().execute(action, 2).status == "succeeded"
