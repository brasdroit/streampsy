import asyncio
import logging
import os
from datetime import datetime

from .config import get_settings
from .database import SessionLocal
from .models import LiveSession, Transcript, SessionAnalysis, PsychProfile
from .transcriber import transcribe_audio, extract_audio
from .analyzer import analyze_session, update_psych_profile

logger = logging.getLogger("streampsy.pipeline")
settings = get_settings()

RECORDINGS_DIR = os.path.join(os.path.dirname(__file__), "..", "recordings")


async def process_session(session_id: str, account_id: str) -> None:
    """
    Pipeline complet après enregistrement :
    1. Extraction audio de la vidéo
    2. Transcription Whisper (Groq)
    3. Analyse psychologique (Claude)
    4. Mise à jour du profil cumulatif
    """
    logger.info(f"Début pipeline session {session_id}")

    db = SessionLocal()
    try:
        session = db.query(LiveSession).filter(LiveSession.id == session_id).first()
        if not session:
            logger.error(f"Session {session_id} introuvable")
            return

        # Récupérer le profil existant pour le contexte
        profile = db.query(PsychProfile).filter(PsychProfile.account_id == account_id).first()
        existing_profile_dict = None
        if profile and profile.sessions_analyzed > 0:
            existing_profile_dict = {
                "sessions_analyzed": profile.sessions_analyzed,
                "openness": profile.openness,
                "conscientiousness": profile.conscientiousness,
                "extraversion": profile.extraversion,
                "agreeableness": profile.agreeableness,
                "neuroticism": profile.neuroticism,
                "narrative": profile.narrative,
            }
    finally:
        db.close()

    # Chercher la vidéo locale (si pas encore uploadée sur R2)
    local_video = os.path.join(RECORDINGS_DIR, f"{session_id}.mp4")
    transcript_text = None

    if settings.groq_api_key and (os.path.exists(local_video) or _has_video(session_id)):
        try:
            video_path = local_video if os.path.exists(local_video) else None
            if video_path:
                audio_path = await extract_audio(video_path)
                result = await transcribe_audio(audio_path, settings.groq_api_key)
                transcript_text = result["text"]
                language = result.get("language", "fr")
                duration = result.get("duration", 0)

                # Nettoyer l'audio temporaire
                if os.path.exists(audio_path):
                    os.remove(audio_path)

                # Sauvegarder la transcription
                db = SessionLocal()
                try:
                    transcript = Transcript(
                        session_id=session_id,
                        full_text=transcript_text,
                        language=language,
                        duration_seconds=duration,
                    )
                    db.add(transcript)
                    db.commit()
                    logger.info(f"Transcription sauvegardée ({len(transcript_text)} chars)")
                finally:
                    db.close()

        except Exception as e:
            logger.error(f"Erreur transcription session {session_id}: {e}")
            transcript_text = None

    if not transcript_text:
        logger.warning(f"Pas de transcription pour session {session_id} — analyse impossible")
        _mark_done(session_id)
        return

    # Analyse psychologique via Claude
    try:
        analysis_data = await analyze_session(transcript_text, existing_profile_dict)

        db = SessionLocal()
        try:
            analysis = SessionAnalysis(
                session_id=session_id,
                summary=analysis_data.get("summary"),
                topics=analysis_data.get("topics", []),
                emotion_dominant=analysis_data.get("emotion_dominant"),
                emotional_events=analysis_data.get("emotional_events", []),
                ocean_delta=analysis_data.get("ocean_delta", {}),
                key_quotes=analysis_data.get("key_quotes", []),
            )
            db.add(analysis)

            session = db.query(LiveSession).filter(LiveSession.id == session_id).first()
            if session:
                session.status = "done"
                if analysis_data.get("summary"):
                    session.title = analysis_data["summary"][:100]

            db.commit()
            logger.info(f"Analyse sauvegardée pour session {session_id}")
        finally:
            db.close()

        # Mise à jour du profil psychologique cumulatif
        await update_psych_profile(account_id, analysis_data)

    except Exception as e:
        logger.error(f"Erreur analyse session {session_id}: {e}")
        _mark_done(session_id, error=True)


def _mark_done(session_id: str, error: bool = False):
    db = SessionLocal()
    try:
        session = db.query(LiveSession).filter(LiveSession.id == session_id).first()
        if session:
            session.status = "error" if error else "done"
            db.commit()
    finally:
        db.close()


def _has_video(session_id: str) -> bool:
    db = SessionLocal()
    try:
        session = db.query(LiveSession).filter(LiveSession.id == session_id).first()
        return session is not None and session.video_url is not None
    finally:
        db.close()
