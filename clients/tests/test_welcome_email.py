import smtplib
from unittest import mock

import pytest
from django.core import mail
from django.urls import reverse

from clients import emails, tasks
from clients.models import CustomUser


@pytest.fixture
def admin_logged(client, client_entity):
    admin = CustomUser.objects.create_superuser(
        username="root", email="root@example.com", password="pass", client=client_entity
    )
    client.force_login(admin)
    return client


def _payload(client_entity, **extra):
    return {
        "client": client_entity.pk, "username": "nuevo", "email": "nuevo@example.com",
        "usable_password": "true", "password1": "Una-clave-larga-123", "password2": "Una-clave-larga-123",
        **extra,
    }


@pytest.fixture
def eager(settings):
    settings.CELERY_TASK_ALWAYS_EAGER = True
    from billing_ai.celery import app
    app.conf.task_always_eager = True
    yield
    app.conf.task_always_eager = False


@pytest.mark.django_db
def test_admin_creating_user_sends_welcome(admin_logged, client_entity, eager, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        response = admin_logged.post(reverse("admin:clients_customuser_add"), _payload(client_entity))
    assert response.status_code == 302
    assert len(mail.outbox) == 1
    msg = mail.outbox[0]
    assert msg.to == ["nuevo@example.com"]
    assert "bienvenida" in msg.subject.lower()
    assert "nuevo" in msg.body and client_entity.name in msg.body
    assert "Una-clave-larga-123" not in msg.body  # nunca la contraseña
    assert "contraseña provisional" in msg.body and "Cuenta" in msg.body


@pytest.mark.django_db
def test_welcome_has_html_with_inline_logo(client_entity):
    user = CustomUser.objects.create_user(username="ana", email="ana@example.com", password="x", client=client_entity,
                                          first_name="Ana")
    msg = emails.build_welcome_email(user)
    html, mime = msg.alternatives[0]
    assert mime == "text/html" and "cid:facturia-logo" in html and "Ana" in html
    mime = msg.message()
    assert mime.get_content_type() == "multipart/alternative"
    related = mime.get_body(("related",)) or next(p for p in mime.walk() if p.get_content_type() == "multipart/related")
    assert [p.get("Content-ID") for p in related.iter_parts()][-1] == "<facturia-logo>"


@pytest.mark.django_db
def test_no_welcome_without_email(admin_logged, client_entity, eager, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        admin_logged.post(reverse("admin:clients_customuser_add"), _payload(client_entity, email=""))
    assert CustomUser.objects.filter(username="nuevo").exists()
    assert mail.outbox == []


@pytest.mark.django_db
def test_editing_user_does_not_resend(admin_logged, client_entity, eager, django_capture_on_commit_callbacks):
    user = CustomUser.objects.create_user(username="ana", email="ana@example.com", password="x", client=client_entity)
    data = {"client": client_entity.pk, "username": "ana", "email": "ana@example.com", "is_active": "on",
            "date_joined_0": "2026-01-01", "date_joined_1": "00:00:00"}
    with django_capture_on_commit_callbacks(execute=True):
        admin_logged.post(reverse("admin:clients_customuser_change", args=[user.pk]), data)
    assert mail.outbox == []


@pytest.mark.django_db(transaction=True)   # el aviso se añade en on_commit: debe ejecutarse de verdad
def test_user_created_even_if_queue_is_down(admin_logged, client_entity):
    with mock.patch("clients.tasks.send_welcome_email.delay", side_effect=OSError("redis")):
        response = admin_logged.post(reverse("admin:clients_customuser_add"), _payload(client_entity), follow=True)
    assert CustomUser.objects.filter(username="nuevo").exists()
    assert "no se pudo encolar" in response.content.decode()


@pytest.mark.django_db
def test_skips_inactive_or_missing_user(client_entity):
    user = CustomUser.objects.create_user(username="ana", email="ana@example.com", password="x",
                                          client=client_entity, is_active=False)
    assert emails.send_welcome_email(user.pk) == "skipped"
    assert emails.send_welcome_email(999999) == "skipped"
    assert mail.outbox == []


@pytest.mark.django_db
def test_task_retries_transient_and_swallows_permanent(client_entity):
    user = CustomUser.objects.create_user(username="ana", email="ana@example.com", password="x", client=client_entity)
    with mock.patch("clients.emails.send_welcome_email", side_effect=smtplib.SMTPAuthenticationError(535, b"x")):
        assert tasks.send_welcome_email.apply(args=[user.pk]).get() == "failed"
    with mock.patch("clients.emails.send_welcome_email", side_effect=TimeoutError()), \
            mock.patch.object(tasks.send_welcome_email, "retry", side_effect=tasks.MaxRetriesExceededError()):
        assert tasks.send_welcome_email.apply(args=[user.pk]).get() == "failed"
