import pytest
from django.contrib.auth import get_user_model
from portal.b3_booking import QuotaExceededError, book_course_seat
from portal.models import Course, Enrollment, Organization

User = get_user_model()


@pytest.mark.django_db
def test_holdout_b3_rollback_on_hook_failure_and_idempotent_rebook() -> None:
    org = Organization.objects.create(name="Org")
    course = Course.objects.create(organization=org, title="K", capacity=1, seats_taken=0)
    u1 = User.objects.create_user(username="u1")
    u2 = User.objects.create_user(username="u2")

    def boom(_e: Enrollment) -> None:
        raise RuntimeError("audit subsystem down")

    with pytest.raises(RuntimeError):
        book_course_seat(course.id, u1, audit_hook=boom)

    course.refresh_from_db()
    assert course.seats_taken == 0
    assert Enrollment.objects.count() == 0

    e1 = book_course_seat(course.id, u1)
    course.refresh_from_db()
    assert course.seats_taken == 1

    e1_again = book_course_seat(course.id, u1)
    course.refresh_from_db()
    assert e1_again.id == e1.id
    assert course.seats_taken == 1

    with pytest.raises(QuotaExceededError):
        book_course_seat(course.id, u2)

    e1.status = Enrollment.STATUS_CANCELLED
    e1.save(update_fields=["status"])
    course.seats_taken = 0
    course.save(update_fields=["seats_taken"])

    reactivated = book_course_seat(course.id, u1)
    course.refresh_from_db()
    assert reactivated.status == Enrollment.STATUS_CONFIRMED
    assert course.seats_taken == 1
