"""
api/models.py
─────────────
Modèles de données et schémas Pydantic pour l'API DevOps Monitor.
"""

from dataclasses import dataclass
from pydantic import BaseModel, Field, ConfigDict

@dataclass
class Server:
    """
    Dataclass en mémoire représentant un serveur surveillé.
    """
    id: int
    name: str
    host: str
    port: int
    status: str = "unknown"

    def base_url(self) -> str:
        """
        Retourne l'URL de base du serveur surveillé.
        """
        return f"http://{self.host}:{self.port}"


class ServerIn(BaseModel):
    """
    Schéma Pydantic pour la création d'un nouveau serveur.
    Valide que le nom n'est pas vide et que le port est compris dans les plages TCP standard.
    """
    name: str = Field(..., min_length=1, description="Nom lisible du serveur")
    host: str = Field(..., min_length=1, description="Adresse IP ou nom de domaine")
    port: int = Field(..., ge=1, le=65535, description="Numéro de port TCP")


class ServerOut(BaseModel):
    """
    Schéma Pydantic renvoyé dans les réponses, contenant les champs attribués automatiquement.
    """
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    host: str
    port: int
    status: str
