"""Relief Partner Management endpoints (upgraded from NextGen Delivery Hub Add Partner)."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Partner
from app.schemas import PartnerCreate
from app.services.notification_service import create_notification


router = APIRouter(prefix="/api/partners", tags=["Relief Partners"])


@router.get("")
def list_partners(db: Session = Depends(get_db)):
    rows = db.query(Partner).order_by(Partner.id.desc()).all()
    return [
        {
            "id": p.id,
            "partner_name": p.partner_name,
            "partner_type": p.partner_type,
            "contact_person": p.contact_person,
            "contact_email": p.contact_email,
            "contact_phone": p.contact_phone,
            "primary_location": p.primary_location,
            "services_covered": p.services_covered,
            "notes": p.notes,
            "verified": p.verified,
            "created_at": p.created_at.isoformat() if p.created_at else None,
        }
        for p in rows
    ]


@router.post("", status_code=201)
def create_partner(payload: PartnerCreate, db: Session = Depends(get_db)):
    partner = Partner(
        partner_name=payload.partner_name,
        partner_type=payload.partner_type,
        contact_person=payload.contact_person,
        contact_email=payload.contact_email,
        contact_phone=payload.contact_phone,
        primary_location=payload.primary_location,
        services_covered=payload.services_covered,
        notes=payload.notes,
        verified=True,
    )
    db.add(partner)
    create_notification(
        db,
        title=f"New Relief Partner Onboarded: {payload.partner_name}",
        message=f"{payload.partner_type} in {payload.primary_location} joined the Emergency Response Network.",
        category="emergency_request",
        severity="info",
        reference_type="partner",
        reference_id=payload.partner_name,
    )
    db.commit()
    db.refresh(partner)
    return {
        "id": partner.id,
        "partner_name": partner.partner_name,
        "partner_type": partner.partner_type,
        "contact_person": partner.contact_person,
        "contact_email": partner.contact_email,
        "contact_phone": partner.contact_phone,
        "primary_location": partner.primary_location,
        "services_covered": partner.services_covered,
        "notes": partner.notes,
        "verified": partner.verified,
        "created_at": partner.created_at.isoformat() if partner.created_at else None,
    }
