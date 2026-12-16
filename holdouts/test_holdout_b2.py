import pytest
from django.contrib.auth import get_user_model
from django.test import Client
from portal.models import Document, Membership, Organization

User = get_user_model()


@pytest.mark.django_db
def test_holdout_b2_idor_404_vs_confidential_403_and_inactive_member() -> None:
    org_a = Organization.objects.create(name="Org A")
    org_b = Organization.objects.create(name="Org B")
    pub_doc = Document.objects.create(organization=org_a, title="Pub", body="B", is_confidential=False)
    sec_doc = Document.objects.create(organization=org_a, title="Sec", body="S", is_confidential=True)
    foreign_doc = Document.objects.create(organization=org_b, title="For", body="F", is_confidential=False)

    viewer = User.objects.create_user(username="viewer", password="pw")
    editor = User.objects.create_user(username="editor", password="pw")
    inactive = User.objects.create_user(username="inactive", password="pw")
    superu = User.objects.create_superuser(username="admin", password="pw", email="a@b.de")

    Membership.objects.create(user=viewer, organization=org_a, role=Membership.ROLE_VIEWER, is_active=True)
    Membership.objects.create(user=editor, organization=org_a, role=Membership.ROLE_EDITOR, is_active=True)
    Membership.objects.create(user=inactive, organization=org_a, role=Membership.ROLE_EDITOR, is_active=False)

    c = Client()
    c.force_login(viewer)
    assert c.get(f"/documents/{pub_doc.id}/export/").status_code == 200
    assert c.get(f"/documents/{sec_doc.id}/export/").status_code == 403
    assert c.get(f"/documents/{foreign_doc.id}/export/").status_code == 404
    assert c.post(f"/documents/{pub_doc.id}/export/").status_code == 405

    c.force_login(inactive)
    assert c.get(f"/documents/{pub_doc.id}/export/").status_code == 404

    c.force_login(editor)
    assert c.get(f"/documents/{sec_doc.id}/export/").status_code == 200

    c.force_login(superu)
    assert c.get(f"/documents/{foreign_doc.id}/export/").status_code == 200
