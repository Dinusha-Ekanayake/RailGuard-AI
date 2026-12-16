"""FastAPI dependencies: a database session per request and the scenario library."""

from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from railguard.api.db.session import Database
from railguard.api.services.simulator import ScenarioLibrary


def get_database(request: Request) -> Database:
    database: Database = request.app.state.database
    return database


def get_session(database: Annotated[Database, Depends(get_database)]) -> Iterator[Session]:
    with database.session() as session:
        yield session


def get_library(request: Request) -> ScenarioLibrary:
    library: ScenarioLibrary = request.app.state.library
    return library


SessionDep = Annotated[Session, Depends(get_session)]
LibraryDep = Annotated[ScenarioLibrary, Depends(get_library)]
