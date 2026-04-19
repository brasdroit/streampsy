from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional
from datetime import datetime

from ..database import get_db
from ..models import Account, PsychProfile, LiveSession

router = APIRouter(prefix="/api/accounts", tags=["accounts"])


class AccountCreate(BaseModel):
    tiktok_username: str
    display_name: Optional[str] = None


class AccountResponse(BaseModel):
    id: str
    tiktok_username: str
    display_name: Optional[str]
    avatar_url: Optional[str]
    is_monitored: bool
    created_at: datetime
    last_seen_live: Optional[datetime]
    sessions_count: int = 0
    has_profile: bool = False
    is_live_now: bool = False

    class Config:
        from_attributes = True


@router.get("/", response_model=list[AccountResponse])
def list_accounts(db: Session = Depends(get_db)):
    accounts = db.query(Account).all()
    result = []
    for acc in accounts:
        is_live = db.query(LiveSession).filter(
            LiveSession.account_id == acc.id,
            LiveSession.status == "recording"
        ).first() is not None
        data = AccountResponse(
            id=acc.id,
            tiktok_username=acc.tiktok_username,
            display_name=acc.display_name,
            avatar_url=acc.avatar_url,
            is_monitored=acc.is_monitored,
            created_at=acc.created_at,
            last_seen_live=acc.last_seen_live,
            sessions_count=len(acc.sessions),
            has_profile=acc.psych_profile is not None,
            is_live_now=is_live,
        )
        result.append(data)
    return result


@router.post("/", response_model=AccountResponse, status_code=201)
def create_account(payload: AccountCreate, db: Session = Depends(get_db)):
    username = payload.tiktok_username.lstrip("@").lower()
    existing = db.query(Account).filter(Account.tiktok_username == username).first()
    if existing:
        raise HTTPException(status_code=409, detail="Compte déjà en observation")

    account = Account(
        tiktok_username=username,
        display_name=payload.display_name or payload.tiktok_username,
    )
    profile = PsychProfile(account=account)
    db.add(account)
    db.add(profile)
    db.commit()
    db.refresh(account)

    return AccountResponse(
        id=account.id,
        tiktok_username=account.tiktok_username,
        display_name=account.display_name,
        avatar_url=account.avatar_url,
        is_monitored=account.is_monitored,
        created_at=account.created_at,
        last_seen_live=account.last_seen_live,
        sessions_count=0,
        has_profile=True,
    )


@router.patch("/{account_id}/toggle", response_model=AccountResponse)
def toggle_monitoring(account_id: str, db: Session = Depends(get_db)):
    account = db.query(Account).filter(Account.id == account_id).first()
    if not account:
        raise HTTPException(status_code=404, detail="Compte introuvable")
    account.is_monitored = not account.is_monitored
    db.commit()
    db.refresh(account)
    return AccountResponse(
        id=account.id,
        tiktok_username=account.tiktok_username,
        display_name=account.display_name,
        avatar_url=account.avatar_url,
        is_monitored=account.is_monitored,
        created_at=account.created_at,
        last_seen_live=account.last_seen_live,
        sessions_count=len(account.sessions),
        has_profile=account.psych_profile is not None,
    )


@router.delete("/{account_id}", status_code=204)
def delete_account(account_id: str, db: Session = Depends(get_db)):
    account = db.query(Account).filter(Account.id == account_id).first()
    if not account:
        raise HTTPException(status_code=404, detail="Compte introuvable")
    db.delete(account)
    db.commit()
