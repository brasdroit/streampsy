import asyncio
import httpx
import re
import os
import logging
from typing import Optional
import imageio_ffmpeg

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()

logger = logging.getLogger("streampsy.recorder")

RECORDINGS_DIR = os.path.join(os.path.dirname(__file__), "..", "recordings")
os.makedirs(RECORDINGS_DIR, exist_ok=True)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept-Language": "fr-FR,fr;q=0.9,en;q=0.8",
    "Referer": "https://www.tiktok.com/",
}


async def _get_room_id(username: str, client: httpx.AsyncClient) -> Optional[str]:
    """Récupère le roomId depuis la page profil TikTok."""
    r = await client.get(f"https://www.tiktok.com/@{username}", headers=HEADERS)
    ids = re.findall(r'"roomId":"([0-9]+)"', r.text)
    return ids[0] if ids else None


async def check_is_live(username: str) -> bool:
    """Vérifie si un compte TikTok est en live via l'API webcast officielle."""
    try:
        async with httpx.AsyncClient(timeout=15, follow_redirects=True) as client:
            room_id = await _get_room_id(username, client)
            if not room_id:
                return False
            r = await client.get(
                f"https://webcast.tiktok.com/webcast/room/check_alive/"
                f"?aid=1988&room_ids={room_id}",
                headers=HEADERS,
            )
            data = r.json()
            return any(room.get("alive") for room in data.get("data", []))
    except Exception as e:
        logger.error(f"Erreur vérification live @{username}: {e}")
        return False


async def _get_stream_url(username: str, client: httpx.AsyncClient) -> Optional[str]:
    """Récupère l'URL du flux live TikTok (FLV ou HLS)."""
    room_id = await _get_room_id(username, client)
    if not room_id:
        return None

    r = await client.get(
        f"https://webcast.tiktok.com/webcast/room/info/"
        f"?aid=1988&app_name=tiktok_web&room_id={room_id}",
        headers=HEADERS,
    )
    stream = r.json().get("data", {}).get("stream_url", {})

    # Priorité : HLS > FLV HD > FLV SD
    hls_map = stream.get("hls_pull_url_map", {})
    if hls_map:
        return next(iter(hls_map.values()))

    flv = stream.get("flv_pull_url", {})
    if flv:
        return flv.get("HD1") or flv.get("SD1") or next(iter(flv.values()))

    return None


async def record_live(username: str, session_id: str, stop_event: asyncio.Event) -> Optional[str]:
    """
    Enregistre un live TikTok en audio MP3 via ffmpeg.
    Retourne le chemin du fichier, ou None si échec.
    """
    output_path = os.path.join(RECORDINGS_DIR, f"{session_id}.mp3")

    try:
        async with httpx.AsyncClient(timeout=20, follow_redirects=True) as client:
            stream_url = await _get_stream_url(username, client)
    except Exception as e:
        logger.error(f"Impossible d'obtenir le stream @{username}: {e}")
        return None

    if not stream_url:
        logger.error(f"URL stream introuvable pour @{username}")
        return None

    logger.info(f"Démarrage enregistrement audio @{username} → {output_path}")

    cmd = [
        FFMPEG, "-y",
        "-i", stream_url,
        "-vn",
        "-ar", "16000",
        "-ac", "1",
        "-b:a", "64k",
        "-f", "mp3",
        output_path,
    ]

    try:
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.DEVNULL,
        )

        # Tâche qui attend le stop_event pour tuer ffmpeg si besoin
        async def wait_stop():
            await stop_event.wait()
            if proc.returncode is None:
                proc.terminate()

        stop_task = asyncio.create_task(wait_stop())

        # Attendre que ffmpeg se termine (naturellement ou via stop_event)
        await proc.wait()

        # ffmpeg terminé — annuler la tâche d'attente si elle tourne encore
        stop_task.cancel()
        try:
            await stop_task
        except asyncio.CancelledError:
            pass

        if os.path.exists(output_path) and os.path.getsize(output_path) > 0:
            logger.info(f"Enregistrement terminé @{username}: {output_path}")
            return output_path

        logger.warning(f"Fichier audio vide pour @{username}")
        return None

    except Exception as e:
        logger.error(f"Erreur enregistrement @{username}: {e}")
        return None
