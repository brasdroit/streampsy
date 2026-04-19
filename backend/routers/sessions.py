from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from fastapi.responses import FileResponse as FastFileResponse
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional
from datetime import datetime
import os

from ..database import get_db
from ..models import LiveSession, Transcript, SessionAnalysis
from ..pipeline import process_session

router = APIRouter(prefix="/api/sessions", tags=["sessions"])


class SessionResponse(BaseModel):
    id: str
    account_id: str
    started_at: datetime
    ended_at: Optional[datetime]
    duration_seconds: Optional[int]
    status: str
    title: Optional[str]
    has_transcript: bool = False
    has_analysis: bool = False
    summary: Optional[str] = None
    topics: list = []
    emotion_dominant: Optional[str] = None

    class Config:
        from_attributes = True


@router.get("/", response_model=list[SessionResponse])
def list_sessions(account_id: Optional[str] = None, db: Session = Depends(get_db)):
    import traceback, logging
    _log = logging.getLogger("streampsy.sessions")
    q = db.query(LiveSession)
    if account_id:
        q = q.filter(LiveSession.account_id == account_id)
    sessions = q.order_by(LiveSession.started_at.desc()).all()
    _log.info(f"list_sessions: {len(sessions)} sessions trouvées")

    result = []
    for s in sessions:
        try:
            result.append(SessionResponse(
                id=s.id,
                account_id=s.account_id,
                started_at=s.started_at,
                ended_at=s.ended_at,
                duration_seconds=s.duration_seconds,
                status=s.status,
                title=s.title,
                has_transcript=s.transcript is not None,
                has_analysis=s.analysis is not None,
                summary=s.analysis.summary if s.analysis else None,
                topics=s.analysis.topics if s.analysis else [],
                emotion_dominant=s.analysis.emotion_dominant if s.analysis else None,
            ))
        except Exception as e:
            _log.error(f"Erreur session {s.id}: {e}\n{traceback.format_exc()}")
    return result


@router.get("/{session_id}", response_model=SessionResponse)
def get_session(session_id: str, db: Session = Depends(get_db)):
    s = db.query(LiveSession).filter(LiveSession.id == session_id).first()
    if not s:
        raise HTTPException(status_code=404, detail="Session introuvable")
    return SessionResponse(
        id=s.id,
        account_id=s.account_id,
        started_at=s.started_at,
        ended_at=s.ended_at,
        duration_seconds=s.duration_seconds,
        status=s.status,
        title=s.title,
        has_transcript=s.transcript is not None,
        has_analysis=s.analysis is not None,
        summary=s.analysis.summary if s.analysis else None,
        topics=s.analysis.topics if s.analysis else [],
        emotion_dominant=s.analysis.emotion_dominant if s.analysis else None,
    )


@router.get("/{session_id}/transcript")
def get_transcript(session_id: str, db: Session = Depends(get_db)):
    t = db.query(Transcript).filter(Transcript.session_id == session_id).first()
    if not t:
        raise HTTPException(status_code=404, detail="Transcription introuvable")
    return {"text": t.full_text, "language": t.language, "duration_seconds": t.duration_seconds}


@router.get("/{session_id}/audio")
def get_audio(session_id: str, db: Session = Depends(get_db)):
    """Sert le fichier audio MP3 du live pour écoute ou téléchargement."""
    session = db.query(LiveSession).filter(LiveSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session introuvable")
    if not session.audio_path or not os.path.exists(session.audio_path):
        raise HTTPException(status_code=404, detail="Fichier audio introuvable")
    filename = f"live_{session_id[:8]}.mp3"
    return FastFileResponse(
        session.audio_path,
        media_type="audio/mpeg",
        filename=filename,
    )


@router.get("/{session_id}/analysis")
def get_analysis(session_id: str, db: Session = Depends(get_db)):
    a = db.query(SessionAnalysis).filter(SessionAnalysis.session_id == session_id).first()
    if not a:
        raise HTTPException(status_code=404, detail="Analyse introuvable")
    return {
        "summary": a.summary,
        "topics": a.topics,
        "emotion_dominant": a.emotion_dominant,
        "emotional_events": a.emotional_events,
        "key_quotes": a.key_quotes,
        "ocean_delta": a.ocean_delta,
    }


@router.post("/{session_id}/analyze")
def trigger_analyze(session_id: str, background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    """Lance l'analyse (transcription + Claude) d'une session enregistrée."""
    session = db.query(LiveSession).filter(LiveSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session introuvable")
    if session.status not in ("recorded", "error"):
        raise HTTPException(status_code=400, detail=f"Session déjà en état '{session.status}'")
    if session.analysis:
        raise HTTPException(status_code=400, detail="Session déjà analysée")

    background_tasks.add_task(process_session, session_id)
    return {"status": "started", "session_id": session_id}
