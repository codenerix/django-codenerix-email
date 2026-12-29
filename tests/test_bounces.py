"""emails_recv: how a bounce is classified and tied to the message that caused it."""

from email import message_from_string
from uuid import UUID

import pytest

from codenerix_email.management.commands.emails_recv import Command
from codenerix_email.models import BOUNCE_HARD, BOUNCE_SOFT

TRACKING_ID = UUID("0b5e9f4c-7d1a-4c39-9a53-2f6f1c8e4d70")

# As RFC 3464 lays it out: the first block of the delivery-status part is about
# the message, the recipient's Action and Status come in the next one
DSN = """\
From: MAILER-DAEMON@mx.example.com
To: bounces@example.com
Subject: Undelivered Mail Returned to Sender
MIME-Version: 1.0
Content-Type: multipart/report; report-type=delivery-status; boundary="LIMIT"

--LIMIT
Content-Type: text/plain

Your message could not be delivered.
--LIMIT
Content-Type: message/delivery-status

Reporting-MTA: dns; mx.example.com
Arrival-Date: Fri, 14 Aug 2026 10:00:00 +0000

Final-Recipient: rfc822; user@example.net
Action: failed
Status: {status}
Diagnostic-Code: {diagnostic}

--LIMIT--
"""


@pytest.mark.parametrize(
    ("status", "diagnostic", "kind"),
    [
        ("5.1.1", "smtp; 550 5.1.1 User unknown", BOUNCE_HARD),
        ("4.2.2", "smtp; 452 4.2.2 Mailbox full", BOUNCE_SOFT),
    ],
)
def test_dsn_is_read_from_the_recipient_block(status: str, diagnostic: str, kind: str) -> None:
    message = message_from_string(DSN.format(status=status, diagnostic=diagnostic))
    assert Command().analyze_bounce(message) == (kind, f"{status} {diagnostic}")


@pytest.mark.parametrize(
    ("headers", "reason"),
    [
        ("X-Failed-Recipients: user@example.net", "Unknown (X-Failed-Recipients)"),
        (
            "Auto-Submitted: auto-replied\nSubject: Undeliverable: hello",
            "Unknown (Auto-Submitted + Keyword)",
        ),
        ("From: MAILER-DAEMON@mx.example.com", "Unknown (From Keyword)"),
        ("Subject: Mail delivery failed", "Unknown (Subject Keyword)"),
    ],
)
def test_bounce_without_a_status_code_is_soft(headers: str, reason: str) -> None:
    # A guess must not count towards dropping an address that may be valid
    message = message_from_string(f"{headers}\n\nbody\n")
    assert Command().analyze_bounce(message) == (BOUNCE_SOFT, reason)


def test_ordinary_reply_is_not_a_bounce() -> None:
    message = message_from_string("From: user@example.net\nSubject: Re: hello\n\nThanks\n")
    assert Command().analyze_bounce(message) == (None, None)


@pytest.mark.parametrize("written", [TRACKING_ID.hex, str(TRACKING_ID)], ids=["hex", "dashed"])
def test_tracking_id_is_found_in_the_quoted_text(written: str) -> None:
    # get_headers() writes the hex form
    message = message_from_string(
        f"From: user@example.net\nSubject: hello\n\nX-Codenerix-Tracking-ID: {written}\n"
    )
    assert Command().find_tracking_id(message) == written
