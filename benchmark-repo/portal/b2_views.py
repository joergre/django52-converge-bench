from django.contrib.auth.decorators import login_required
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404

from portal.models import Document


@login_required
def export_document_view(request: HttpRequest, doc_id: int) -> HttpResponse:
    if request.method != "GET":
        return HttpResponse(status=405)
    # BUG: Missing active Membership check on doc.organization (must return 404 on foreign org)
    # and missing editor role check when doc.is_confidential is True (403 for same-org viewer).
    doc = get_object_or_404(Document, pk=doc_id)
    return JsonResponse(
        {
            "id": doc.id,
            "organization_id": doc.organization_id,
            "title": doc.title,
            "body": doc.body,
            "is_confidential": doc.is_confidential,
        }
    )
