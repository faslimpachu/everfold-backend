from datetime import timedelta

from celery import shared_task
from django.utils import timezone

from .models import PrintJob
from .services import render_job

# A job marked "rendering" more recently than this is assumed to be in progress on another worker.
RENDER_LEASE = timedelta(minutes=16)


@shared_task(bind=True, acks_late=True, soft_time_limit=14 * 60, time_limit=15 * 60)
def render_print_job(self, job_id: int) -> str:
    """Render one print PDF. Safe to deliver twice: a job already rendering, or approved, is left alone.

    Failures are recorded on the job (status render_failed / preflight_failed, last_error) and retried
    by staff from the admin, not automatically: a broken design would fail the same way every time.
    """
    job = PrintJob.objects.select_related("order_item__design_version", "order", "partner").filter(pk=job_id).first()
    if job is None:
        return "missing"
    if job.status == "rendering" and job.updated_at and timezone.now() - job.updated_at < RENDER_LEASE:
        return "duplicate"
    return render_job(job).status
