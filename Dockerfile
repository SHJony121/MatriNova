# MatriNova unified single-origin container (Railway / Hugging Face Spaces Docker SDK)
# Stage 1 builds the React/Vite PWA into /build/dist; Stage 2 serves both the PWA and
# both isolated Python services behind Nginx on $PORT (default 7860):
#   - /app/dist                                                   -> static PWA + SPA fallback
#   - /opt/venv-anemia  (NumPy 1.x + MediaPipe + Anemia v3)       -> 127.0.0.1:8000
#   - /opt/venv-engines (NumPy 2.x + PaPaGei-S + Breathing + DB)  -> 127.0.0.1:8001

FROM node:20-slim AS frontend-builder

WORKDIR /build
COPY package.json package-lock.json ./
RUN npm ci
COPY index.html tsconfig.json vite.config.ts ./
COPY src ./src
COPY public ./public
COPY scripts ./scripts
ENV VITE_API_BASE_URL=""
ENV VITE_DEMO_MODE="true"
RUN npm run build

FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    nginx \
    ffmpeg \
    libgl1 \
    libglib2.0-0 \
    libgomp1 \
    libsm6 \
    libxext6 \
    libxrender1 \
    ca-certificates \
    curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# 1. Install Anemia service dependencies in /opt/venv-anemia (CPU PyTorch first to avoid CUDA wheels)
COPY backend/requirements.txt /tmp/req-anemia.txt
RUN python -m venv /opt/venv-anemia \
    && /opt/venv-anemia/bin/pip install --upgrade pip \
    && /opt/venv-anemia/bin/pip install --index-url https://download.pytorch.org/whl/cpu "torch>=2.5" "torchvision>=0.20" \
    && grep -vE '^(pytest)' /tmp/req-anemia.txt > /tmp/req-anemia-prod.txt \
    && /opt/venv-anemia/bin/pip install -r /tmp/req-anemia-prod.txt \
    && rm -f /tmp/req-anemia.txt /tmp/req-anemia-prod.txt

# 2. Install Engines + Platform + Supabase PostgreSQL dependencies in /opt/venv-engines
COPY requirements-engines.txt /tmp/req-engines.txt
RUN python -m venv /opt/venv-engines \
    && /opt/venv-engines/bin/pip install --upgrade pip \
    && /opt/venv-engines/bin/pip install --index-url https://download.pytorch.org/whl/cpu "torch>=2.5" \
    && grep -vE '^(pytest|vitaldb)' /tmp/req-engines.txt > /tmp/req-engines-prod.txt \
    && /opt/venv-engines/bin/pip install -r /tmp/req-engines-prod.txt \
    && rm -f /tmp/req-engines.txt /tmp/req-engines-prod.txt

# 3. Non-root user (required by Hugging Face Spaces)
RUN useradd -m -u 1000 user \
    && mkdir -p /app/backend/data /tmp/nginx_body /tmp/nginx_proxy /tmp/nginx_fastcgi /tmp/nginx_uwsgi /tmp/nginx_scgi \
    && chown -R user:user /app /tmp/nginx_*

COPY --from=frontend-builder --chown=user:user /build/dist /app/dist
COPY --chown=user:user backend /app/backend
COPY --chown=user:user engines /app/engines
COPY --chown=user:user deploy /app/deploy

RUN sed -i 's/\r$//' /app/deploy/start.sh /app/deploy/nginx.conf \
    && chmod +x /app/deploy/start.sh

USER 1000
EXPOSE 7860

CMD ["/app/deploy/start.sh"]
