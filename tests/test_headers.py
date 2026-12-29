"""Outgoing messages: Message-ID and sender."""

import logging
import re
from typing import Any

import pytest
from django.core.management import call_command
from pytest_django import Settings

from codenerix_email.models import EmailMessage


@pytest.fixture(autouse=True)
def _senders(settings: Settings) -> None:
    # A display name, as many projects set it
    settings.EMAIL_FROM = "Example News <news@example.com>"
    settings.CLIENT_EMAIL_FROM = "Example News <news@example.com>"
    settings.DEFAULT_FROM_EMAIL = "Example <hello@example.org>"


def _is_message_id(value: str, domain: str) -> bool:
    return re.fullmatch(rf"<[0-9a-f]{{32}}-\d+@{re.escape(domain)}>", value) is not None


def test_message_id_takes_the_bare_domain() -> None:
    assert _is_message_id(EmailMessage().get_headers()["Message-ID"], "example.com")


def test_message_id_falls_back_to_the_default_sender(settings: Settings) -> None:
    del settings.EMAIL_FROM
    assert _is_message_id(EmailMessage().get_headers()["Message-ID"], "example.org")


@pytest.mark.django_db
@pytest.mark.parametrize("options", [{"email": "to@example.com"}, {}], ids=["address", "admins"])
def test_email_test_message_id(
    options: dict[str, str], settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings.ADMINS = [("Admin", "to@example.com")]

    def not_sent(self: EmailMessage, **kwargs: Any) -> None:
        """The command stores the message before sending it."""

    monkeypatch.setattr(EmailMessage, "send", not_sent)
    call_command("email_test", **options)

    message = EmailMessage.objects.get()
    assert message.eto == "to@example.com"
    assert message.headers is not None
    assert _is_message_id(message.headers["Message-ID"], "example.com")


@pytest.mark.django_db
def test_missing_sender_is_filled_in_and_reported(
    settings: Settings, caplog: pytest.LogCaptureFixture
) -> None:
    settings.DEFAULT_FROM_EMAIL = "hello@example.org"
    with caplog.at_level(logging.WARNING, logger="CodenerixEmail:EmailMessage"):
        message = EmailMessage.objects.create(eto="to@example.com", subject="Hello", body="Body")

    message.refresh_from_db()
    assert message.efrom == "hello@example.org"
    assert len(caplog.messages) == 1
    # Enough to find the code that forgot the sender
    assert "without efrom" in caplog.text
    assert "'to@example.com'" in caplog.text
    assert "'Hello'" in caplog.text


@pytest.mark.django_db
def test_given_sender_is_kept(caplog: pytest.LogCaptureFixture) -> None:
    message = EmailMessage.objects.create(
        efrom="other@example.net", eto="to@example.com", subject="Hello", body="Body"
    )
    assert message.efrom == "other@example.net"
    assert caplog.messages == []
