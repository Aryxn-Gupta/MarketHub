"""MarketHub Automated Homepage Ranking Engine Background Worker.

Runs periodically to recompute Trending Now, Popular Picks, and Featured Products
rankings using verified sales velocities and rating signals.

Key Guarantees:
- PostgreSQL Advisory Lock: Only one worker across multiple Uvicorn worker processes
  executes ranking recalculation at any time.
- Safe Connection Lifecycle: Lock is acquired and released on the same dedicated connection;
  connections and sessions are closed properly without leaking.
- Non-blocking: Long sleeps happen without holding any database transaction or session.
- Graceful Shutdown: Responds promptly to application termination signals.
"""

from __future__ import annotations

import logging
import os
import sys
import threading
import time
from datetime import datetime, timezone
from typing import Optional

# Ensure backend directory is in path
_CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
if _CURRENT_DIR not in sys.path:
    sys.path.insert(0, _CURRENT_DIR)

from database import SessionLocal
from app.services.ranking_service import (
    acquire_ranking_advisory_lock,
    release_ranking_advisory_lock,
    refresh_homepage_rankings_cache,
)

logger = logging.getLogger("markethub.ranking_worker")


class HomepageRankingWorker:
    """Embedded background worker for periodic homepage ranking calculation."""

    def __init__(
        self,
        interval_seconds: Optional[float] = None,
        db_factory=SessionLocal,
    ):
        if interval_seconds is None:
            # Default to 3600 seconds (1 hour); can be overridden via environment
            env_val = os.getenv("RANKING_WORKER_INTERVAL_SECONDS", "3600")
            try:
                interval_seconds = float(env_val)
            except ValueError:
                interval_seconds = 3600.0

        self.interval_seconds = max(5.0, float(interval_seconds))
        self.db_factory = db_factory
        self._stop_event = threading.Event()

    def stop(self) -> None:
        """Signal the worker to stop processing."""
        logger.info("HomepageRankingWorker stop requested.")
        self._stop_event.set()

    @property
    def is_stopped(self) -> bool:
        return self._stop_event.is_set()

    def run_once(self) -> bool:
        """Execute a single atomic ranking refresh with advisory lock protection.
        Returns True if execution ran, False if skipped due to locked or error.
        """
        db = self.db_factory()
        lock_acquired = False
        try:
            # 1. Attempt non-blocking advisory lock
            lock_acquired = acquire_ranking_advisory_lock(db)
            if not lock_acquired:
                logger.debug("Ranking advisory lock held by another process. Skipping execution.")
                return False

            logger.info("Ranking advisory lock acquired. Refreshing homepage rankings cache...")
            now = datetime.now(timezone.utc)
            stats = refresh_homepage_rankings_cache(db, now=now)
            logger.info("Homepage rankings refreshed successfully: %s", stats)
            return True

        except Exception as exc:
            logger.error("Error executing homepage ranking refresh: %s", exc, exc_info=True)
            db.rollback()
            return False

        finally:
            if lock_acquired:
                try:
                    release_ranking_advisory_lock(db)
                except Exception as rel_exc:
                    logger.warning("Error releasing ranking advisory lock: %s", rel_exc)
            db.close()

    def run_forever(self) -> None:
        """Main daemon loop running periodically until stopped."""
        logger.info(
            "HomepageRankingWorker started (interval=%.1fs).",
            self.interval_seconds,
        )

        # Optional initial run on startup with small jitter
        time.sleep(2.0)
        if not self._stop_event.is_set():
            self.run_once()

        while not self._stop_event.is_set():
            # Wait for interval or stop event in small increments
            for _ in range(int(self.interval_seconds)):
                if self._stop_event.is_set():
                    break
                time.sleep(1.0)

            if not self._stop_event.is_set():
                self.run_once()

        logger.info("HomepageRankingWorker stopped.")
