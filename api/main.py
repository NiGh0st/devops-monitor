"""
api/main.py
───────────
Point d'entrée de l'application FastAPI. Configure le cycle de vie (lifespan), les routes,
les flux WebSocket et les dépendances d'authentification.
"""

import asyncio
import logging
from typing import Annotated, Optional
from contextlib import asynccontextmanager

from fastapi import (
    FastAPI,
    Depends,
    HTTPException,
    WebSocket,
    WebSocketDisconnect,
    status,
    BackgroundTasks
)
from pydantic import BaseModel, Field

from api.auth import verify_api_key
from api.metrics import get_system_metrics, get_disk_partitions_metrics
from api.models import Server, ServerIn, ServerOut
from api.poller import poll_server, run_poll_loop

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

# ─── État Partagé ─────────────────────────────────────────────────────────────

# Stockage en mémoire pour les serveurs enregistrés : {server_id: Server}
server_store: dict[int, Server] = {}
next_server_id = 1

# Configuration des alertes (Stretch Goal 3)
class AlertConfig(BaseModel):
    cpu_threshold: float = Field(85.0, ge=0.0, le=100.0)
    memory_threshold: float = Field(90.0, ge=0.0, le=100.0)

alert_config = AlertConfig()

# ─── Cycle de vie (Lifespan) ──────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Gère les événements de démarrage et d'arrêt de l'application.
    Lance la boucle de vérification en arrière-plan au démarrage et l'annule à l'arrêt.
    """
    logger.info("Initialisation de l'API de surveillance DevOps...")
    # Démarrage de la boucle de sondage en arrière-plan
    poll_task = asyncio.create_task(run_poll_loop(server_store, interval=10))
    
    yield
    
    logger.info("Arrêt de l'API de surveillance DevOps...")
    poll_task.cancel()
    try:
        await poll_task
    except asyncio.CancelledError:
        logger.info("Boucle de sondage arrêtée proprement.")

# ─── Configuration de l'App ───────────────────────────────────────────────────

app = FastAPI(
    title="API de surveillance DevOps",
    description="API Backend fournissant les métriques de l'hôte et gérant les serveurs surveillés",
    version="1.0.0",
    lifespan=lifespan
)

# ─── Routes ───────────────────────────────────────────────────────────────────

@app.get("/health", status_code=status.HTTP_200_OK)
async def health_check():
    """
    Sonde de liveness. Retourne 200 OK.
    """
    return {"status": "ok"}


@app.get("/metrics")
async def get_metrics():
    """
    Point de terminaison public. Retourne une capture des métriques système.
    """
    return get_system_metrics()


@app.get("/metrics/disk")
async def get_disk_metrics():
    """
    Point de terminaison public. Retourne le détail de l'utilisation par partition (Stretch Goal 1).
    """
    return get_disk_partitions_metrics()


@app.post("/alerts/config", status_code=status.HTTP_200_OK)
async def configure_alerts(config: AlertConfig, _: Annotated[str, Depends(verify_api_key)]):
    """
    Configure les seuils d'alerte CPU et mémoire (Stretch Goal 3). Protégé par clé API.
    """
    global alert_config
    alert_config = config
    logger.info("Seuils d'alerte mis à jour : CPU > %s%%, Mémoire > %s%%", 
                alert_config.cpu_threshold, alert_config.memory_threshold)
    return {"message": "Seuils d'alerte mis à jour avec succès", "config": alert_config}


@app.websocket("/ws/metrics")
async def ws_metrics(websocket: WebSocket):
    """
    Point de terminaison WebSocket diffusant les métriques système chaque seconde.
    Inclut un indicateur d'alerte si les seuils sont dépassés (Stretch Goal 3).
    """
    await websocket.accept()
    logger.info("Client WebSocket connecté à /ws/metrics")
    try:
        while True:
            metrics = get_system_metrics()
            
            # Vérification des seuils d'alerte (Stretch Goal 3)
            cpu_exceeded = metrics["cpu_percent"] > alert_config.cpu_threshold
            mem_exceeded = metrics["memory_percent"] > alert_config.memory_threshold
            alert_active = cpu_exceeded or mem_exceeded
            
            payload = {
                **metrics,
                "alert": alert_active,
                "alert_details": {
                    "cpu_exceeded": cpu_exceeded,
                    "memory_exceeded": mem_exceeded
                }
            }
            
            await websocket.send_json(payload)
            await asyncio.sleep(1)
    except WebSocketDisconnect:
        logger.info("Client WebSocket déconnecté de /ws/metrics")
    except Exception as e:
        logger.error("Erreur dans la connexion WebSocket /ws/metrics : %s", e)


@app.post("/servers", response_model=ServerOut, status_code=status.HTTP_201_CREATED)
async def register_server(
    server_in: ServerIn, 
    _: Annotated[str, Depends(verify_api_key)]
):
    """
    Point de terminaison protégé. Enregistre un nouveau serveur à surveiller.
    Le statut initial est 'unknown'.
    """
    global next_server_id
    server = Server(
        id=next_server_id,
        name=server_in.name,
        host=server_in.host,
        port=server_in.port,
        status="unknown"
    )
    server_store[next_server_id] = server
    logger.info("Serveur enregistré : %s (ID %s)", server.name, server.id)
    next_server_id += 1
    return server


@app.get("/servers", response_model=list[ServerOut])
async def list_servers(status: Optional[str] = None):
    """
    Point de terminaison public. Liste tous les serveurs, optionnellement filtrés par statut.
    """
    servers = list(server_store.values())
    if status:
        target_status = status.upper()
        servers = [s for s in servers if s.status.upper() == target_status]
    return servers


@app.get("/servers/{server_id}", response_model=ServerOut)
async def get_server(server_id: int):
    """
    Point de terminaison public. Récupère un seul serveur par son identifiant (ID).
    Renvoie 404 si le serveur n'est pas trouvé.
    """
    server = server_store.get(server_id)
    if not server:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Serveur avec l'identifiant {server_id} non trouvé"
        )
    return server


@app.delete("/servers/{server_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_server(server_id: int, _: Annotated[str, Depends(verify_api_key)]):
    """
    Point de terminaison protégé. Supprime un serveur du stockage de surveillance.
    Renvoie 404 si le serveur n'existe pas.
    """
    if server_id not in server_store:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Serveur avec l'identifiant {server_id} non trouvé"
        )
    removed = server_store.pop(server_id)
    logger.info("Serveur supprimé : %s (ID %s)", removed.name, removed.id)
    return


@app.post("/servers/{server_id}/check")
async def trigger_immediate_check(
    server_id: int, 
    background_tasks: BackgroundTasks
):
    """
    Point de terminaison public. Déclenche une vérification de santé immédiate en arrière-plan pour un serveur.
    """
    server = server_store.get(server_id)
    if not server:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Serveur avec l'identifiant {server_id} non trouvé"
        )
    
    # Exécution de la vérification en arrière-plan sans bloquer la réponse de la requête
    background_tasks.add_task(poll_server, server_id, server.base_url(), server_store)
    logger.info("Vérification immédiate en arrière-plan déclenchée pour le serveur ID %s", server_id)
    return {"message": f"Vérification de santé déclenchée pour le serveur '{server.name}'"}
