from typing import TypedDict

from django.db.models import Count

from portal.models import Course, Organization


class CourseSummary(TypedDict):
    course_id: int
    title: str
    org_name: str
    tag_count: int
    confirmed_enrollment_count: int


def get_org_course_summaries(organization_id: int) -> list[CourseSummary]:
    # BUG 1: Joining tags AND enrollments without distinct=True multiplies counts,
    #        and cancelled enrollments are wrongly counted too.
    # BUG 2: Querying Organization inside the loop causes N+1 SQL queries.
    qs = (
        Course.objects.filter(organization_id=organization_id)
        .annotate(
            tag_count=Count("tags"),
            confirmed_enrollment_count=Count("enrollments"),
        )
        .order_by("id")
    )
    results: list[CourseSummary] = []
    for c in qs:
        org = Organization.objects.get(pk=c.organization_id)
        results.append(
            {
                "course_id": c.id,
                "title": c.title,
                "org_name": org.name,
                "tag_count": int(c.tag_count),
                "confirmed_enrollment_count": int(c.confirmed_enrollment_count),
            }
        )
    return results
