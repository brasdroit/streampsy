import asyncio
import httpx
import os
import logging
import tempfile
import imageio_ffmpeg

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
logger = logging.getLogger("streampsy.transcriber")


async def transcribe_audio(audio_path: str, groq_api_key: str) -> dict:
    """
    Transcrit un fichier audio via l'API Groq Whisper.
    Retourne {"text": str, "language": str, "duration": float}
    """
    logger.info(f"Transcription : {audio_path}")
    url = "https://api.groq.com/openai/v1/audio/transcriptions"

    file_size = os.path.getsize(audio_path)
    if file_size > 24 * 1024 * 1024:
        return await _transcribe_chunked(audio_path, groq_api_key)

    async with httpx.AsyncClient(timeout=120) as client:
        with open(audio_path, "rb") as f:
            response = await client.post(
                url,
                headers={"Authorization": f"Bearer {groq_api_key}"},
                files={"file": (os.path.basename(audio_path), f, "audio/mpeg")},
                data={"model": "whisper-large-v3-turbo", "response_format": "verbose_json"},
            )
        response.raise_for_status()
        data = response.json()

    return {
        "text": data.get("text", ""),
        "language": data.get("language", "fr"),
        "duration": data.get("duration", 0),
    }


async def _transcribe_chunked(audio_path: str, groq_api_key: str) -> dict:
    """Découpe un fichier audio trop grand et transcrit par morceaux de 10 min."""
    chunk_dir = tempfile.mkdtemp()
    chunk_pattern = os.path.join(chunk_dir, "chunk_%03d.mp3")

    proc = await asyncio.create_subprocess_exec(
        FFMPEG, "-y", "-i", audio_path,
        "-f", "segment", "-segment_time", "600", "-c", "copy", chunk_pattern,
        stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL,
    )
    await proc.wait()

    chunks = sorted([os.path.join(chunk_dir, f) for f in os.listdir(chunk_dir) if f.endswith(".mp3")])
    texts, total_duration, language = [], 0.0, "fr"

    for chunk in chunks:
        result = await transcribe_audio(chunk, groq_api_key)
        texts.append(result["text"])
        total_duration += result.get("duration", 0)
        language = result.get("language", language)
        os.remove(chunk)

    os.rmdir(chunk_dir)
    return {"text": " ".join(texts), "language": language, "duration": total_duration}
