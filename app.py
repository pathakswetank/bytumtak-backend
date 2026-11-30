"""Render's default start command for Python services is `gunicorn app:app`.

The real entry point is config/wsgi.py. This alias lets the default command work too, so a service that was
created by hand (not from render.yaml) still starts. Prefer: gunicorn config.wsgi:application
"""
from config.wsgi import application as app  # noqa: F401
