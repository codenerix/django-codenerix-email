"""Markup of the row templates the lists load as static files."""

from html.parser import HTMLParser
from pathlib import Path

import pytest

import codenerix_email

STATIC_DIR = Path(codenerix_email.__file__).parent / "static" / "codenerix_email"

Tag = tuple[str, dict[str, str]]


class _Cells(HTMLParser):
    """Collects the tags of each top-level cell, the cell's own tag first."""

    def __init__(self) -> None:
        super().__init__()
        self.cells: list[list[Tag]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "td":
            self.cells.append([])
        self.cells[-1].append((tag, {name: value or "" for name, value in attrs}))


def _cells(name: str) -> list[list[Tag]]:
    parser = _Cells()
    parser.feed((STATIC_DIR / name).read_text(encoding="utf-8"))
    return parser.cells


def _with_class(cells: list[list[Tag]], name: str) -> list[tuple[int, str]]:
    return [
        (number, tag)
        for number, cell in enumerate(cells)
        for tag, attrs in cell
        if name in attrs.get("class", "").split()
    ]


@pytest.mark.parametrize("name", ["emailmessages_rows.html", "emailreceiveds_rows.html"])
def test_no_obsolete_tags(name: str) -> None:
    tags = {tag for cell in _cells(name) for tag, _ in cell}
    assert tags & {"center", "font", "nobr"} == set()


def test_message_cells_keep_their_layout() -> None:
    cells = _cells("emailmessages_rows.html")
    # One cell per labelled field of EmailMessage.__fields__()
    assert len(cells) == 14
    # Status, priority, retries, pk and content type are centered
    assert _with_class(cells, "text-center") == [
        (0, "td"),
        (1, "td"),
        (8, "td"),
        (10, "td"),
        (13, "div"),
    ]
    # Dates and bounces, plus the subject and the copy button inside their cell
    assert _with_class(cells, "text-nowrap") == [
        (2, "td"),
        (3, "td"),
        (6, "span"),
        (7, "td"),
        (9, "td"),
        (11, "span"),
    ]


@pytest.mark.parametrize(
    ("name", "expected"),
    [("emailmessages_rows.html", [11, 12, 13]), ("emailreceiveds_rows.html", [5])],
)
def test_cells_with_a_control_do_not_open_the_row(name: str, expected: list[int]) -> None:
    # The row opens the detail on click; a click on an inner control must not
    stopped = [
        number
        for number, ((_, attrs), *_) in enumerate(_cells(name))
        if attrs.get("ng-click") == "$event.stopPropagation();"
    ]
    assert stopped == expected
