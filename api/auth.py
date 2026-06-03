"""
api/auth.py
───────────
Dépendance d'authentification par clé API pour FastAPI.
"""

import os
from fastapi import HTTPException, Security, status
from fastapi.security import APIKeyHeader

# Charge la clé API attendue depuis l'environnement ou utilise une clé par défaut pour le développement local
EXPECTED_API_KEY = os.getenv("API_KEY", "devops-secret-key-123")

# L'option auto_error=False nous permet de lever nos propres exceptions avec des messages personnalisés
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)

async def verify_api_key(key: str = Security(api_key_header)) -> str:
    """
    Dépendance FastAPI pour vérifier l'en-tête X-API-Key.
    Lève une HTTP 403 si la clé est manquante ou invalide.
    """
    if not key:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="En-tête X-API-Key manquant",
        )
    if key != EXPECTED_API_KEY:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Clé API invalide",
        )
    return key
