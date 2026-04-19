from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional
from datetime import datetime

from ..database import get_db
from ..models import LiveSession, Transcript, SessionAnalysis

router = APIRouter(prefix="/api/sessions", tags=["sessions"])


class SessionResponse(BaseModel):
    id: str
    account_id: str
    started_at: datetime
    ended_at: Optional[datetime]
    duration_seconds: Optional[int]
    video_url: Optional[str]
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
    q = db.query(LiveSession)
    if account_id:
        q = q.filter(LiveSession.account_id == account_id)
    sessions = q.order_by(LiveSession.started_at.desc()).all()

    result = []
    for s in sessions:
        result.append(SessionResponse(
            id=s.id,
            account_id=s.account_id,
            started_at=s.started_at,
            ended_at=s.ended_at,
            duration_seconds=s.duration_seconds,
            video_url=s.video_url,
            status=s.status,
            title=s.title,
            has_transcript=s.transcript is not None,
            has_analysis=s.analysis is not None,
            summary=s.analysis.summary if s.analysis else None,
            topics=s.analysis.topics if s.analysis else [],
            emotion_dominant=s.analysis.emotion_dominant if s.analysis else None,
        ))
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
        video_url=s.video_url,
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
