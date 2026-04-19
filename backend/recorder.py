import asyncio
import subprocess
import os
import tempfile
import logging
from datetime import datetime

logger = logging.getLogger("streampsy.recorder")

RECORDINGS_DIR = os.path.join(os.path.dirname(__file__), "..", "recordings")
os.makedirs(RECORDINGS_DIR, exist_ok=True)


async def record_live(username: str, session_id: str, stop_event: asyncio.Event) -> str | None:
    """
    Enregistre un live TikTok avec yt-dlp.
    Retourne le chemin du fichier vidéo, ou None si échec.
    Stoppe quand stop_event est set ou quand le live se termine.
    """
    url = f"https://www.tiktok.com/@{username}/live"
    output_path = os.path.join(RECORDINGS_DIR, f"{session_id}.mp4")

    cmd = [
        "yt-dlp",
        "--no-warnings",
        "--quiet",
        "-f", "best[ext=mp4]/best",
        "-o", output_path,
        "--live-from-start",
        url,
    ]

    logger.info(f"Démarrage enregistrement @{username} → {output_path}")

    try:
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )

        # Attendre soit la fin du process soit le stop_event
        async def wait_stop():
            await stop_event.wait()
            if proc.returncode is None:
                proc.terminate()

        await asyncio.gather(proc.wait(), wait_stop())

        if os.path.exists(output_path) and os.path.getsize(output_path) > 0:
            logger.info(f"Enregistrement terminé @{username} : {output_path}")
            return output_path
        else:
            logger.warning(f"Fichier vide ou absent pour @{username}")
            return None

    except Exception as e:
        logger.error(f"Erreur enregistrement @{username}: {e}")
        return None


async def check_is_live(username: str) -> bool:
    """Vérifie si un compte TikTok est actuellement en live via yt-dlp."""
    url = f"https://www.tiktok.com/@{username}/live"
    try:
        proc = await asyncio.create_subprocess_exec(
            "yt-dlp",
            "--no-warnings",
            "--quiet",
            "--simulate",
            "--no-playlist",
            url,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=15)
        # yt-dlp retourne 0 si le live est disponible
        return proc.returncode == 0
    except asyncio.TimeoutError:
        logger.warning(f"Timeout vérification live @{username}")
        return False
    except Exception as e:
        logger.error(f"Erreur vérification live @{username}: {e}")
        return False
