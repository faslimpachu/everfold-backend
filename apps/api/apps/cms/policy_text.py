"""Business details in policy pages.

Policy texts (apps/cms/policies/*.md) name the seller, the Grievance Officer and the support contacts with
{{placeholders}} filled from Site settings when a page is served, so the published wording never goes stale when
a detail changes. A line whose detail is not set yet is left out, so customers never see a blank or a placeholder.
"""
from __future__ import annotations

import re

TOKEN = re.compile(r"\{\{\s*([a-z_]+)\s*\}\}")

# The details Indian e-commerce rules expect a seller to show (checked by `policy_details_missing`).
REQUIRED = {
    "legal_name": "Legal business name",
    "business_address": "Business address",
    "support_email": "Support email",
    "grievance_officer": "Grievance Officer name",
}


def _mobile(value: str) -> tuple[str, str]:
    digits = re.sub(r"\D", "", value or "")[-10:]
    return (f"+91 {digits[:5]} {digits[5:]}", f"91{digits}") if len(digits) == 10 else ("", "")


def policy_values(site) -> dict[str, str]:
    whatsapp, wa_digits = _mobile(site.whatsapp_number)
    phone, phone_digits = _mobile(site.support_phone)
    email = (site.support_email or "").strip()
    grievance_email = (site.grievance_officer_email or "").strip() or email
    address = " ".join(line.strip().rstrip(",") + "," for line in (site.business_address or "").splitlines() if line.strip()).rstrip(",")
    return {
        "brand": site.brand_name or "",
        "legal_name": (site.legal_name or "").strip(),
        "business_address": address,
        "gstin": (site.gstin or "").strip().upper(),
        "city": (site.city or "").strip(),
        "support_email": f"[{email}](mailto:{email})" if email else "",
        "grievance_email": f"[{grievance_email}](mailto:{grievance_email})" if grievance_email else "",
        "grievance_officer": (site.grievance_officer_name or "").strip(),
        "whatsapp": f"[{whatsapp}](https://wa.me/{wa_digits})" if whatsapp else "",
        "support_phone": f"[{phone}](tel:+{phone_digits})" if phone else "",
    }


def render_policy(text: str, site=None) -> str:
    """Fill {{placeholders}}; drop any line whose placeholder has no value (unknown names count as empty)."""
    if "{{" not in (text or ""):
        return text
    if site is None:
        from .models import SiteSettings

        site = SiteSettings.load()
    values = policy_values(site)
    out = []
    for line in text.split("\n"):
        names = TOKEN.findall(line)
        if names and not all(values.get(n) for n in names):
            continue
        out.append(TOKEN.sub(lambda m: values[m.group(1)], line))
    return "\n".join(_drop_empty_sections(out))


def _drop_empty_sections(lines: list[str]) -> list[str]:
    """Remove a heading whose section is left with no text (every line in it needed a missing detail)."""
    keep = []
    for i, line in enumerate(lines):
        if line.startswith("#"):
            level = len(line) - len(line.lstrip("#"))
            rest = []
            for nxt in lines[i + 1:]:
                if nxt.startswith("#") and len(nxt) - len(nxt.lstrip("#")) <= level:
                    break
                rest.append(nxt)
            if not any(x.strip() for x in rest):
                continue
        if line.strip() or (keep and keep[-1].strip()):  # no leading or doubled blank lines
            keep.append(line)
    return keep


def policy_details_missing(site=None) -> list[str]:
    """Labels of the seller details still to fill in under Admin > Settings."""
    if site is None:
        from .models import SiteSettings

        site = SiteSettings.load()
    values = policy_values(site)
    return [label for key, label in REQUIRED.items() if not values.get(key)]
