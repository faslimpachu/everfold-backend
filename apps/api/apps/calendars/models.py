from __future__ import annotations

from django.db import models

from common.models import TimeStampedModel


class HolidaySet(TimeStampedModel):
    """
    A versioned, admin-curated collection of holidays for a region and year. Holiday
    dates are never hard-coded in the engine: only published sets appear to customers,
    and each set records where its dates were verified.
    """

    code = models.SlugField(max_length=60)
    name = models.CharField(max_length=120)
    region = models.CharField(max_length=20, default="IN", help_text="ISO region, e.g. IN or IN-KL")
    year = models.PositiveIntegerField()
    version = models.PositiveIntegerField(default=1)
    description = models.TextField(blank=True)
    source_note = models.TextField(blank=True, help_text="Where the dates were verified (gazette notification etc.)")
    is_published = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    default_enabled = models.BooleanField(default=False, help_text="Shown on new calendars unless the customer turns it off")
    # Display style for this set's dates; blank = the built-in default for the region
    fill_color = models.CharField(max_length=7, blank=True, help_text="Date tile background, e.g. #FCE9E8")
    border_color = models.CharField(max_length=7, blank=True, help_text="Hairline border, e.g. #E7B7B4")
    text_color = models.CharField(max_length=7, blank=True, help_text="Date number colour, e.g. #A83232")
    label_color = models.CharField(max_length=7, blank=True, help_text="Holiday name colour, e.g. #9E3434")

    class Meta:
        ordering = ["region", "year", "code", "-version"]
        constraints = [models.UniqueConstraint(fields=["code", "year", "version"], name="unique_holiday_set_version")]

    def __str__(self) -> str:
        return f"{self.name} {self.year} v{self.version}"


class Holiday(models.Model):
    holiday_set = models.ForeignKey(HolidaySet, on_delete=models.CASCADE, related_name="holidays")
    date = models.DateField()
    name = models.CharField(max_length=120)
    name_local = models.CharField(max_length=120, blank=True)
    CATEGORIES = [("national", "National holiday"), ("central", "Central Government holiday"), ("restricted", "Restricted holiday"),
                  ("kerala_public", "Kerala public holiday"), ("festival", "Festival"), ("observance", "Regional observance"),
                  ("custom", "Custom")]
    STATUS = [("verified", "Verified"), ("unverified", "Unverified")]
    is_public = models.BooleanField(default=True)
    category = models.CharField(max_length=20, choices=CATEGORIES, default="national")
    verification_status = models.CharField(max_length=12, choices=STATUS, default="unverified")
    source = models.CharField(max_length=255, blank=True, help_text="Gazette/notification reference or URL")
    notes = models.CharField(max_length=255, blank=True)
    display_name = models.CharField(max_length=60, blank=True, help_text="Short name printed in the date cell (blank = name)")
    occasion = models.SlugField(max_length=60, blank=True,
                                help_text="Same key in two sets on the same date = one entry (e.g. republic-day)")
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["date"]
        constraints = [models.UniqueConstraint(fields=["holiday_set", "date", "name"], name="unique_holiday_in_set")]

    @property
    def year(self) -> int:
        return self.date.year

    @property
    def label(self) -> str:
        return self.display_name or self.name
