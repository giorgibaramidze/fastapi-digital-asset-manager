import logging

from celery import Celery
from celery.signals import worker_process_init, worker_process_shutdown

from app.core.config import settings
from app.core.logging import setup_logging
from app.managers.minio import minio_manager
from app.managers.mongo import mongo_manager

logger = logging.getLogger(__name__)


celery_app = Celery(
    "asset_manager",
    broker=settings.CELERY_BROKER_URL,
    include=["app.tasks.assets"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
)


@worker_process_init.connect
def init_worker_managers(**_kwargs: object) -> None:
    """Connect Mongo and MinIO once when each Celery worker process boots."""
    setup_logging()
    mongo_manager.connect()
    minio_manager.connect()


@worker_process_shutdown.connect
def shutdown_worker_managers(**_kwargs: object) -> None:
    """Close Mongo and MinIO connections when a Celery worker process exits."""
    logger.info("Celery worker connected to MongoDB and MinIO.")
    minio_manager.disconnect()
    mongo_manager.disconnect()
