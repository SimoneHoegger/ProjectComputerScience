"""Contact requests: "Contact this person" sends one, clicking again withdraws it."""

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from database.models import ContactRequest, Student


def set_contact(db: Session, from_id: int, to_id: int, send: bool) -> bool:
    """Sends (send=True) or withdraws a request. Returns the new state."""
    if from_id == to_id or db.get(Student, to_id) is None:
        raise LookupError("Student not found.")

    existing = db.scalars(
        select(ContactRequest).where(
            ContactRequest.from_student_id == from_id,
            ContactRequest.to_student_id == to_id,
        )
    ).first()

    if send and existing is None:
        db.add(ContactRequest(
            from_student_id=from_id,
            to_student_id=to_id,
            created_at=datetime.now(timezone.utc).replace(tzinfo=None),
        ))
    elif not send and existing is not None:
        db.delete(existing)
    db.commit()
    return send
