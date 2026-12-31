import logging

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)


class HealthRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def ping_db(self) -> bool:
        try:
            await self._session.execute(text("SELECT 1"))
            return True
        except Exception as exc:
            # Probes run often: one line without traceback avoids log flood.
            logger.warning("Database health check failed: %s", exc)
            return False
