from celery import Celery
from celery.schedules import timedelta

from backend.app.core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "reclaim",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
    include=[
        "backend.app.tasks.processing",
        "backend.app.shafafiya.polling",
    ],
)

_beat_schedule = {}
if settings.shafafiya_login:
    _beat_schedule["poll-shafafiya-auth-every-120s"] = {
        "task": "backend.app.shafafiya.polling.poll_authorization_requests",
        "schedule": timedelta(seconds=settings.shafafiya_poll_interval_auth),
        "args": ["authorization"],
    }

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_routes={
        "backend.app.tasks.processing.process_prior_auth_request": {"queue": "ai_processing"},
        "backend.app.tasks.processing.extract_document_text": {"queue": "document_extraction"},
        "backend.app.tasks.processing.generate_criterion_embedding": {"queue": "default"},
        "backend.app.tasks.processing.upload_shafafiya_response": {"queue": "default"},
        "backend.app.shafafiya.polling.poll_authorization_requests": {"queue": "default"},
    },
    beat_schedule=_beat_schedule,
)
