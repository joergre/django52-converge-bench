import pytest

from portal.models import Organization


@pytest.mark.django_db
def test_organization_creation() -> None:
    org = Organization.objects.create(name="Hessische Testschule")
    assert org.pk is not None
