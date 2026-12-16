from collections.abc import Callable

from django.contrib.auth.models import AbstractBaseUser
from django.utils import timezone

from portal.models import Course, Enrollment


class QuotaExceededError(Exception):
    pass


def book_course_seat(
    course_id: int,
    user: AbstractBaseUser,
    audit_hook: Callable[[Enrollment], None] | None = None,
) -> Enrollment:
    # BUG: Non-atomic read-modify-write, ignores reactivating cancelled enrollment cleanly,
    # and leaves seats_taken incremented if audit_hook raises an exception.
    course = Course.objects.get(pk=course_id)
    if course.seats_taken >= course.capacity:
        raise QuotaExceededError("Course is full")

    course.seats_taken += 1
    course.save(update_fields=["seats_taken"])

    enrollment = Enrollment.objects.create(
        course=course,
        user=user,
        status=Enrollment.STATUS_CONFIRMED,
        created_at=timezone.now(),
    )
    if audit_hook is not None:
        audit_hook(enrollment)
    return enrollment
