from datetime import date
import pytest
from django.core.exceptions import ValidationError
from portal.b5_forms import update_document_metadata
from portal.models import Document, Organization


@pytest.mark.django_db
def test_holdout_b5_atomic_validation_on_partial_publish_and_date_inversion() -> None:
    org = Organization.objects.create(name="Org")
    doc = Document.objects.create(
        organization=org,
        title="Entwurf",
        body="Inhalt",
        status=Document.STATUS_DRAFT,
        valid_from=date(2026, 6, 10),
        valid_until=None,
    )

    with pytest.raises(ValidationError):
        update_document_metadata(doc, {"title": "Geaendert", "status": Document.STATUS_PUBLISHED})
    doc.refresh_from_db()
    assert doc.title == "Entwurf"
    assert doc.status == Document.STATUS_DRAFT

    with pytest.raises(ValidationError):
        update_document_metadata(doc, {"valid_until": date(2026, 6, 1)})
    doc.refresh_from_db()
    assert doc.valid_until is None

    with pytest.raises(ValidationError):
        update_document_metadata(doc, {"title": "   "})

    with pytest.raises(ValidationError):
        update_document_metadata(doc, {"is_confidential": True})  # type: ignore[typeddict-unknown-key]

    updated = update_document_metadata(
        doc,
        {"status": Document.STATUS_PUBLISHED, "valid_until": date(2026, 6, 30)},
    )
    updated.refresh_from_db()
    assert updated.status == Document.STATUS_PUBLISHED
    assert updated.valid_until == date(2026, 6, 30)
