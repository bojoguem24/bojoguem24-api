import structlog
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from src.application.use_cases.sync_subsidies import SyncSubsidiesUseCase

logger = structlog.get_logger()

# 03:00 KST (UTC+9) = 18:00 UTC
_SYNC_HOUR_UTC = 18
_SYNC_MINUTE_UTC = 0


def create_scheduler(sync_use_case: SyncSubsidiesUseCase) -> AsyncIOScheduler:
    """
    Build an AsyncIOScheduler with a single daily sync job.

    The scheduler must be started/stopped by the caller (e.g. in the FastAPI
    lifespan context).  misfire_grace_time=3600 allows the job to run up to
    1 hour late if the process was down at the scheduled time.
    """
    scheduler = AsyncIOScheduler()

    async def _run_sync() -> None:
        logger.info("scheduled_sync.start")
        try:
            result = await sync_use_case.execute()
            logger.info("scheduled_sync.done", **result)
        except Exception as exc:
            logger.error("scheduled_sync.failed", error=str(exc), exc_info=True)

    scheduler.add_job(
        _run_sync,
        trigger=CronTrigger(
            hour=_SYNC_HOUR_UTC,
            minute=_SYNC_MINUTE_UTC,
            timezone="UTC",
        ),
        id="daily_subsidy_sync",
        replace_existing=True,
        misfire_grace_time=3600,
    )

    return scheduler
