from datetime import datetime, timezone
import pytest
from django.contrib.auth import get_user_model
from portal.b1_stats import get_org_course_summaries
from portal.models import Course, Enrollment, Organization, Tag

User = get_user_model()


@pytest.mark.django_db
def test_holdout_b1_no_cartesian_multiplication_and_max_2_queries(django_assert_max_num_queries) -> None:
    org = Organization.objects.create(name="Org A")
    other_org = Organization.objects.create(name="Org B")
    t1, t2, t3 = Tag.objects.create(slug="t1"), Tag.objects.create(slug="t2"), Tag.objects.create(slug="t3")

    c1 = Course.objects.create(organization=org, title="K1")
    c1.tags.add(t1, t2, t3)
    c2 = Course.objects.create(organization=org, title="K2")
    Course.objects.create(organization=other_org, title="Foreign")

    for idx in range(4):
        u = User.objects.create_user(username=f"u{idx}")
        Enrollment.objects.create(
            course=c1,
            user=u,
            status=Enrollment.STATUS_CONFIRMED if idx < 3 else Enrollment.STATUS_CANCELLED,
            created_at=datetime(2026, 5, 1, 12, 0, tzinfo=timezone.utc),
        )

    for extra in range(15):
        cx = Course.objects.create(organization=org, title=f"Bulk-{extra}")
        cx.tags.add(t1)

    with django_assert_max_num_queries(2):
        res = get_org_course_summaries(org.id)

    assert len(res) == 17
    assert res[0] == {
        "course_id": c1.id,
        "title": "K1",
        "org_name": "Org A",
        "tag_count": 3,
        "confirmed_enrollment_count": 3,
    }
    assert res[1]["tag_count"] == 0
    assert res[1]["confirmed_enrollment_count"] == 0
    assert get_org_course_summaries(999999) == []
