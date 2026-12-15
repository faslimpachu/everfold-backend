"""Simple tax-invoice style PDF for paid orders (seller details from SiteSettings)."""
from __future__ import annotations

import io

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

from apps.cms.models import SiteSettings


def render_invoice_pdf(order) -> bytes:
    site = SiteSettings.load()
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    w, h = A4
    y = h - 20 * mm
    c.setFont("Helvetica-Bold", 16)
    c.drawString(20 * mm, y, site.brand_name)
    c.setFont("Helvetica", 9)
    y -= 6 * mm
    for line in [*(site.business_address.splitlines() if site.business_address else []), f"GSTIN: {site.gstin}" if site.gstin else "",
                 site.support_email]:
        if line:
            c.drawString(20 * mm, y, line[:90])
            y -= 4.5 * mm
    c.setFont("Helvetica-Bold", 12)
    c.drawRightString(w - 20 * mm, h - 20 * mm, "INVOICE")
    c.setFont("Helvetica", 9)
    c.drawRightString(w - 20 * mm, h - 26 * mm, f"Order {order.number}")
    c.drawRightString(w - 20 * mm, h - 31 * mm, f"Date {order.paid_at:%d %b %Y}" if order.paid_at else "")
    payment = order.payments.filter(status__in=["captured", "refunded", "partially_refunded"]).first()
    if payment:
        c.drawRightString(w - 20 * mm, h - 36 * mm, f"Payment ID {payment.provider_payment_id}")

    y -= 6 * mm
    a = order.address
    c.setFont("Helvetica-Bold", 10)
    c.drawString(20 * mm, y, "Bill / Ship to")
    c.setFont("Helvetica", 9)
    for line in [a.full_name, a.line1, a.line2, f"{a.city}, {a.state} {a.pincode}"]:
        if line:
            y -= 4.5 * mm
            c.drawString(20 * mm, y, line[:90])

    y -= 12 * mm
    c.setFont("Helvetica-Bold", 9)
    c.drawString(20 * mm, y, "Item")
    c.drawRightString(140 * mm, y, "Qty")
    c.drawRightString(165 * mm, y, "Unit")
    c.drawRightString(w - 20 * mm, y, "Amount")
    c.line(20 * mm, y - 2 * mm, w - 20 * mm, y - 2 * mm)
    c.setFont("Helvetica", 9)
    for item in order.items.all():
        y -= 7 * mm
        c.drawString(20 * mm, y, f"{item.product_name}: {item.variant_name}"[:70])
        c.drawRightString(140 * mm, y, str(item.quantity))
        c.drawRightString(165 * mm, y, f"{item.unit_price + item.addons_unit:,.2f}")
        c.drawRightString(w - 20 * mm, y, f"{item.line_total:,.2f}")
        for addon in item.addons:
            y -= 4.5 * mm
            c.drawString(24 * mm, y, f"+ {addon['name']} (Rs. {addon['price']})"[:70])
    y -= 6 * mm
    c.line(110 * mm, y, w - 20 * mm, y)
    rows = [("Subtotal", order.subtotal + order.addons_total), ("Discounts", -order.discount_total), ("Shipping", order.shipping_total),
            ("Total (INR)", order.total)]
    for label, value in rows:
        y -= 6 * mm
        c.setFont("Helvetica-Bold" if label.startswith("Total") else "Helvetica", 9)
        c.drawString(110 * mm, y, label)
        c.drawRightString(w - 20 * mm, y, f"{value:,.2f}")
    y -= 10 * mm
    c.setFont("Helvetica", 8)
    c.drawString(20 * mm, y, site.price_note)
    c.showPage()
    c.save()
    return buf.getvalue()
