"""process_queue(): a failure is logged, reaches the caller and frees the queue."""

import logging

import pytest

from codenerix_email.models import EmailMessage


class BrokenConnection:
    """Fails with an error send() does not handle by itself."""

    def open(self) -> None:
        raise RuntimeError("no transport")


@pytest.mark.django_db
def test_failure_is_logged_and_frees_the_queue(caplog: pytest.LogCaptureFixture) -> None:
    queued = [
        EmailMessage.objects.create(
            efrom="from@example.com",
            eto=f"to{priority}@example.com",
            subject="Subject",
            body="Body",
            headers={},
            priority=priority,
        )
        for priority in (1, 2, 3)
    ]

    with caplog.at_level(logging.WARNING, logger="CodenerixEmail:EmailMessage"):
        # The original error, not one raised while reporting it
        with pytest.raises(RuntimeError, match="no transport"):
            EmailMessage.process_queue(connection=BrokenConnection())

    assert caplog.messages == [f"Error at EmailMessage<{queued[0].pk}>: no transport"]
    # Nothing is left marked as being sent, so the next run takes them again
    assert not EmailMessage.objects.filter(sending=True).exists()
    assert list(EmailMessage.objects.order_by("priority").values_list("log", flat=True)) == [
        "Error: no transport\n",
        None,
        None,
    ]
