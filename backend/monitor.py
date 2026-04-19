import asyncio
import logging
import os
from datetime import datetime

from .config import get_settings
from .database import SessionLocal
from .models import Account, LiveSession
from .recorder import check_is_live, record_live

logger = logging.getLogger("streampsy.monitor")
settings = get_settings()


class MonitorDaemon:
    def __init__(self):
        self.is_running = False
        self._stop = False
        # username → (stop_event, task)
        self._active_recordings: dict[str, tuple[asyncio.Event, asyncio.Task]] = {}

    def stop(self):
        self._stop = True
        for username, (stop_event, _) in self._active_recordings.items():
            stop_event.set()

    async def run(self):
        self.is_running = True
        logger.info("Daemon démarré — vérification toutes les %ds", settings.monitor_interval_seconds)
        while not self._stop:
            try:
                await self._check_all_accounts()
            except Exception as e:
                logger.error(f"Erreur dans le daemon : {e}")
            await asyncio.sleep(settings.monitor_interval_seconds)
        self.is_running = False

    async def _check_all_accounts(self):
        db = SessionLocal()
        try:
            accounts = db.query(Account).filter(Account.is_monitored == True).all()
            usernames = [a.tiktok_username for a in accounts]
        finally:
            db.close()

        tasks = [check_is_live(u) for u in usernames]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        for username, is_live in zip(usernames, results):
            if isinstance(is_live, Exception):
                logger.error(f"Erreur vérification @{username}: {is_live}")
                continue

            currently_recording = username in self._active_recordings
            if is_live and not currently_recording:
                logger.info(f"@{username} est en live — démarrage enregistrement")
                await self._start_recording(username)
            elif not is_live and currently_recording:
                logger.info(f"@{username} a terminé son live — arrêt enregistrement")
                self._stop_recording(username)

    async def _start_recording(self, username: str):
        if len(self._active_recordings) >= settings.max_concurrent_recordings:
            logger.warning("Limite d'enregistrements simultanés atteinte")
            return

        db = SessionLocal()
        try:
            account = db.query(Account).filter(Account.tiktok_username == username).first()
            if not account:
                return

            session = LiveSession(account_id=account.id, status="recording")
            db.add(session)
            account.last_seen_live = datetime.utcnow()
            db.commit()
            db.refresh(session)
            session_id = session.id
        finally:
            db.close()

        stop_event = asyncio.Event()
        task = asyncio.create_task(
            self._recording_pipeline(username, session_id, stop_event)
        )
        self._active_recordings[username] = (stop_event, task)

    def _stop_recording(self, username: str):
        if username in self._active_recordings:
            stop_event, _ = self._active_recordings[username]
            stop_event.set()

    async def _recording_pipeline(self, username: str, session_id: str, stop_event: asyncio.Event):
        try:
            audio_path = await record_live(username, session_id, stop_event)

            db = SessionLocal()
            try:
                session = db.query(LiveSession).filter(LiveSession.id == session_id).first()
                if not session:
                    return

                session.ended_at = datetime.utcnow()
                if session.started_at:
                    delta = (session.ended_at - session.started_at).total_seconds()
                    session.duration_seconds = int(delta)

                if audio_path and os.path.exists(audio_path):
                    session.audio_path = audio_path
                    session.status = "recorded"
                    logger.info(f"Audio sauvegardé @{username} : {audio_path}")
                else:
                    session.status = "error"
                    logger.warning(f"Pas d'audio pour @{username} session {session_id}")

                db.commit()
            finally:
                db.close()

        except Exception as e:
            logger.error(f"Erreur pipeline @{username} session {session_id}: {e}")
        finally:
            self._active_recordings.pop(username, None)
