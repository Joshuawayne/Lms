"""Transaction-local RLS scope for connections running as ``lms_portal``.

Row-level security policies and SECURITY DEFINER functions read the caller's account, Supabase
user and session token hash from these settings. They are set with ``is_local = true`` so they
vanish at the end of the transaction and can never leak to the next request on a pooled
connection. Every portal adapter must call this at the start of each transaction.
"""

from __future__ import annotations

import uuid
from typing import Any

import psycopg


async def apply_portal_tx_scope(
    cur: psycopg.AsyncCursor[Any],
    *,
    session_token_hash: str,
    account_id: uuid.UUID,
    supabase_user_id: uuid.UUID,
) -> None:
    """Set the transaction-local identity that ``lms_portal`` RLS policies evaluate."""
    await cur.execute(
        "SELECT set_config('lms.session_token_hash', %(val)s, true)",
        {"val": session_token_hash},
    )
    await cur.execute(
        "SELECT set_config('lms.account_id', %(val)s, true)",
        {"val": str(account_id)},
    )
    await cur.execute(
        "SELECT set_config('lms.supabase_user_id', %(val)s, true)",
        {"val": str(supabase_user_id)},
    )
