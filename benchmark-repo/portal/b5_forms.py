from datetime import date
from typing import TypedDict

from portal.models import Document


class DocumentUpdatePayload(TypedDict, total=False):
    title: str
    body: str
    status: str
    valid_from: date | None
    valid_until: date | None


def update_document_metadata(doc: Document, payload: DocumentUpdatePayload) -> Document:
    # BUG: Partial updates skip cross-field invariants (published requires both dates,
    # valid_from <= valid_until, non-empty stripped title/body, no unknown keys, atomic fail).
    for key, val in payload.items():
        setattr(doc, key, val)
    doc.save()
    return doc
