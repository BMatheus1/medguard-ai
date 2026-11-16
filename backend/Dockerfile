FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements*.txt ./
ARG INSTALL_AUDIO=false
RUN if [ "$INSTALL_AUDIO" = "true" ]; then pip install --no-cache-dir av==18.1.0 'numpy>=2,<3'; fi
ARG INSTALL_VIDEO=false
RUN if [ "$INSTALL_VIDEO" = "true" ]; then \
        apt-get update && \
        apt-get install -y --no-install-recommends libegl1 libgl1 libgles2 libglib2.0-0 libportaudio2 && \
        rm -rf /var/lib/apt/lists/* && \
        pip install --no-cache-dir -r requirements-video.txt; \
    fi
ARG INSTALL_DEV=false
RUN if [ "$INSTALL_DEV" = "true" ]; then pip install --no-cache-dir -r requirements-dev.txt; else pip install --no-cache-dir -r requirements.txt; fi
RUN groupadd -r medguard && useradd -r -g medguard medguard && mkdir /private-uploads && chown medguard:medguard /private-uploads
COPY . .
USER medguard
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8000"]
