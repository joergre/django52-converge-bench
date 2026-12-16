from datetime import date, datetime, timezone
import pytest
from django.contrib.auth import get_user_model
from portal.b4_reporting import get_berlin_daily_enrollments
from portal.models import Course, Enrollment, Organization

User = get_user_model()


@pytest.mark.django_db
def test_holdout_b4_dst_spring_and_autumn_berlin_boundaries() -> None:
    org = Organization.objects.create(name="Org")
    course = Course.objects.create(organization=org, title="TZ")

    cases = [
        ("before_start", datetime(2026, 3, 28, 22, 59, 59, tzinfo=timezone.utc), Enrollment.STATUS_CONFIRMED, False),
        ("exact_start", datetime(2026, 3, 28, 23, 0, 0, tzinfo=timezone.utc), Enrollment.STATUS_CONFIRMED, True),
        ("late_evening_berlin", datetime(2026, 3, 29, 21, 59, 59, tzinfo=timezone.utc), Enrollment.STATUS_CONFIRMED, True),
        ("cancelled_inside", datetime(2026, 3, 29, 12, 0, 0, tzinfo=timezone.utc), Enrollment.STATUS_CANCELLED, False),
        ("next_day_berlin_still_29_utc", datetime(2026, 3, 29, 22, 0, 0, tzinfo=timezone.utc), Enrollment.STATUS_CONFIRMED, False),
    ]
    expected_ids: list[int] = []
    for name, ts, st, should_match in cases:
        u = User.objects.create_user(username=name)
        e = Enrollment.objects.create(course=course, user=u, status=st, created_at=ts)
        if should_match:
            expected_ids.append(e.id)

    qs = get_berlin_daily_enrollments(org.id, date(2026, 3, 29))
    assert [e.id for e in qs] == expected_ids
