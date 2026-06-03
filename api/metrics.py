"""
api/metrics.py
──────────────
Fournit des fonctions utilitaires pour extraire les métriques de CPU, mémoire, disque et réseau via psutil.
"""

import psutil

def get_system_metrics() -> dict:
    """
    Retourne une capture instantanée des métriques système de la machine.
    Comprend le % CPU, le % Mémoire, la mémoire utilisée/totale en Go, le % Disque et les E/S réseau.
    
    Utilise la version non bloquante psutil.cpu_percent(interval=None) pour éviter de bloquer la boucle d'événements.
    """
    # Utilisation CPU - non bloquant
    cpu_percent = psutil.cpu_percent(interval=None)
    
    # Utilisation Mémoire
    mem = psutil.virtual_memory()
    memory_percent = mem.percent
    # Conversion des octets (bytes) en Go (GB)
    memory_used_gb = mem.used / (1024 ** 3)
    memory_total_gb = mem.total / (1024 ** 3)
    
    # Utilisation Disque (du répertoire racine)
    try:
        disk = psutil.disk_usage('/')
        disk_percent = disk.percent
    except Exception:
        disk_percent = 0.0
        
    # Statistiques réseau (Stretch Goal 2)
    try:
        net_io = psutil.net_io_counters()
        net_bytes_sent = net_io.bytes_sent
        net_bytes_recv = net_io.bytes_recv
    except Exception:
        net_bytes_sent = 0
        net_bytes_recv = 0
        
    return {
        "cpu_percent": cpu_percent,
        "memory_percent": memory_percent,
        "memory_used_gb": memory_used_gb,
        "memory_total_gb": memory_total_gb,
        "disk_percent": disk_percent,
        "net_bytes_sent": net_bytes_sent,
        "net_bytes_recv": net_bytes_recv
    }

def get_disk_partitions_metrics() -> list[dict]:
    """
    Retourne une liste de métriques pour chaque partition de disque (Stretch Goal 1).
    """
    partitions_metrics = []
    try:
        for partition in psutil.disk_partitions(all=False):
            # Ignore les partitions en lecture seule, pseudo-systèmes ou vides
            if not partition.mountpoint or 'loop' in partition.device or partition.fstype == '':
                continue
            try:
                usage = psutil.disk_usage(partition.mountpoint)
                partitions_metrics.append({
                    "device": partition.device,
                    "mountpoint": partition.mountpoint,
                    "fstype": partition.fstype,
                    "opts": partition.opts,
                    "total_gb": usage.total / (1024 ** 3),
                    "used_gb": usage.used / (1024 ** 3),
                    "free_gb": usage.free / (1024 ** 3),
                    "percent": usage.percent
                })
            except (PermissionError, FileNotFoundError):
                # Certaines partitions de secours/démarrage peuvent être verrouillées
                continue
    except Exception:
        pass
    return partitions_metrics
