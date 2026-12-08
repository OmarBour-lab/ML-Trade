# Image de l'API (Python 3.12, comme le venv du projet)
FROM python:3.12-slim

# libgomp1 : nécessaire à LightGBM
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements-api.txt .
RUN pip install --no-cache-dir -r requirements-api.txt

COPY params.yaml .
COPY src/ src/
COPY api/ api/
# Modèles et prix produits par le pipeline DVC (absents en CI : l'image se construit
# quand même, mais l'API ne démarre qu'avec eux)
COPY models/ models/
COPY data/brut/ data/brut/
# bilan du conseiller sur le test, renvoyé par /actions (suivi par git)
COPY metriques/backtest.json metriques/

RUN useradd --create-home api
# journal des prédictions (surveillance) : à monter en volume, ex. -v ${PWD}/journaux:/app/journaux
RUN mkdir journaux && chown api journaux
USER api
EXPOSE 8000
CMD ["uvicorn", "api.main:creer_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
