from django.urls import path

from portal import b2_views

urlpatterns = [
    path("documents/<int:doc_id>/export/", b2_views.export_document_view, name="doc-export"),
]
