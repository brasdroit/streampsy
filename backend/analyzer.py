import json
import logging
from datetime import datetime

import anthropic

from .config import get_settings
from .database import SessionLocal
from .models import LiveSession, Transcript, SessionAnalysis, PsychProfile, Account

logger = logging.getLogger("streampsy.analyzer")
settings = get_settings()

SYSTEM_PROMPT = """Tu es un psychologue expert en analyse comportementale et profilage psychologique.
Tu analyses des transcriptions de lives TikTok pour construire des profils psychologiques précis et nuancés.

Ton cadre d'analyse repose sur :
- Le modèle Big Five (OCEAN) : Ouverture, Conscienciosité, Extraversion, Agréabilité, Névrosisme
- Les styles de communication et d'attachement
- Les patterns émotionnels et les déclencheurs
- Les mécanismes de défense et de persuasion
- Les valeurs profondes et motivations

Tu es rigoureux, empirique et bienveillant. Tu bases tes analyses uniquement sur ce qui est observable dans le texte.
Tu exprimes les scores OCEAN entre 0.0 et 1.0, et tu notes ta confiance dans chaque observation.
Réponds toujours en JSON valide, sans commentaire autour."""


def _get_client() -> anthropic.Anthropic:
    return anthropic.Anthropic(api_key=settings.anthropic_api_key)


async def analyze_session(transcript_text: str, existing_profile: dict | None = None) -> dict:
    """
    Analyse une transcription de live et retourne un dict avec :
    - summary, topics, emotion_dominant, emotional_events, key_quotes, ocean_delta
    """
    client = _get_client()

    profile_context = ""
    if existing_profile and existing_profile.get("sessions_analyzed", 0) > 0:
        profile_context = f"""
Profil psychologique existant (construit sur {existing_profile['sessions_analyzed']} live(s) précédents) :
{json.dumps(existing_profile, ensure_ascii=False, indent=2)}

Prends en compte ce profil pour affiner ton analyse. Indique si tes observations confirment, contredisent ou nuancent le profil existant.
"""

    user_prompt = f"""Analyse cette transcription d'un live TikTok et retourne un JSON avec la structure suivante :

{{
  "summary": "Résumé du live en 2-3 phrases",
  "topics": ["sujet1", "sujet2", ...],
  "emotion_dominant": "émotion principale observée",
  "emotional_events": [
    {{"moment": "description courte", "emotion": "émotion", "intensite": 0.0-1.0}}
  ],
  "key_quotes": ["citation révélatrice 1", "citation révélatrice 2"],
  "ocean_delta": {{
    "openness": -0.1 à +0.1,
    "conscientiousness": -0.1 à +0.1,
    "extraversion": -0.1 à +0.1,
    "agreeableness": -0.1 à +0.1,
    "neuroticism": -0.1 à +0.1
  }},
  "observations": "Notes supplémentaires sur la psychologie de la personne dans ce live"
}}

{profile_context}

TRANSCRIPTION :
{transcript_text[:50000]}"""

    with client.messages.stream(
        model="claude-opus-4-7",
        max_tokens=4096,
        thinking={"type": "adaptive"},
        system=[{
            "type": "text",
            "text": SYSTEM_PROMPT,
            "cache_control": {"type": "ephemeral"},
        }],
        messages=[{"role": "user", "content": user_prompt}],
    ) as stream:
        response = stream.get_final_message()

    text = next((b.text for b in response.content if b.type == "text"), "{}")
    # Nettoyer les balises markdown éventuelles
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1].rsplit("```", 1)[0].strip()

    return json.loads(text)


async def update_psych_profile(account_id: str, session_analysis: dict) -> None:
    """
    Met à jour le profil psychologique cumulatif d'un compte après un nouveau live.
    """
    client = _get_client()
    db = SessionLocal()

    try:
        account = db.query(Account).filter(Account.id == account_id).first()
        profile = db.query(PsychProfile).filter(PsychProfile.account_id == account_id).first()
        if not profile:
            profile = PsychProfile(account_id=account_id)
            db.add(profile)

        # Récupérer toutes les analyses précédentes pour construire l'historique
        sessions = (
            db.query(LiveSession)
            .filter(LiveSession.account_id == account_id, LiveSession.status == "done")
            .order_by(LiveSession.started_at.desc())
            .limit(20)
            .all()
        )

        history_summaries = []
        for s in sessions:
            if s.analysis:
                history_summaries.append({
                    "date": s.started_at.isoformat(),
                    "summary": s.analysis.summary,
                    "emotion": s.analysis.emotion_dominant,
                    "topics": s.analysis.topics,
                    "ocean_delta": s.analysis.ocean_delta,
                })

        current_profile = {
            "sessions_analyzed": profile.sessions_analyzed,
            "openness": profile.openness,
            "conscientiousness": profile.conscientiousness,
            "extraversion": profile.extraversion,
            "agreeableness": profile.agreeableness,
            "neuroticism": profile.neuroticism,
            "communication_style": profile.communication_style,
            "emotional_patterns": profile.emotional_patterns,
            "core_values": profile.core_values or [],
            "triggers": profile.triggers or [],
            "manipulation_patterns": profile.manipulation_patterns or [],
            "strengths": profile.strengths or [],
            "vulnerabilities": profile.vulnerabilities or [],
        }

        user_prompt = f"""Sur la base de toutes les données disponibles, génère un profil psychologique complet et mis à jour.

PROFIL ACTUEL ({profile.sessions_analyzed} lives analysés) :
{json.dumps(current_profile, ensure_ascii=False, indent=2)}

ANALYSE DU DERNIER LIVE :
{json.dumps(session_analysis, ensure_ascii=False, indent=2)}

HISTORIQUE DES {len(history_summaries)} DERNIERS LIVES :
{json.dumps(history_summaries, ensure_ascii=False, indent=2)}

Retourne un JSON avec la structure suivante pour le PROFIL MIS À JOUR :
{{
  "openness": 0.0-1.0,
  "conscientiousness": 0.0-1.0,
  "extraversion": 0.0-1.0,
  "agreeableness": 0.0-1.0,
  "neuroticism": 0.0-1.0,
  "ocean_confidence": 0.0-1.0,
  "communication_style": "Description détaillée du style de communication",
  "emotional_patterns": "Description des patterns émotionnels récurrents",
  "core_values": ["valeur1", "valeur2", "valeur3"],
  "triggers": [
    {{"trigger": "ce qui déclenche", "reaction": "réaction observée", "intensite": 0.0-1.0}}
  ],
  "manipulation_patterns": ["pattern1", "pattern2"],
  "interaction_guide": "Guide détaillé : comment lui parler, quoi éviter, comment l'influencer positivement, ses boutons émotionnels",
  "strengths": ["force1", "force2"],
  "vulnerabilities": ["vulnérabilité1", "vulnérabilité2"],
  "narrative": "Synthèse psychologique narrative de 3-5 phrases : qui est cette personne, ce qui la motive, comment elle fonctionne"
}}"""

        with client.messages.stream(
            model="claude-opus-4-7",
            max_tokens=4096,
            thinking={"type": "adaptive"},
            system=[{
                "type": "text",
                "text": SYSTEM_PROMPT,
                "cache_control": {"type": "ephemeral"},
            }],
            messages=[{"role": "user", "content": user_prompt}],
        ) as stream:
            response = stream.get_final_message()

        text = next((b.text for b in response.content if b.type == "text"), "{}")
        text = text.strip()
        if text.startswith("```"):
            text = text.split("\n", 1)[1].rsplit("```", 1)[0].strip()

        updated = json.loads(text)

        # Appliquer les mises à jour au profil
        profile.openness = float(updated.get("openness", profile.openness))
        profile.conscientiousness = float(updated.get("conscientiousness", profile.conscientiousness))
        profile.extraversion = float(updated.get("extraversion", profile.extraversion))
        profile.agreeableness = float(updated.get("agreeableness", profile.agreeableness))
        profile.neuroticism = float(updated.get("neuroticism", profile.neuroticism))
        profile.ocean_confidence = float(updated.get("ocean_confidence", profile.ocean_confidence))
        profile.communication_style = updated.get("communication_style", profile.communication_style)
        profile.emotional_patterns = updated.get("emotional_patterns", profile.emotional_patterns)
        profile.core_values = updated.get("core_values", profile.core_values)
        profile.triggers = updated.get("triggers", profile.triggers)
        profile.manipulation_patterns = updated.get("manipulation_patterns", profile.manipulation_patterns)
        profile.interaction_guide = updated.get("interaction_guide", profile.interaction_guide)
        profile.strengths = updated.get("strengths", profile.strengths)
        profile.vulnerabilities = updated.get("vulnerabilities", profile.vulnerabilities)
        profile.narrative = updated.get("narrative", profile.narrative)
        profile.sessions_analyzed = profile.sessions_analyzed + 1
        profile.updated_at = datetime.utcnow()

        db.commit()
        logger.info(f"Profil mis à jour pour compte {account_id} ({profile.sessions_analyzed} lives)")

    except Exception as e:
        logger.error(f"Erreur mise à jour profil {account_id}: {e}")
        db.rollback()
        raise
    finally:
        db.close()
