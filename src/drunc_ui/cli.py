"""Executable entry points for drunc-ui."""

import os
import sys

from django.core.management import execute_from_command_line


def manage() -> None:
    """Run Django management commands."""
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "drunc_ui.settings.settings")
    execute_from_command_line(sys.argv)


def run_gunicorn() -> None:
    """Run the drunc-ui WSGI application with Gunicorn."""
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "drunc_ui.settings.settings")
    os.execvp("gunicorn", ["gunicorn", "drunc_ui.wsgi:application", *sys.argv[1:]])


def run_uvicorn() -> None:
    """Run the drunc-ui ASGI application with Uvicorn."""
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "drunc_ui.settings.settings")
    os.execvp("uvicorn", ["uvicorn", "drunc_ui.asgi:application", *sys.argv[1:]])
