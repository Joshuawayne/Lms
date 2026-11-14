"""ASGI entry point used by Uvicorn."""

import asyncio
import sys

# On Windows, psycopg async requires SelectorEventLoop instead of ProactorEventLoop
if sys.platform == "win32" and sys.version_info < (3, 14):
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

import os

from app.bootstrap import create_app
from app.config import Settings

settings = Settings()

if os.environ.get("LMS_IDENTITY_PROVIDER") == "fake" or settings.environment == "test":
    from app.modules.identity.infrastructure.in_memory import (
        FakeIdentityProvider,
        ReversibleTestCipher,
    )

    app = create_app(
        settings=settings,
        identity_provider=FakeIdentityProvider(),
        token_cipher=ReversibleTestCipher(),
    )
else:
    app = create_app(settings=settings)
