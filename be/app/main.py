import asyncio
from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.concurrency import run_in_threadpool

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.services.job_recovery import recover_abandoned_jobs

settings = get_settings()

logger = logging.getLogger(__name__)


async def _recover_jobs():
    try:
        recovered = await run_in_threadpool(recover_abandoned_jobs)
        if recovered:
            logger.warning("Marked %d abandoned OCR jobs interrupted; retry is available.", len(recovered))
    except Exception:
        logger.exception("OCR job recovery failed; will retry on the next sweep.")


async def _recovery_loop(stop: asyncio.Event):
    while not stop.is_set():
        try:
            await asyncio.wait_for(stop.wait(), timeout=settings.job_recovery_interval_seconds)
        except asyncio.TimeoutError:
            await _recover_jobs()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    await _recover_jobs()
    stop = asyncio.Event()
    task = asyncio.create_task(_recovery_loop(stop))
    try:
        yield
    finally:
        stop.set()
        # Do not cancel a thread that may still be committing a recovery.
        await task


app = FastAPI(title=settings.app_name, lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router)


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok", "app": settings.app_name, "env": settings.app_env}
