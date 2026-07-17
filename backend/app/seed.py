from datetime import UTC, datetime, timedelta

from sqlalchemy import delete
from sqlalchemy.orm import Session

from . import models as m
from .database import Base, SessionLocal, engine
from .services import audit

SCENARIOS = [
    (
        "late_purchase_order",
        "Critical late PO threatens Line 4",
        "critical",
        185000,
        0.96,
        "PO-10482",
        "Apex Motion Systems",
        "APX",
        "Servo drive assemblies are 12 days late; Line 4 stops in six days.",
    ),
    (
        "supplier_price_variance",
        "Invoice price exceeds contracted rate",
        "high",
        42000,
        0.91,
        "PO-10511",
        "Norwood Metals",
        "NWM",
        "Supplier acknowledgement is 8.4% above the contracted unit price.",
    ),
    (
        "missing_asn",
        "Advance shipping notice missing",
        "medium",
        68500,
        0.88,
        "PO-10537",
        "BlueRiver Components",
        "BRC",
        "Shipment is due tomorrow but no ASN or tracking data is available.",
    ),
    (
        "expiring_supplier_certificate",
        "ISO certificate expires in 14 days",
        "medium",
        27000,
        0.93,
        "CERT-220",
        "Precision Polymer Works",
        "PPW",
        "Required ISO 9001 certificate expires before the next scheduled receipt.",
    ),
    (
        "quality_hold",
        "Incoming material on quality hold",
        "critical",
        128000,
        0.97,
        "QH-883",
        "Summit Castings",
        "SMC",
        "Dimensional inspection failed for a production-critical casting lot.",
    ),
    (
        "moq_conflict",
        "MOQ exceeds planning requirement",
        "medium",
        31500,
        0.86,
        "RFQ-441",
        "Vector Fasteners",
        "VFT",
        "Supplier MOQ is 5,000 units against a requirement of 1,800.",
    ),
    (
        "unanswered_rfq",
        "Strategic RFQ unanswered",
        "low",
        18000,
        0.78,
        "RFQ-462",
        "Eastern Industrial Supply",
        "EIS",
        "No response after two follow-ups and the sourcing decision is due Friday.",
    ),
    (
        "supplier_capacity_risk",
        "Supplier capacity allocation reduced",
        "high",
        99000,
        0.92,
        "CAP-110",
        "Harbor Electronics",
        "HBE",
        "Supplier forecast shows a 35% allocation shortfall for the next four weeks.",
    ),
]
ACTIONS = {
    "late_purchase_order": [
        {"type": "send_supplier_email", "label": "Request supplier recovery plan"},
        {"type": "request_alternate_supplier_quote", "label": "Check approved alternate supplier"},
        {"type": "create_supplier_escalation", "label": "Escalate production exposure"},
    ],
    "supplier_price_variance": [
        {"type": "create_buyer_follow_up_task", "label": "Validate contract price"},
        {"type": "place_po_on_review_hold", "label": "Hold PO for commercial review"},
    ],
    "missing_asn": [{"type": "send_supplier_email", "label": "Request ASN and tracking"}],
    "expiring_supplier_certificate": [
        {"type": "send_supplier_email", "label": "Request renewed certificate"}
    ],
    "quality_hold": [
        {"type": "place_po_on_review_hold", "label": "Maintain review hold"},
        {"type": "create_supplier_escalation", "label": "Escalate quality containment"},
    ],
    "moq_conflict": [
        {"type": "request_alternate_supplier_quote", "label": "Request alternate quote"}
    ],
    "unanswered_rfq": [
        {"type": "create_buyer_follow_up_task", "label": "Create final RFQ follow-up"}
    ],
    "supplier_capacity_risk": [
        {
            "type": "create_supplier_escalation",
            "label": "Escalate allocation risk",
            "fail_once": True,
        },
        {"type": "request_alternate_supplier_quote", "label": "Request alternate capacity quote"},
    ],
}


def reset_and_seed(db: Session) -> None:
    for table in reversed(Base.metadata.sorted_tables):
        db.execute(delete(table))
    user = m.User(name="Maya Chen", email="maya.chen@procure-resolve.demo")
    db.add(user)
    db.flush()
    for idx, (
        kind,
        title,
        severity,
        risk,
        confidence,
        reference,
        supplier_name,
        code,
        summary,
    ) in enumerate(SCENARIOS):
        supplier = m.Supplier(name=supplier_name, code=code, risk_score=42 + idx * 4)
        db.add(supplier)
        db.flush()
        po = None
        if reference.startswith("PO-"):
            po = m.PurchaseOrder(
                po_number=reference,
                supplier_id=supplier.id,
                facility="Cedar Falls Assembly",
                status="open",
                promised_date=(datetime.now(UTC).date() + timedelta(days=2 - idx)).isoformat(),
            )
            db.add(po)
            db.flush()
            db.add(
                m.PurchaseOrderLine(
                    purchase_order_id=po.id,
                    part_number=f"PR-{4100 + idx}",
                    description="Synthetic production component",
                    quantity=1200 + idx * 300,
                    unit_price=74.5 + idx * 12,
                )
            )
        case = m.ProcurementCase(
            title=title,
            exception_type=kind,
            severity=severity,
            supplier_id=supplier.id,
            purchase_order_id=po.id if po else None,
            reference=reference,
            dollars_at_risk=risk,
            confidence=confidence,
            summary=summary,
            created_at=datetime.now(UTC) - timedelta(days=(1, 2, 5, 6, 9, 12, 16, 4)[idx]),
        )
        db.add(case)
        db.flush()
        db.add_all(
            [
                m.CaseEvidence(
                    case_id=case.id,
                    evidence_type="message",
                    title="Supplier communication",
                    content=f"Synthetic evidence: {summary}",
                    source="demo email archive",
                ),
                m.CaseEvidence(
                    case_id=case.id,
                    evidence_type="history",
                    title="Supplier performance history",
                    content=f"Synthetic history: {supplier_name} on-time delivery 87%; two prior escalations.",
                    source="demo supplier scorecard",
                ),
            ]
        )
        db.add(
            m.Policy(
                exception_type=kind,
                name=f"{title} playbook",
                playbook={
                    "trigger_conditions": [kind],
                    "severity_thresholds": {"critical": 100000, "high": 50000},
                    "required_evidence": ["supplier communication", "business exposure"],
                    "recommended_actions": ACTIONS[kind],
                    "approval_requirements": "Buyer approval required before every simulated external or ERP action",
                    "escalation_conditions": ["production exposure exceeds $75,000"],
                    "communication_template": "State facts, identify assumptions, request a dated response.",
                    "resolution_criteria": "Approved actions executed and case outcome verified",
                },
            )
        )
        audit(db, case, "case_creation", details={"synthetic": True})
        audit(db, case, "evidence_attachment", details={"count": 2})
    db.commit()


def main() -> None:
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        reset_and_seed(db)
    print("Seeded 8 synthetic ProcureResolve scenarios.")


if __name__ == "__main__":
    main()
