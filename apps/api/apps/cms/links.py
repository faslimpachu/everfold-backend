"""Validation for admin-managed links (navigation, footer, buttons)."""
from __future__ import annotations

import re

from django.core.exceptions import ValidationError

# Internal paths ("/products", "/templates?x=1#y"), absolute https URLs, mailto: and tel:.
_LINK = re.compile(r"^(/[A-Za-z0-9\-._~/?#=&%+]*|https://[^\s]+|mailto:[^\s]+|tel:\+?[0-9 ()-]+)$")
# Back-office and system routes never belong in the public navigation.
_BLOCKED = ("/admin", "/api", "/studio", "/design-studio", "/_next")


def validate_link(href: str, where: str = "link") -> None:
    if not isinstance(href, str) or not href.strip():
        raise ValidationError(f"{where}: a link is required.")
    if not _LINK.match(href.strip()):
        raise ValidationError(f"{where}: '{href}' must be a site path like /products or a full https:// address.")
    if any(href == b or href.startswith(b + "/") or href.startswith(b + "?") for b in _BLOCKED):
        raise ValidationError(f"{where}: '{href}' is a system route and cannot be linked from the storefront menu.")


def validate_label(label, where: str) -> None:
    if not isinstance(label, str) or not label.strip() or len(label) > 40:
        raise ValidationError(f"{where}: a label of 1–40 characters is required.")


def validate_navigation(value) -> None:
    if value in (None, []):
        return
    if not isinstance(value, list) or len(value) > 12:
        raise ValidationError("Navigation must be a list of at most 12 items.")
    for i, item in enumerate(value, 1):
        if not isinstance(item, dict):
            raise ValidationError(f"Item {i} must be an object with label and href.")
        validate_label(item.get("label"), f"Item {i}")
        validate_link(item.get("href"), f"Item {i}")
        children = item.get("children") or []
        if not isinstance(children, list) or len(children) > 12:
            raise ValidationError(f"Item {i}: children must be a list of at most 12 links.")
        for j, child in enumerate(children, 1):
            if not isinstance(child, dict):
                raise ValidationError(f"Item {i}.{j} must be an object with label and href.")
            validate_label(child.get("label"), f"Item {i}.{j}")
            validate_link(child.get("href"), f"Item {i}.{j}")


def validate_footer_columns(value) -> None:
    if value in (None, []):
        return
    if not isinstance(value, list) or len(value) > 5:
        raise ValidationError("Footer columns must be a list of at most 5 columns.")
    for i, col in enumerate(value, 1):
        if not isinstance(col, dict):
            raise ValidationError(f"Column {i} must be an object with title and links.")
        validate_label(col.get("title"), f"Column {i}")
        items = col.get("links") or []
        if not isinstance(items, list) or len(items) > 12:
            raise ValidationError(f"Column {i}: links must be a list of at most 12 links.")
        for j, link in enumerate(items, 1):
            if not isinstance(link, dict):
                raise ValidationError(f"Column {i}, link {j} must be an object with label and href.")
            validate_label(link.get("label"), f"Column {i}, link {j}")
            validate_link(link.get("href"), f"Column {i}, link {j}")
