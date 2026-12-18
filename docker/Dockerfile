# Image tout-en-un : construit l'interface puis lance l'API qui la sert.
FROM node:24-slim AS front
WORKDIR /f
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.11-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir --extra-index-url https://download.pytorch.org/whl/cpu -e .
COPY configs ./configs
COPY models ./models
COPY experiments/results ./experiments/results
COPY experiments/replays ./experiments/replays
COPY --from=front /f/dist ./frontend/dist
EXPOSE 8000
CMD ["python", "-m", "robohive.api.server", "--host", "0.0.0.0", "--no-browser"]
