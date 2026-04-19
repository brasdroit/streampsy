# Streampsy

Surveille des comptes TikTok, enregistre leurs lives en audio, et construit des profils psychologiques (Big Five / OCEAN) grâce à l'IA.

## Prérequis

- Python 3.12+
- ffmpeg installé (`brew install ffmpeg` sur Mac, `apt install ffmpeg` sur Linux)
- Une clé API [Anthropic](https://console.anthropic.com/) (Claude)
- Une clé API [Groq](https://console.groq.com/) (transcription Whisper, gratuit)

## Installation

```bash
# 1. Cloner le dépôt
git clone https://github.com/brasdroit/streampsy
cd streampsy

# 2. Créer l'environnement Python
python3 -m venv .venv
source .venv/bin/activate   # Windows : .venv\Scripts\activate

# 3. Installer les dépendances
pip install -r requirements.txt

# 4. Configurer les clés API
cp .env.example .env
# Ouvrir .env et renseigner ANTHROPIC_API_KEY et GROQ_API_KEY
```

## Démarrage

```bash
python run.py
```

Ouvrir http://localhost:8000 dans le navigateur.

## Utilisation

1. **Ajouter un compte** — cliquer sur "+ Ajouter un compte" et entrer le nom d'utilisateur TikTok (sans @)
2. **Surveiller** — le daemon vérifie toutes les 60 secondes si le compte est en live et enregistre automatiquement l'audio
3. **Analyser** — une fois le live terminé, aller sur le profil du compte et cliquer sur "✦ Analyser ce live"
4. **Profil** — après l'analyse, le profil psychologique OCEAN se met à jour avec les nouvelles observations

## Coûts

- **Enregistrement** : gratuit (yt-dlp + stockage local)
- **Transcription** : ~0,07 € / heure de live (Groq Whisper)
- **Analyse Claude** : ~0,23 € / live de 2 heures (Claude Opus)
- **Total** : ~0,30 € par live de 2 heures

## Structure

```
backend/
  main.py          — Application FastAPI + démarrage daemon
  monitor.py       — Daemon de surveillance TikTok
  recorder.py      — Enregistrement audio via yt-dlp
  transcriber.py   — Transcription via Groq Whisper
  analyzer.py      — Analyse psychologique via Claude
  pipeline.py      — Orchestration analyse à la demande
  models.py        — Modèles SQLAlchemy
  routers/         — Endpoints API REST
frontend/
  index.html       — Dashboard comptes
  profile.html     — Page profil psychologique
recordings/        — Fichiers audio locaux (créé automatiquement)
```
