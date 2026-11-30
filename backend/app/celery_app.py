import os

from celery import Celery

from app.core.config import settings

# Task modules the worker must register. ``include`` is imported only when a
# worker boots, so the web process stays light, and the tasks are registered
# whether the worker starts with ``-A app.celery_app`` or ``-A app.celery_worker``.
# (Production used ``-A app.celery_app`` and silently discarded every forecast
# job as an "unregistered task".)
TASK_MODULES = [
    "app.tasks.forecast",
    "app.tasks.population_forecast",
    "app.tasks.epidemic_forecast",
]

celery_app = Celery(
    "health_project",
    broker=os.environ.get("CELERY_BROKER_URL") or settings.REDIS_URL,
    include=TASK_MODULES,
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    result_backend=None,
    task_ignore_result=True,
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
)

# Do not autodiscover or import task modules here — that pulls heavy AI/forecast
# code into the web process. ``include`` above defers the import to worker boot.
