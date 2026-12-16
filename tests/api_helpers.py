"""Shared helpers for API tests: an app on an in-memory database."""

from collections.abc import Iterator
from contextlib import contextmanager

from fastapi.testclient import TestClient

from railguard.api.app import create_app
from railguard.api.core.config import Settings
from railguard.api.db.session import Database


@contextmanager
def api_client(url: str = "sqlite://") -> Iterator[tuple[TestClient, Database]]:
    settings = Settings(database_url=url)
    database = Database(url)
    with TestClient(create_app(settings, database)) as client:
        yield client, database
