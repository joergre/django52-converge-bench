from __future__ import annotations

from datetime import date

from django.db.models import QuerySet

from portal.models import Enrollment


def get_berlin_daily_enrollments(organization_id: int, target_day: date) -> QuerySet:
    # BUG: UTC year/month/day filter ignores Europe/Berlin local midnight across DST switches
    # and forgets to filter only STATUS_CONFIRMED ordered by ('created_at', 'id').
    return Enrollment.objects.filter(
        course__organization_id=organization_id,
        created_at__year=target_day.year,
        created_at__month=target_day.month,
        created_at__day=target_day.day,
    )
