# DevOps Monitoring Dashboard MVP

Une application de surveillance DevOps en temps réel composée d'un backend FastAPI qui expose des métriques système et suit les nœuds, et d'un frontend Streamlit interactif pour la visualisation.

## Fonctionnalités

- **Métriques système en temps réel** : Statut du CPU %, de la Mémoire % et du Disque % de la machine surveillée.
- **Diffusion WebSocket** : Transmission continue et en direct de trames JSON de métriques (Stretch Goal 4).
- **Statistiques d'E/S réseau** : Suivi des octets réseau envoyés/reçus (Stretch Goal 2).
- **Registre de serveurs interactif** : Ajoutez, listez, vérifiez la santé ou supprimez des serveurs surveillés.
- **Sondage de santé en arrière-plan** : Interroge automatiquement les serveurs enregistrés toutes les 10 secondes.
- **Seuils d'alerte personnalisés** : Indicateurs d'alerte en direct lorsque l'utilisation du CPU ou de la mémoire dépasse les seuils configurés (Stretch Goal 3).
- **Suite de tests complète** : Tests d'intégration couvrant les routes de l'API et les métriques système.

---

## Structure du Projet

```text
devops-monitor/
├── api/
│   ├── __init__.py
│   ├── main.py          # Application FastAPI (cycle de vie, routes, WebSocket)
│   ├── models.py        # Schémas de validation Pydantic & Dataclass Server
│   ├── auth.py          # Dépendance de vérification de la clé API
│   ├── metrics.py       # Extracteur de métriques psutil (CPU, mémoire, disque, réseau)
│   └── poller.py        # Vérification concurrente de la santé des serveurs
├── dashboard/
│   └── app.py           # Interface frontend Streamlit (flux temps réel & formulaires)
├── tests/
│   ├── __init__.py
│   ├── test_metrics.py  # Tests unitaires pour les métriques
│   └── test_poller.py   # Tests unitaires pour le pollueur
│   └── test_routes.py   # Tests d'intégration pour les routes FastAPI
├── requirements.txt     # Dépendances Python du projet
└── README.md            # Ce fichier (documentation)
```

---

## Installation & Configuration

1. **Clonez le dépôt** et naviguez dans le dossier du projet :

   ```bash
   cd Mini-Project/devops-monitor
   ```

2. **Créez et activez un environnement virtuel** :

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

3. **Installez les dépendances** :

   ```bash
   pip install -r requirements.txt
   ```

---

## Démarrage de l'Application

### 1. Démarrer le Backend FastAPI

Depuis l'environnement virtuel activé, lancez le serveur Uvicorn :

```bash
uvicorn api.main:app --reload --port 8000
```

- Documentation interactive de l'API : `http://localhost:8000/docs`
- Sonde de santé : `http://localhost:8000/health`
- Flux WebSocket en direct : `ws://localhost:8000/ws/metrics`

### 2. Démarrer le Frontend Streamlit

Dans une nouvelle fenêtre de terminal (avec l'environnement virtuel activé), démarrez Streamlit :

```bash
streamlit run dashboard/app.py
```

- URL du tableau de bord : `http://localhost:8501`

---

## Exécution des Tests Automatisés

Exécutez la suite de tests avec `pytest` :

```bash
pytest tests/ -v
```

Vous pouvez également générer un rapport de couverture de code :

```bash
pytest --cov=api tests/
```

---

## Points Techniques Clés

1. **Récupération non bloquante des métriques** : Utilisation de `psutil.cpu_percent(interval=None)` pour s'assurer que la boucle d'événements de FastAPI n'est jamais bloquée.
2. **Sondage concurrent** : Utilisation de `asyncio.gather` dans une tâche asynchrone démarrée avec le cycle de vie (lifespan) de l'application pour interroger tous les serveurs enregistrés simultanément.
3. **Validation forte avec Pydantic** : Utilisation de schémas de validation garantissant que les données entrantes respectent les limites valides (comme les plages de ports réseau).
4. **Intégration WebSocket sous Streamlit** : Utilisation de la bibliothèque `websockets` couplée au motif de conteneur `st.empty` de Streamlit pour obtenir une mise à jour en temps réel fluide sans rechargements HTTP continus.
