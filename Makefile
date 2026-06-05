# Variable de Port (par défaut 8000)
PORT ?= 8000
IMAGE_NAME = devops-monitor-api
CONTAINER_NAME = devops-monitor-container

.PHONY: help init run build test Test-api Run-container stop clean

help:
	@echo "Available commands:"
	@echo "  make init          - Création de l'environnement virtuel + installation des librairies"
	@echo "  make run           - Lancer l'application (FastAPI/Uvicorn) localement sur le port $(PORT)"
	@echo "  make build         - Build the Docker image"
	@echo "  make test          - Run the unit tests (pytest)"
	@echo "  make Test-api      - Lancer des requêtes de test vers l'API"
	@echo "  make Run-container - Lancer l'application conteneurisée"
	@echo "  make stop          - Stop the running container"
	@echo "  make clean         - Remove stopped containers"

init:
	@echo "Création de l'environnement virtuel..."
	python3 -m venv .venv
	@echo "Installation des dépendances..."
	.venv/bin/pip install -r requirements.txt

run:
	@echo "Lancement de l'application sur le port $(PORT)..."
	.venv/bin/uvicorn api.main:app --reload --port $(PORT)

build:
	@echo "Création de l'image Docker '$(IMAGE_NAME)'..."
	docker build -t $(IMAGE_NAME) .

test:
	@echo "Exécution des tests unitaires..."
	.venv/bin/pytest tests/ -v

Test-api:
	@echo "Lancement des tests HTTP vers l'API sur le port $(PORT)..."
	@echo "Test de l'endpoint /health :"
	curl -s -f http://localhost:$(PORT)/health || (echo "Erreur: L'API ne répond pas sur le port $(PORT)" && exit 1)
	@echo "\nTest de l'endpoint /metrics :"
	curl -s -f http://localhost:$(PORT)/metrics > /dev/null && echo "Succès !"

Run-container:
	@echo "Démarrage du conteneur '$(CONTAINER_NAME)' sur le port $(PORT)..."
	docker run -d -p $(PORT):8000 --name $(CONTAINER_NAME) $(IMAGE_NAME)

stop:
	@echo "Arrêt et suppression du conteneur..."
	docker stop $(CONTAINER_NAME) || true
	docker rm $(CONTAINER_NAME) || true

clean:
	@echo "Nettoyage des conteneurs arrêtés..."
	docker container prune -f
