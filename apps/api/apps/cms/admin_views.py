"""Admin API for CMS pages and policies: CRUD (generic) plus publishing a reviewed policy draft."""
from __future__ import annotations

from django.utils.dateparse import parse_date
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.audit.services import audit
from common.admin_api import admin_viewset
from common.exceptions import DomainError

from .models import CMSPage

_Base = admin_viewset(CMSPage, permission="cms.manage", search=["slug", "title"], filters_=["is_policy", "is_published"],
                      read_only=["version"])


class CMSPageAdminViewSet(_Base):
    @action(detail=True, methods=["post"], url_path="publish-draft")
    def publish_draft(self, request, pk=None):
        page = self.get_object()
        effective = parse_date(str(request.data.get("effective_date") or "")) if request.data.get("effective_date") else None
        try:
            page.publish_draft(effective_date=effective)
        except ValueError as exc:
            raise DomainError(str(exc), code="no_draft") from exc
        audit("cmspage.published", page, request=self.request, changes={"version": page.version, "effective_date": str(page.effective_date)})
        return Response(self.get_serializer(page).data)
