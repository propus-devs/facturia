import logging
import smtplib

from celery import shared_task
from celery.exceptions import MaxRetriesExceededError
from django.conf import settings

logger = logging.getLogger(__name__)

RETRYABLE = (smtplib.SMTPServerDisconnected, smtplib.SMTPConnectError, smtplib.SMTPHeloError,
             smtplib.SMTPDataError, TimeoutError, ConnectionError)


@shared_task(bind=True, name="clients.send_welcome_email")
def send_welcome_email(self, user_id):
    """Bienvenida por email; reintenta con backoff si el SMTP falla. Un fallo nunca afecta al alta."""
    from clients import emails

    try:
        return emails.send_welcome_email(user_id)
    except RETRYABLE as exc:
        delay = settings.EMAIL_RETRY_BASE_SECONDS * (2 ** self.request.retries)
        try:
            raise self.retry(countdown=delay, max_retries=settings.EMAIL_MAX_RETRIES)
        except MaxRetriesExceededError:
            logger.error("welcome email user=%s: agotados los reintentos (%s)", user_id, type(exc).__name__)
            return "failed"
    except Exception as exc:  # noqa: BLE001  (auth SMTP, destinatario rechazado…: no se reintenta)
        # Solo el tipo: el mensaje de un error SMTP puede incluir direcciones de correo.
        logger.error("welcome email user=%s: fallo no reintentable (%s)", user_id, type(exc).__name__)
        return "failed"
