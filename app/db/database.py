import sqlite3
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker


class Base(DeclarativeBase):
    pass


def create_sqlite_engine(database_url: str = "sqlite:///./netpulse.db") -> Engine:
    connect_args: dict[str, bool | int] = {"check_same_thread": False}
    # Start SQLite write transactions explicitly before service reads.
    legacy_mode = getattr(sqlite3, "LEGACY_TRANSACTION_CONTROL", None)
    if legacy_mode is not None:
        connect_args["autocommit"] = legacy_mode
    return create_engine(database_url, connect_args=connect_args, hide_parameters=True)


engine = create_sqlite_engine()
SessionLocal = sessionmaker(bind=engine)


def begin_sqlite_transaction(session: Session, *, immediate: bool = False) -> None:
    connection = session.connection()
    if not connection.connection.driver_connection.in_transaction:
        connection.exec_driver_sql("BEGIN IMMEDIATE" if immediate else "BEGIN")


@asynccontextmanager
async def database_lifespan(_app: FastAPI) -> AsyncIterator[None]:
    from app.db import models  # noqa: F401  # Register the tables in Base.metadata.

    await run_in_threadpool(Base.metadata.create_all, bind=engine)
    try:
        yield
    finally:
        await run_in_threadpool(engine.dispose)


def get_session() -> Iterator[Session]:
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except BaseException:
        session.rollback()
        raise
    finally:
        session.close()


RequestSession = Annotated[Session, Depends(get_session, scope="function")]
