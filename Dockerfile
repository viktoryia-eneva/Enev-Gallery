# The live site in one image: the web app is built with Node, then served
# together with the API by Python (uvicorn server:site).
# Render builds this from render.yaml; settings come from its dashboard.

# --- 1. Build the web app ---------------------------------------------------
FROM node:22-slim AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
# The keyed Esri satellite address (free ArcGIS developer key); Render hands
# the service's settings to the build as these arguments
ARG VITE_SATELLITE_TILES=""
ENV VITE_SATELLITE_TILES=$VITE_SATELLITE_TILES
RUN npm run build

# --- 2. The server ----------------------------------------------------------
FROM python:3.14-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    GALLERY_DIST_DIR=/app/dist
WORKDIR /app/backend
# FFmpeg re-packs uploaded videos (no re-encoding) and takes their poster
RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/*
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/ ./
COPY --from=web /web/dist /app/dist
RUN useradd --system --no-create-home gallery
USER gallery
EXPOSE 10000
# Render sets PORT; --proxy-headers so the real https address is known
CMD ["sh", "-c", "exec uvicorn server:site --host 0.0.0.0 --port ${PORT:-10000} --proxy-headers --forwarded-allow-ips='*'"]
