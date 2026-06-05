# Utilise une image Python de base légère
FROM python:3.11-slim

# Définit le dossier de travail dans le conteneur
WORKDIR /app

# Copie le fichier des dépendances et les installe
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copie le code de l'API
COPY api/ ./api/

# Expose le port par défaut de l'API (8000)
EXPOSE 8000

# Définit la clé API par défaut pour la production locale dans le conteneur
ENV API_KEY=devops-secret-key-123

# Commande pour démarrer l'API FastAPI avec Uvicorn
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
