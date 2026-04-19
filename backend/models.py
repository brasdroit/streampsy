from sqlalchemy import (
    Column, String, Integer, Float, Boolean, DateTime, Text, JSON, ForeignKey
)
from sqlalchemy.orm import relationship
from sqlalchemy.ext.declarative import declarative_base
from datetime import datetime
import uuid

Base = declarative_base()


def gen_uuid():
    return str(uuid.uuid4())


class Account(Base):
    __tablename__ = "accounts"

    id = Column(String, primary_key=True, default=gen_uuid)
    tiktok_username = Column(String, unique=True, nullable=False, index=True)
    display_name = Column(String)
    avatar_url = Column(String)
    is_monitored = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    last_seen_live = Column(DateTime, nullable=True)

    sessions = relationship("LiveSession", back_populates="account", cascade="all, delete-orphan")
    psych_profile = relationship("PsychProfile", back_populates="account", uselist=False, cascade="all, delete-orphan")


class LiveSession(Base):
    __tablename__ = "live_sessions"

    id = Column(String, primary_key=True, default=gen_uuid)
    account_id = Column(String, ForeignKey("accounts.id"), nullable=False)
    started_at = Column(DateTime, default=datetime.utcnow)
    ended_at = Column(DateTime, nullable=True)
    duration_seconds = Column(Integer, nullable=True)
    video_url = Column(String, nullable=True)      # Cloudflare R2 URL
    video_key = Column(String, nullable=True)      # R2 object key
    status = Column(String, default="recording")   # recording | processing | done | error
    viewer_count_peak = Column(Integer, nullable=True)
    title = Column(String, nullable=True)

    account = relationship("Account", back_populates="sessions")
    transcript = relationship("Transcript", back_populates="session", uselist=False, cascade="all, delete-orphan")
    analysis = relationship("SessionAnalysis", back_populates="session", uselist=False, cascade="all, delete-orphan")


class Transcript(Base):
    __tablename__ = "transcripts"

    id = Column(String, primary_key=True, default=gen_uuid)
    session_id = Column(String, ForeignKey("live_sessions.id"), nullable=False, unique=True)
    full_text = Column(Text, nullable=True)
    language = Column(String, nullable=True)
    duration_seconds = Column(Float, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    session = relationship("LiveSession", back_populates="transcript")


class SessionAnalysis(Base):
    __tablename__ = "session_analyses"

    id = Column(String, primary_key=True, default=gen_uuid)
    session_id = Column(String, ForeignKey("live_sessions.id"), nullable=False, unique=True)
    summary = Column(Text, nullable=True)
    topics = Column(JSON, default=list)           # ["finance", "famille", ...]
    emotion_dominant = Column(String, nullable=True)
    emotional_events = Column(JSON, default=list) # [{timestamp, event, emotion}]
    ocean_delta = Column(JSON, default=dict)      # {O: +0.1, C: -0.05, ...}
    key_quotes = Column(JSON, default=list)       # phrases révélatrices
    created_at = Column(DateTime, default=datetime.utcnow)

    session = relationship("LiveSession", back_populates="analysis")


class PsychProfile(Base):
    """Profil psychologique cumulatif — s'enrichit à chaque live."""
    __tablename__ = "psych_profiles"

    id = Column(String, primary_key=True, default=gen_uuid)
    account_id = Column(String, ForeignKey("accounts.id"), nullable=False, unique=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    sessions_analyzed = Column(Integer, default=0)

    # Big Five (OCEAN) — scores de 0.0 à 1.0
    openness = Column(Float, default=0.5)
    conscientiousness = Column(Float, default=0.5)
    extraversion = Column(Float, default=0.5)
    agreeableness = Column(Float, default=0.5)
    neuroticism = Column(Float, default=0.5)

    # Confiance dans les scores (augmente avec le nombre de sessions)
    ocean_confidence = Column(Float, default=0.0)

    # Analyse qualitative enrichie
    communication_style = Column(Text, nullable=True)   # ex: "Direct, émotionnel, tendance à couper la parole"
    emotional_patterns = Column(Text, nullable=True)     # ex: "S'emballe sur les sujets d'argent, se referme sur la famille"
    core_values = Column(JSON, default=list)             # ["authenticité", "liberté", "reconnaissance"]
    triggers = Column(JSON, default=list)                # [{"trigger": "critique", "reaction": "défensif"}]
    manipulation_patterns = Column(JSON, default=list)   # patterns de persuasion observés
    interaction_guide = Column(Text, nullable=True)      # conseils personnalisés pour interagir
    strengths = Column(JSON, default=list)
    vulnerabilities = Column(JSON, default=list)
    narrative = Column(Text, nullable=True)              # résumé psy synthétique en prose

    account = relationship("Account", back_populates="psych_profile")
