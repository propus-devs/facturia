"""Correo de bienvenida a los usuarios que crea el administrador. Sin contraseña ni direcciones en logs."""
import email.policy
import logging

from django.conf import settings
from django.contrib.staticfiles import finders
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.urls import reverse

logger = logging.getLogger(__name__)

LOGO_STATIC = "favicons/android-chrome-192x192.png"
LOGO_CID = "facturia-logo"


class InlineImageEmail(EmailMultiAlternatives):
    """Texto + HTML con una imagen incrustada (multipart/related, referenciada con `cid:`).

    Django 6.1 mete todo adjunto en multipart/mixed; para una imagen inline hace falta
    `related` dentro de la parte HTML, así que se añade al construir el mensaje.
    """
    inline_image: tuple[bytes, str, str] | None = None   # (bytes, subtipo, cid)

    def message(self, *, policy=email.policy.default):
        msg = super().message(policy=policy)
        if self.inline_image:
            data, subtype, cid = self.inline_image
            msg.get_body(("html",)).add_related(data, "image", subtype, cid=f"<{cid}>", disposition="inline")
        return msg


def build_welcome_email(user) -> InlineImageEmail:
    """Bienvenida con el logo incrustado (CID: se ve aunque el cliente bloquee imágenes remotas)."""
    context = {
        "name": user.first_name or user.username,
        "username": user.username,
        "company": user.client.name,
        "login_url": settings.PUBLIC_BASE_URL + reverse("login"),
        "logo_cid": LOGO_CID,
    }
    message = InlineImageEmail(
        subject="Te damos la bienvenida a FacturIA",
        body=render_to_string("emails/welcome.txt", context),
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=[user.email],
    )
    message.attach_alternative(render_to_string("emails/welcome.html", context), "text/html")

    logo_path = finders.find(LOGO_STATIC)
    if logo_path:
        with open(logo_path, "rb") as fh:
            message.inline_image = (fh.read(), "png", LOGO_CID)
    else:
        logger.warning("welcome email: logo no encontrado (%s)", LOGO_STATIC)
    return message


def send_welcome_email(user_id) -> str:
    """Envía la bienvenida. Devuelve `sent` o `skipped` (usuario inexistente, inactivo o sin email)."""
    from clients.models import CustomUser

    user = CustomUser.objects.select_related("client").filter(pk=user_id).first()
    if not user or not user.is_active or not user.email:
        return "skipped"
    build_welcome_email(user).send(fail_silently=False)
    logger.info("welcome email user=%s outcome=sent", user.pk)
    return "sent"
