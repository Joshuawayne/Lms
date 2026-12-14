"""PostgreSQL connection factories and readiness probe targeting the private lms schema.

Implements least-privilege runtime connection management with explicit SET ROLE
execution outside transaction blocks (`lms_api` for public catalogue/applications,
`lms_portal` for authenticated sessions and portal access), preventing transaction
nesting bugs and ensuring atomic commit and rollback behavior.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Callable
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from pathlib import Path
from typing import Any, Literal

import psycopg
from pydantic import SecretStr

AsyncConnectionFactory = Callable[[], AbstractAsyncContextManager[psycopg.AsyncConnection[Any]]]
RuntimeDatabaseRole = Literal["lms_api", "lms_portal"]


def _build_conninfo(dsn: SecretStr, sslrootcert: Path | None, connect_timeout: int) -> str:
    conninfo_dict = psycopg.conninfo.conninfo_to_dict(dsn.get_secret_value())
    is_loopback = conninfo_dict.get("host") in ("127.0.0.1", "localhost", None)
    # Remote hosts always verify the server certificate. Without LMS_DATABASE_SSLROOTCERT
    # libpq looks for its default root.crt and the connection fails closed rather than
    # silently falling back to an unverified or plaintext session.
    sslmode = conninfo_dict.get("sslmode") or ("disable" if is_loopback else "verify-full")
    effective_sslrootcert = None if is_loopback else (str(sslrootcert) if sslrootcert else None)
    return psycopg.conninfo.make_conninfo(
        dsn.get_secret_value(),
        connect_timeout=connect_timeout,
        sslmode=sslmode,
        sslrootcert=effective_sslrootcert,
    )


class PostgresProbe:
    """Readiness probe that checks database connectivity and lms schema readiness."""

    def __init__(self, dsn: SecretStr, sslrootcert: Path | None = None) -> None:
        self._dsn = dsn
        self._sslrootcert = sslrootcert

    async def ping(self) -> bool:
        """Verify database connectivity, schema availability and query capability."""
        try:
            conninfo_str = _build_conninfo(self._dsn, self._sslrootcert, connect_timeout=3)
            # Health checks must not hold a web request open indefinitely.
            async with asyncio.timeout(5):
                connection = await psycopg.AsyncConnection.connect(
                    conninfo_str,
                    autocommit=True,
                )
                async with connection:
                    cursor = await connection.execute("SELECT 1 FROM lms.programs LIMIT 1")
                    await cursor.fetchone()
                    return True
        except (psycopg.Error, OSError):
            # Connection errors can contain credentials or host details.
            return False


@asynccontextmanager
async def _make_role_connection(
    dsn: SecretStr,
    sslrootcert: Path | None,
    role: RuntimeDatabaseRole,
) -> AsyncIterator[psycopg.AsyncConnection[Any]]:
    """Open a PostgreSQL connection and switch to a fixed restricted runtime role."""
    conninfo_str = _build_conninfo(dsn, sslrootcert, connect_timeout=5)
    connection = await psycopg.AsyncConnection.connect(
        conninfo_str,
        autocommit=True,
    )
    try:
        if role == "lms_api":
            await connection.execute("SET ROLE lms_api;")
        else:
            await connection.execute("SET ROLE lms_portal;")
        yield connection
    finally:
        await connection.close()


@asynccontextmanager
async def make_api_connection(
    dsn: SecretStr,
    sslrootcert: Path | None = None,
) -> AsyncIterator[psycopg.AsyncConnection[Any]]:
    """Open a PostgreSQL connection under the restricted lms_api role.

    Uses autocommit=True so SET ROLE does not leave an open transaction,
    allowing repository-level transactions to control commit and rollback
    boundaries explicitly.
    """
    async with _make_role_connection(dsn, sslrootcert, "lms_api") as connection:
        yield connection


@asynccontextmanager
async def make_portal_connection(
    dsn: SecretStr,
    sslrootcert: Path | None = None,
) -> AsyncIterator[psycopg.AsyncConnection[Any]]:
    """Open a PostgreSQL connection under the restricted lms_portal role.

    Uses autocommit=True so SET ROLE does not leave an open transaction,
    allowing portal repository transactions to set transaction-local RLS
    context (`is_local = true`) and control commit/rollback explicitly.
    """
    async with _make_role_connection(dsn, sslrootcert, "lms_portal") as connection:
        yield connection


def create_connection_factory(
    dsn: SecretStr,
    sslrootcert: Path | None = None,
) -> AsyncConnectionFactory:
    """Return an async context-manager factory returning an lms_api connection."""
    return lambda: make_api_connection(dsn, sslrootcert)


def create_portal_connection_factory(
    dsn: SecretStr,
    sslrootcert: Path | None = None,
) -> AsyncConnectionFactory:
    """Return an async context-manager factory returning an lms_portal connection."""
    return lambda: make_portal_connection(dsn, sslrootcert)
