"""
tests/test_metrics.py
──────────────────────
Tests unitaires pour les fonctions d'extraction de métriques système.
"""

from api.metrics import get_system_metrics, get_disk_partitions_metrics

def test_get_system_metrics():
    """
    Vérifie que le dictionnaire de métriques contient les champs nécessaires,
    et que les pourcentages sont des flottants valides compris entre 0 et 100.
    """
    metrics = get_system_metrics()
    
    # Vérification de la présence des clés requises
    assert "cpu_percent" in metrics
    assert "memory_percent" in metrics
    assert "disk_percent" in metrics
    assert "memory_used_gb" in metrics
    assert "memory_total_gb" in metrics
    assert "net_bytes_sent" in metrics
    assert "net_bytes_recv" in metrics
    
    # Vérification du CPU
    assert isinstance(metrics["cpu_percent"], (int, float))
    assert 0.0 <= metrics["cpu_percent"] <= 100.0
    
    # Vérification de la Mémoire
    assert isinstance(metrics["memory_percent"], (int, float))
    assert 0.0 <= metrics["memory_percent"] <= 100.0
    assert metrics["memory_used_gb"] >= 0.0
    assert metrics["memory_total_gb"] > 0.0
    assert metrics["memory_used_gb"] <= metrics["memory_total_gb"]
    
    # Vérification du Disque
    assert isinstance(metrics["disk_percent"], (int, float))
    assert 0.0 <= metrics["disk_percent"] <= 100.0


def test_get_disk_partitions_metrics():
    """
    Vérifie que la fonction renvoie une liste de dictionnaires avec les clés standard.
    """
    partitions = get_disk_partitions_metrics()
    assert isinstance(partitions, list)
    
    # S'il y a des partitions renvoyées
    for p in partitions:
        assert "device" in p
        assert "mountpoint" in p
        assert "fstype" in p
        assert "total_gb" in p
        assert "used_gb" in p
        assert "percent" in p
        assert 0.0 <= p["percent"] <= 100.0
