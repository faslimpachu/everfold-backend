from django.conf import settings
from django.core.checks import Tags, Warning, register


@register(Tags.compatibility, deploy=True)
def storefront_revalidation_check(app_configs, **kwargs):
    if settings.IS_PRODUCTION and not settings.STOREFRONT_REVALIDATE_URL:
        return [
            Warning(
                "STOREFRONT_REVALIDATE_URL is not set: admin changes reach the storefront only after its time-based cache expires (up to 5 minutes).",
                hint="Set STOREFRONT_REVALIDATE_URL (e.g. http://web:3000/api/revalidate) and STOREFRONT_REVALIDATE_SECRET on the API, and REVALIDATE_SECRET on the web app.",
                id="cms.W001",
            )
        ]
    return []
