FROM node:22-bookworm-slim AS ui
WORKDIR /app
COPY web/package*.json ./
RUN npm ci
COPY web/ ./
RUN npm run build

FROM python:3.11-slim-bookworm
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libglu1-mesa libxrender1 libxext6 libsm6 libxt6 libglib2.0-0 && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --create-home pinform && mkdir /data && chown pinform /data
COPY library/ ./library/
COPY pinform/ ./pinform/
COPY --from=ui /app/dist ./web/dist
USER pinform
ENV PINFORM_DATA=/data PYTHONDONTWRITEBYTECODE=1
EXPOSE 8175
CMD ["python","-m","uvicorn","pinform.api:app","--host","0.0.0.0","--port","8175"]
