"""
tests/test_routes.py
────────────────────
Tests d'intégration pour tous les points de terminaison FastAPI en utilisant TestClient.
"""

import pytest
from fastapi.testclient import TestClient

from api.main import app, server_store

# Initialisation du client de test
client = TestClient(app)

@pytest.fixture(autouse=True)
def clean_store():
    """
    Vide le magasin (store) des serveurs avant chaque test pour garantir l'isolation.
    """
    server_store.clear()
    yield
    server_store.clear()


def test_health_endpoint():
    """
    GET /health doit renvoyer 200 OK et status='ok'.
    """
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_metrics_endpoint():
    """
    GET /metrics doit renvoyer 200 OK et inclure cpu_percent.
    """
    response = client.get("/metrics")
    assert response.status_code == 200
    data = response.json()
    assert "cpu_percent" in data
    assert "memory_percent" in data
    assert "disk_percent" in data


def test_disk_metrics_endpoint():
    """
    GET /metrics/disk doit renvoyer 200 OK et une liste d'utilisations des partitions.
    """
    response = client.get("/metrics/disk")
    assert response.status_code == 200
    assert isinstance(response.json(), list)


def test_post_server_unauthorized():
    """
    POST /servers sans clé API (ou avec une mauvaise clé) doit renvoyer 403 Forbidden.
    """
    payload = {"name": "test-server", "host": "127.0.0.1", "port": 8000}
    
    # Clé manquante
    response = client.post("/servers", json=payload)
    assert response.status_code == 403
    assert "X-API-Key" in response.json().get("detail", "")
    
    # Clé invalide
    response = client.post("/servers", json=payload, headers={"X-API-Key": "wrong-key"})
    assert response.status_code == 403
    assert "Clé API invalide" in response.json().get("detail", "")


def test_server_crud_flow():
    """
    Teste le flux CRUD : enregistrement, listage, récupération et suppression d'un serveur.
    """
    headers = {"X-API-Key": "devops-secret-key-123"}
    payload = {"name": "production-db", "host": "10.0.0.5", "port": 5432}
    
    # 1. Création d'un serveur (POST /servers)
    resp_post = client.post("/servers", json=payload, headers=headers)
    assert resp_post.status_code == 201
    
    created = resp_post.json()
    server_id = created["id"]
    assert created["name"] == "production-db"
    assert created["host"] == "10.0.0.5"
    assert created["port"] == 5432
    assert created["status"] == "unknown"
    
    # 2. Récupération du serveur enregistré (GET /servers/{id})
    resp_get_one = client.get(f"/servers/{server_id}")
    assert resp_get_one.status_code == 200
    assert resp_get_one.json()["name"] == "production-db"
    
    # 3. Liste de tous les serveurs (GET /servers)
    resp_list = client.get("/servers")
    assert resp_list.status_code == 200
    servers = resp_list.json()
    assert len(servers) == 1
    assert servers[0]["id"] == server_id
    
    # 4. Déclenchement d'une vérification immédiate (POST /servers/{id}/check)
    resp_check = client.post(f"/servers/{server_id}/check")
    assert resp_check.status_code == 200
    assert "déclenchée" in resp_check.json()["message"]
    
    # 5. Suppression du serveur (DELETE /servers/{id})
    resp_del_unauth = client.delete(f"/servers/{server_id}")
    assert resp_del_unauth.status_code == 403 # Authentification manquante
    
    resp_del = client.delete(f"/servers/{server_id}", headers=headers)
    assert resp_del.status_code == 204
    
    # 6. Vérification de la suppression
    resp_get_missing = client.get(f"/servers/{server_id}")
    assert resp_get_missing.status_code == 404


def test_get_nonexistent_server():
    """
    GET /servers/{id} avec un ID inexistant doit renvoyer 404 Not Found.
    """
    response = client.get("/servers/9999")
    assert response.status_code == 404
    assert "non trouvé" in response.json().get("detail", "").lower()


def test_alert_config_endpoint():
    """
    POST /alerts/config met à jour les seuils lorsqu'il est authentifié.
    """
    headers = {"X-API-Key": "devops-secret-key-123"}
    payload = {"cpu_threshold": 75.0, "memory_threshold": 80.0}
    
    # Non authentifié
    resp_unauth = client.post("/alerts/config", json=payload)
    assert resp_unauth.status_code == 403
    
    # Authentifié
    resp_auth = client.post("/alerts/config", json=payload, headers=headers)
    assert resp_auth.status_code == 200
    assert resp_auth.json()["config"]["cpu_threshold"] == 75.0
    assert resp_auth.json()["config"]["memory_threshold"] == 80.0
