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
    include=["app.tasks.assets", "app.tasks.email"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
)


@worker_process_init.connect
def init_worker_managers(**_kwargs: object) -> None:
    setup_logging()
    # Connect after fork so each Celery worker process owns isolated sockets
    mongo_manager.connect()
    minio_manager.connect()
    logger.info("Celery worker connected to MongoDB and MinIO.")


@worker_process_shutdown.connect
def shutdown_worker_managers(**_kwargs: object) -> None:
    minio_manager.disconnect()
    mongo_manager.disconnect()
    logger.info("Celery worker disconnected from MongoDB and MinIO.")

