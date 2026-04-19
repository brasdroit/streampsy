from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional
from datetime import datetime

from ..database import get_db
from ..models import PsychProfile, Account

router = APIRouter(prefix="/api/profiles", tags=["profiles"])


class OceanScores(BaseModel):
    openness: float
    conscientiousness: float
    extraversion: float
    agreeableness: float
    neuroticism: float
    confidence: float


class ProfileResponse(BaseModel):
    id: str
    account_id: str
    tiktok_username: str
    display_name: Optional[str]
    updated_at: datetime
    sessions_analyzed: int
    ocean: OceanScores
    communication_style: Optional[str]
    emotional_patterns: Optional[str]
    core_values: list
    triggers: list
    manipulation_patterns: list
    interaction_guide: Optional[str]
    strengths: list
    vulnerabilities: list
    narrative: Optional[str]

    class Config:
        from_attributes = True


@router.get("/{account_id}", response_model=ProfileResponse)
def get_profile(account_id: str, db: Session = Depends(get_db)):
    account = db.query(Account).filter(Account.id == account_id).first()
    if not account:
        raise HTTPException(status_code=404, detail="Compte introuvable")

    p = account.psych_profile
    if not p:
        raise HTTPException(status_code=404, detail="Profil psychologique introuvable")

    return ProfileResponse(
        id=p.id,
        account_id=account.id,
        tiktok_username=account.tiktok_username,
        display_name=account.display_name,
        updated_at=p.updated_at,
        sessions_analyzed=p.sessions_analyzed,
        ocean=OceanScores(
            openness=p.openness,
            conscientiousness=p.conscientiousness,
            extraversion=p.extraversion,
            agreeableness=p.agreeableness,
            neuroticism=p.neuroticism,
            confidence=p.ocean_confidence,
        ),
        communication_style=p.communication_style,
        emotional_patterns=p.emotional_patterns,
        core_values=p.core_values or [],
        triggers=p.triggers or [],
        manipulation_patterns=p.manipulation_patterns or [],
        interaction_guide=p.interaction_guide,
        strengths=p.strengths or [],
        vulnerabilities=p.vulnerabilities or [],
        narrative=p.narrative,
    )
