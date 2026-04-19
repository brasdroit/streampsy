import httpx
import os
import logging
import subprocess
import tempfile

logger = logging.getLogger("streampsy.transcriber")


async def extract_audio(video_path: str) -> str:
    """Extrait l'audio d'une vidéo MP4 en MP3 via ffmpeg."""
    audio_path = video_path.replace(".mp4", ".mp3")
    cmd = [
        "ffmpeg", "-y", "-i", video_path,
        "-vn", "-ar", "16000", "-ac", "1", "-b:a", "64k",
        audio_path,
    ]
    proc = await asyncio.create_subprocess_exec(
        *cmd,
        stdout=asyncio.subprocess.DEVNULL,
        stderr=asyncio.subprocess.DEVNULL,
    )
    await proc.wait()
    if not os.path.exists(audio_path):
        raise RuntimeError(f"Extraction audio échouée pour {video_path}")
    return audio_path


async def transcribe_audio(audio_path: str, groq_api_key: str) -> dict:
    """
    Transcrit un fichier audio via l'API Groq Whisper.
    Retourne {"text": str, "language": str, "duration": float}
    """
    logger.info(f"Transcription : {audio_path}")
    url = "https://api.groq.com/openai/v1/audio/transcriptions"

    file_size = os.path.getsize(audio_path)
    # Groq limite à 25MB — découper si nécessaire
    if file_size > 24 * 1024 * 1024:
        return await _transcribe_chunked(audio_path, groq_api_key)

    async with httpx.AsyncClient(timeout=120) as client:
        with open(audio_path, "rb") as f:
            response = await client.post(
                url,
                headers={"Authorization": f"Bearer {groq_api_key}"},
                files={"file": (os.path.basename(audio_path), f, "audio/mpeg")},
                data={
                    "model": "whisper-large-v3-turbo",
                    "response_format": "verbose_json",
                },
            )
        response.raise_for_status()
        data = response.json()

    return {
        "text": data.get("text", ""),
        "language": data.get("language", "fr"),
        "duration": data.get("duration", 0),
    }


async def _transcribe_chunked(audio_path: str, groq_api_key: str) -> dict:
    """Découpe un fichier audio trop grand et transcrit par morceaux."""
    import asyncio

    chunk_dir = tempfile.mkdtemp()
    chunk_pattern = os.path.join(chunk_dir, "chunk_%03d.mp3")

    cmd = [
        "ffmpeg", "-y", "-i", audio_path,
        "-f", "segment", "-segment_time", "600",  # morceaux de 10 min
        "-c", "copy", chunk_pattern,
    ]
    proc = await asyncio.create_subprocess_exec(*cmd,
        stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL)
    await proc.wait()

    chunks = sorted([
        os.path.join(chunk_dir, f)
        for f in os.listdir(chunk_dir)
        if f.endswith(".mp3")
    ])

    texts = []
    total_duration = 0.0
    language = "fr"

    for chunk in chunks:
        result = await transcribe_audio(chunk, groq_api_key)
        texts.append(result["text"])
        total_duration += result.get("duration", 0)
        language = result.get("language", language)
        os.remove(chunk)

    os.rmdir(chunk_dir)
    return {"text": " ".join(texts), "language": language, "duration": total_duration}


import asyncio  # noqa: E402 — import tardif pour éviter les imports circulaires
