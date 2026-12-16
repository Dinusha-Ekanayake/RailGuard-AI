"""ASGI entry point: ``uvicorn railguard.api.main:app``."""

from railguard.api.app import create_app

app = create_app()
