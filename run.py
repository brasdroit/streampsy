#!/usr/bin/env python3
"""Lanceur local Streampsy — python run.py"""
import os
import sys


def load_env(path=".env"):
    """Charge les variables depuis .env sans dépendance externe."""
    if not os.path.exists(path):
        return False
    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))
    return True


if not load_env():
    print("Fichier .env manquant. Copiez .env.example vers .env et renseignez vos clés API.")
    print("  cp .env.example .env")
    sys.exit(1)

missing = [k for k in ("GROQ_API_KEY",) if not os.getenv(k)]
if missing:
    print(f"Clés manquantes dans .env : {', '.join(missing)}")
    sys.exit(1)

import uvicorn

print("Streampsy démarre sur http://localhost:8000")
uvicorn.run("backend.main:app", host="0.0.0.0", port=8000, reload=False)
