"""
api/poller.py
─────────────
Logique de vérification de santé en arrière-plan pour les serveurs enregistrés.
"""

import asyncio
import logging
import httpx

logger = logging.getLogger(__name__)

async def poll_server(server_id: int, url: str, store: dict) -> None:
    """
    Effectue une requête HTTP GET vers `{url}/health` et met à jour le statut du serveur dans `store`.
    
    Correspondance des statuts :
    - 200 OK : "UP"
    - Autre code : "DEGRADED"
    - Erreur de connexion / Timeout : "DOWN"
    """
    server = store.get(server_id)
    if not server:
        logger.warning("Le pollueur a tenté de vérifier le serveur avec l'ID %s, mais il n'est pas dans le magasin (store)", server_id)
        return

    # Nettoie l'URL pour s'assurer qu'elle ne se termine pas par un double slash
    clean_url = url.rstrip("/")
    probe_url = f"{clean_url}/health"

    try:
        # Utilisation d'un timeout raisonnable de 3.0s pour éviter de bloquer indéfiniment
        async with httpx.AsyncClient(timeout=3.0) as client:
            response = await client.get(probe_url)
            if response.status_code == 200:
                server.status = "UP"
            else:
                server.status = "DEGRADED"
            logger.info("Serveur '%s' (ID %s) interrogé : HTTP %s -> Statut : %s", 
                        server.name, server.id, response.status_code, server.status)
    except (httpx.ConnectError, httpx.ConnectTimeout, httpx.RequestError) as e:
        server.status = "DOWN"
        logger.info("Serveur '%s' (ID %s) interrogé : Erreur de connexion (%s) -> Statut : %s", 
                    server.name, server.id, type(e).__name__, server.status)
    except Exception as e:
        server.status = "DOWN"
        logger.error("Erreur inattendue lors de l'interrogation du serveur '%s' (ID %s) : %s", server.name, server.id, e)


async def run_poll_loop(store: dict, interval: int = 10) -> None:
    """
    Boucle infinie s'exécutant en tant que tâche en arrière-plan.
    Sonde tous les serveurs dans `store` simultanément toutes les `interval` secondes.
    """
    logger.info("Pollueur de santé en arrière-plan démarré avec un intervalle de %s secondes", interval)
    try:
        while True:
            # list(store.items()) empêche une RuntimeError si la taille du dictionnaire change pendant l'itération
            items = list(store.items())
            if items:
                tasks = [
                    poll_server(server_id, server.base_url(), store)
                    for server_id, server in items
                ]
                await asyncio.gather(*tasks, return_exceptions=True)
            
            await asyncio.sleep(interval)
    except asyncio.CancelledError:
        logger.info("Pollueur de santé en arrière-plan annulé")
        raise
