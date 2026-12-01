import logging

from app.core.celery_app import celery_app
from app.core.config import settings
from app.managers.email import email_manager

logger = logging.getLogger(__name__)


@celery_app.task(
    name="email.send_verification",
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_jitter=True,
    max_retries=3,
)
def send_verification_email_task(to_email: str, code: str) -> None:
    expire_minutes = max(settings.OTP_EXPIRE_SECONDS // 60, 1)
    email_manager.send_verification_otp(
        to_email=to_email,
        code=code,
        expire_minutes=expire_minutes,
    )
    # Intentionally omit OTP code from logs
    logger.info("Sent verification email to %s", to_email)