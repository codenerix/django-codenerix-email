"""Smoke tests: the app loads, the checks pass, every module imports and the
catalogs compile."""

import importlib
import pkgutil
import shutil
import subprocess
from pathlib import Path

import pytest
from django.apps import apps
from django.core.management import call_command

import codenerix_email

PACKAGE_DIR = Path(codenerix_email.__file__).parent

# Settings module kept in the package for mypy; it defines constants only
SKIP_MODULES = {"codenerix_email.test_settings"}


def _modules() -> list[str]:
    infos = pkgutil.walk_packages([str(PACKAGE_DIR)], prefix="codenerix_email.")
    return sorted(info.name for info in infos if info.name not in SKIP_MODULES)


def _catalogs() -> list[Path]:
    return sorted(PACKAGE_DIR.glob("locale/*/LC_MESSAGES/*.po"))


def test_app_is_installed() -> None:
    assert apps.get_app_config("codenerix_email").name == "codenerix_email"


# Django 6.1's model checks query the database backend
@pytest.mark.django_db
def test_system_checks_are_clean() -> None:
    call_command("check", fail_level="WARNING")


@pytest.mark.django_db
def test_no_missing_migrations() -> None:
    call_command("makemigrations", "codenerix_email", "--check", "--dry-run", verbosity=0)


def test_every_module_is_found() -> None:
    # Guards the parametrization below against walking the wrong directory
    assert "codenerix_email.models" in _modules()
    assert "codenerix_email.management.commands.emails_send" in _modules()


@pytest.mark.parametrize("name", _modules())
def test_module_imports(name: str) -> None:
    importlib.import_module(name)


@pytest.mark.skipif(shutil.which("msgfmt") is None, reason="gettext (msgfmt) not installed")
@pytest.mark.parametrize("po", _catalogs(), ids=lambda p: p.parts[-3])
def test_catalog_compiles(po: Path, tmp_path: Path) -> None:
    subprocess.run(
        ["msgfmt", "--check", "-o", str(tmp_path / "django.mo"), str(po)],
        check=True,
    )
