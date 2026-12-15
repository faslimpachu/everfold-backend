"""Staff order management API."""
from __future__ import annotations

from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.db.models import Prefetch, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics, serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.audit.services import audit
from apps.designs.models import DesignAsset, DesignPage
from apps.designs.validation import referenced_asset_ids
from apps.fulfillment.models import PrintJob
from apps.fulfillment.tasks import render_print_job
from apps.notifications.models import Notification
from apps.notifications.models import TEMPLATE_CODES
from apps.notifications.services import create_order_notifications, eligible_channels, parse_channels, send_notification
from apps.payments.services import refund_order
from apps.shipping.models import Shipment
from apps.shipping.services import get_carrier
from common.exceptions import DomainError
from common.permissions import StaffPermission
from common.storage import private_storage

from .models import Order, OrderItem, OrderNote, OrderStatus
from .serializers import OrderAddressSerializer, OrderItemSerializer
from .state_machine import STATUS_NOTIFICATIONS, allowed_next, transition


def admin_orders():
    return Order.objects.select_related("user", "address").prefetch_related(
        Prefetch("items", queryset=OrderItem.objects.select_related("design", "design_version")), "payments", "shipments", "print_jobs",
        "notifications", "history", "notes",
    )


class AdminOrderListSerializer(serializers.ModelSerializer):
    status_label = serializers.CharField(source="get_status_display")
    payment_status_label = serializers.CharField(source="get_payment_status_display")
    item_count = serializers.SerializerMethodField()

    class Meta:
        model = Order
        fields = ["number", "customer_name", "phone", "email", "status", "status_label", "payment_status", "payment_status_label", "total",
                  "placed_at", "paid_at", "item_count"]

    def get_item_count(self, obj):
        return sum(i.quantity for i in obj.items.all())


class AdminOrderListView(generics.ListAPIView):
    permission_classes = [StaffPermission]
    required_permission = "orders.view"
    serializer_class = AdminOrderListSerializer

    def get_queryset(self):
        qs = admin_orders()
        p = self.request.query_params
        if p.get("q"):
            q = p["q"].strip()[:80]
            digits = "".join(ch for ch in q if ch.isdigit())
            cond = Q(number__icontains=q) | Q(customer_name__icontains=q) | Q(email__icontains=q)
            if len(digits) >= 4:
                cond |= Q(phone__contains=digits[-10:])
            qs = qs.filter(cond)
        if p.get("id", "").isdigit():
            qs = qs.filter(pk=int(p["id"]))
        if p.get("status"):
            qs = qs.filter(status__in=p["status"].split(","))
        if p.get("payment_status"):
            qs = qs.filter(payment_status__in=p["payment_status"].split(","))
        if p.get("from"):
            qs = qs.filter(placed_at__date__gte=p["from"])
        if p.get("to"):
            qs = qs.filter(placed_at__date__lte=p["to"])
        return qs


def order_detail_payload(order: Order) -> dict:
    storage = private_storage()
    items = []
    for item in order.items.all():
        doc = item.design_version.document
        assets = DesignAsset.objects.alive().filter(public_id__in=referenced_asset_ids(doc))
        previews = DesignPage.objects.filter(design_id=item.design_id).order_by("page_index") if item.design_id else []
        items.append({
            **OrderItemSerializer(item).data,
            "print_spec": item.print_spec,
            "design_version": item.design_version.version,
            "page_previews": [{"page": p.page_index, "kind": p.kind, "month": p.month, "url": storage.signed_url(p.thumbnail_key)} for p in previews],
            "assets": [{"id": str(a.public_id), "width": a.width, "height": a.height, "filename": a.original_filename,
                        "original_url": storage.signed_url(a.original_key, download_name=f"{order.number}-{a.public_id}.{a.original_key.rsplit('.', 1)[-1]}"),
                        "thumb_url": storage.signed_url(a.thumb_key)} for a in assets],
        })
    return {
        "number": order.number,
        "tracking_token": order.tracking_token,
        "status": order.status,
        "status_label": order.get_status_display(),
        "allowed_transitions": [{"value": s, "label": OrderStatus(s).label, "notifies": STATUS_NOTIFICATIONS.get(s, "")} for s in allowed_next(order)],
        "notification_channels": sorted(eligible_channels(order)),
        "notification_channels_enabled": list(settings.NOTIFICATION_CHANNELS),
        "payment_status": order.payment_status,
        "payment_status_label": order.get_payment_status_display(),
        "media_purged_at": order.media_purged_at,
        "media_retention_days": settings.ORDER_ASSET_RETENTION_DAYS,
        "customer": {"id": order.user_id, "name": order.customer_name, "email": order.email, "phone": order.phone,
                     "whatsapp_opt_in": order.whatsapp_opt_in},
        "address": OrderAddressSerializer(order.address).data,
        "delivery_instructions": order.delivery_instructions,
        "totals": {"subtotal": str(order.subtotal), "addons": str(order.addons_total), "discount": str(order.discount_total),
                   "shipping": str(order.shipping_total), "total": str(order.total), "coupon": order.coupon_code},
        "pricing_breakdown": order.pricing_breakdown,
        "placed_at": order.placed_at,
        "paid_at": order.paid_at,
        "expected_dispatch_date": order.expected_dispatch_date,
        "items": items,
        "payments": [{"id": p.pk, "provider": p.provider, "provider_order_id": p.provider_order_id, "provider_payment_id": p.provider_payment_id,
                      "amount": str(p.amount), "status": p.status, "method": p.method, "signature_verified": p.signature_verified,
                      "error": p.error_description, "refunded_amount": str(p.refunded_amount), "created_at": p.created_at,
                      "events": [{"type": e.event_type, "source": e.source, "signature_valid": e.signature_valid, "at": e.created_at,
                                  "error": e.processing_error} for e in p.events.all()[:20]]}
                     for p in order.payments.all()],
        "print_jobs": [{"id": j.pk, "item_id": j.order_item_id, "status": j.status, "status_label": j.get_status_display(),
                        "partner": j.partner.name if j.partner else None, "partner_id": j.partner_id, "preflight": j.preflight_report,
                        "pdf_size": j.pdf_size, "pdf_generated_at": j.pdf_generated_at, "qc_status": j.qc_status, "qc_notes": j.qc_notes,
                        "packaging_status": j.packaging_status, "approved_at": j.approved_at, "last_error": j.last_error}
                       for j in order.print_jobs.all()],
        "shipments": [{"id": s.pk, "provider": s.provider, "courier_name": s.courier_name, "tracking_number": s.tracking_number,
                       "tracking_url": s.tracking_url, "status": s.status, "dispatched_at": s.dispatched_at, "delivered_at": s.delivered_at,
                       "shipping_cost": str(s.shipping_cost), "events": s.events} for s in order.shipments.all()],
        "notifications": [{"id": n.pk, "template": n.template_code, "channel": n.channel, "status": n.status, "attempts": n.attempts,
                           "last_error": n.last_error, "sent_at": n.sent_at, "created_at": n.created_at} for n in order.notifications.all()],
        "history": [{"from": h.from_status, "to": h.to_status, "actor": h.actor.full_name or h.actor.phone if h.actor else h.actor_type,
                     "actor_type": h.actor_type, "note": h.note, "at": h.created_at} for h in order.history.select_related("actor")],
        "notes": [{"id": n.pk, "body": n.body, "author": (n.author.full_name or n.author.phone) if n.author else "", "at": n.created_at}
                  for n in order.notes.select_related("author")],
    }


class AdminOrderDetailView(APIView):
    permission_classes = [StaffPermission]
    required_permission = "orders.view"

    def get(self, request, number):
        return Response(order_detail_payload(get_object_or_404(admin_orders(), number=number)))


class _OrderAction(APIView):
    permission_classes = [StaffPermission]
    required_permission = "orders.manage"

    def order(self, number):
        return get_object_or_404(admin_orders(), number=number)

    def done(self, order):
        return Response(order_detail_payload(get_object_or_404(admin_orders(), pk=order.pk)))


class AdminOrderTransitionView(_OrderAction):
    def post(self, request, number):
        order = self.order(number)
        transition(order, str(request.data.get("status", "")), actor=request.user, actor_type="staff",
                   note=str(request.data.get("note", ""))[:500], request=request,
                   notify_channels=parse_channels(request.data.get("notify")))
        return self.done(order)


class AdminOrderNoteView(_OrderAction):
    def post(self, request, number):
        order = self.order(number)
        body = str(request.data.get("body", "")).strip()[:2000]
        if not body:
            raise DomainError("Note cannot be empty.", code="invalid")
        OrderNote.objects.create(order=order, author=request.user, body=body)
        audit("order.note_added", order, request=request)
        return self.done(order)


class AdminOrderRefundView(_OrderAction):
    required_permission = "payments.refund"

    def post(self, request, number):
        order = self.order(number)
        try:
            amount = Decimal(str(request.data.get("amount", "0")))
        except InvalidOperation as exc:
            raise DomainError("Enter a valid amount.", code="invalid_amount") from exc
        refund_order(order, amount, str(request.data.get("reason", ""))[:255], request.user)
        if order.status == OrderStatus.REFUND_REQUESTED:
            transition(order, OrderStatus.REFUNDED, actor=request.user, actor_type="staff", note="Refund issued", request=request)
        return self.done(order)


class AdminOrderNotifyView(_OrderAction):
    """Resend a notification template on one or both channels."""

    required_permission = "notifications.manage"

    def post(self, request, number):
        order = self.order(number)
        template = str(request.data.get("template", "order_confirmation"))
        if template not in dict(TEMPLATE_CODES):
            raise DomainError("Unknown notification template.", code="invalid_template")
        chosen = parse_channels(request.data.get("channel"))
        if not chosen:
            raise DomainError("Choose at least one channel.", code="invalid_channel")
        reachable = eligible_channels(order)
        missing = [c for c in chosen if c not in reachable]
        if len(chosen) == 1 and missing:
            reason = ("The customer has not opted in to WhatsApp updates." if missing[0] == "whatsapp" and order.phone
                      else f"This order has no {'email address' if missing[0] == 'email' else 'phone number'}.")
            raise DomainError(f"Cannot send by {missing[0] if missing[0] == 'email' else 'WhatsApp'}: {reason}", code="channel_unavailable")
        if not reachable:
            raise DomainError("This customer has no reachable channel.", code="channel_unavailable")
        results = []
        for n in create_order_notifications(order, template, force=True, channels=chosen):
            send_notification(n)
            results.append({"channel": n.channel, "status": n.status, "error": n.last_error})
        for c in missing:
            results.append({"channel": c, "status": "unavailable",
                            "error": "Customer has not opted in to WhatsApp" if c == "whatsapp" else "No email address on the order"})
        audit("order.notification_resent", order, request=request,
              changes={"template": template, "channels": chosen, "results": [(r["channel"], r["status"]) for r in results]})
        payload = order_detail_payload(get_object_or_404(admin_orders(), pk=order.pk))
        payload["notification_results"] = results
        return Response(payload)


class AdminNotificationRetryView(APIView):
    permission_classes = [StaffPermission]
    required_permission = "notifications.manage"

    def post(self, request, pk):
        n = get_object_or_404(Notification, pk=pk)
        n.status = "pending"
        n.save(update_fields=["status"])
        send_notification(n)
        return Response({"status": n.status, "last_error": n.last_error})


class AdminGeneratePrintFilesView(_OrderAction):
    required_permission = "fulfillment.manage"

    def post(self, request, number):
        order = self.order(number)
        if order.payment_status != "paid":
            raise DomainError("Print files can only be generated for paid orders.", code="not_paid")
        from apps.fulfillment.services import create_print_jobs

        for job in create_print_jobs(order):
            if job.status in ("queued", "preflight_failed", "render_failed", "rendered"):
                render_print_job.delay(job.pk)
        audit("order.print_files_requested", order, request=request)
        return self.done(order)


class AdminShipmentCreateView(_OrderAction):
    required_permission = "shipping.manage"

    def post(self, request, number):
        order = self.order(number)
        data = request.data
        notify = parse_channels(data.get("notify"))  # validate before saving anything
        shipment = Shipment.objects.create(
            order=order,
            provider=str(data.get("provider") or "manual"),
            courier_name=str(data.get("courier_name", ""))[:80],
            tracking_number=str(data.get("tracking_number", ""))[:80],
            tracking_url=str(data.get("tracking_url", ""))[:200],
            shipping_cost=Decimal(str(data.get("shipping_cost") or "0")),
            status="created",
        )
        if shipment.provider != "manual":
            result = get_carrier(shipment.provider).create_shipment(shipment)
            for k, v in result.items():
                setattr(shipment, k, v)
            shipment.save()
        if data.get("dispatch"):
            shipment.status = "in_transit"
            shipment.dispatched_at = timezone.now()
            shipment.events = [{"at": timezone.now().isoformat(), "status": "Dispatched", "location": ""}]
            shipment.save()
            if order.status == OrderStatus.PACKED:
                transition(order, OrderStatus.DISPATCHED, actor=request.user, actor_type="staff", note=f"AWB {shipment.tracking_number}", request=request,
                           notify_channels=notify)
        audit("shipment.created", shipment, request=request)
        return self.done(order)


class AdminShipmentUpdateView(APIView):
    permission_classes = [StaffPermission]
    required_permission = "shipping.manage"

    def patch(self, request, pk):
        shipment = get_object_or_404(Shipment, pk=pk)
        data = request.data
        notify = parse_channels(data.get("notify"))  # validate before saving anything
        for field in ("courier_name", "tracking_number", "tracking_url"):
            if field in data:
                setattr(shipment, field, str(data[field])[:200])
        new_status = data.get("status")
        if new_status and new_status in dict(Shipment.STATUSES):
            shipment.status = new_status
            event = {"at": timezone.now().isoformat(), "status": dict(Shipment.STATUSES)[new_status], "location": str(data.get("location", ""))[:80]}
            shipment.events = [*shipment.events, event]
            if new_status == "in_transit" and not shipment.dispatched_at:
                shipment.dispatched_at = timezone.now()
            if new_status == "delivered":
                shipment.delivered_at = timezone.now()
        shipment.save()
        order = shipment.order
        if new_status == "out_for_delivery" and notify != [] and order.status == OrderStatus.DISPATCHED:
            from apps.notifications.outbox import enqueue

            enqueue("order.notify", "order", order.pk, {"template": "out_for_delivery", "channels": notify})
        if new_status == "in_transit" and order.status == OrderStatus.PACKED:
            transition(order, OrderStatus.DISPATCHED, actor=request.user, actor_type="staff", request=request,
                       notify_channels=notify)
        if new_status == "delivered" and order.status == OrderStatus.DISPATCHED:
            transition(order, OrderStatus.DELIVERED, actor=request.user, actor_type="staff", request=request,
                       notify_channels=notify)
        audit("shipment.updated", shipment, request=request, changes=dict(data))
        return Response(order_detail_payload(get_object_or_404(admin_orders(), pk=order.pk)))


class AdminPrintJobView(APIView):
    permission_classes = [StaffPermission]
    required_permission = "fulfillment.manage"
    read_permission = "fulfillment.view"

    def get(self, request, pk):
        """Signed, expiring download link for the production PDF."""
        job = get_object_or_404(PrintJob, pk=pk)
        if not job.pdf_key:
            if job.order.media_purged_at:
                raise DomainError("The print file was deleted after the photo retention period.", code="media_purged", status_code=410)
            raise DomainError("No PDF generated yet.", code="not_rendered", status_code=404)
        audit("printjob.downloaded", job, request=request)
        return Response({"url": private_storage().signed_url(job.pdf_key, download_name=job.pdf_key.rsplit("/", 1)[-1])})

    def patch(self, request, pk):
        from apps.fulfillment.services import update_job

        job = get_object_or_404(PrintJob, pk=pk)
        update_job(job, dict(request.data), request.user, request)
        return Response(order_detail_payload(get_object_or_404(admin_orders(), pk=job.order_id)))


class AdminPrintJobApproveView(APIView):
    permission_classes = [StaffPermission]
    required_permission = "fulfillment.manage"

    def post(self, request, pk):
        from apps.fulfillment.services import approve_job

        job = get_object_or_404(PrintJob, pk=pk)
        approve_job(job, request.user, request)
        return Response(order_detail_payload(get_object_or_404(admin_orders(), pk=job.order_id)))
