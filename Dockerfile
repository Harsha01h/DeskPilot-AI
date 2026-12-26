FROM python:3.11-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends espeak-ng && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
# Optional neural TTS; default build remains small and known-good.
ARG ENABLE_PIPER=0
RUN if [ "$ENABLE_PIPER" = "1" ]; then \
      pip install 'piper-tts==1.3.0' && mkdir -p /opt/piper && \
      cd /opt/piper && python -m piper.download_voices en_US-lessac-medium; \
    fi
COPY . .
RUN useradd --create-home --uid 10001 deskpilot && mkdir -p /app/.chroma && chown -R deskpilot:deskpilot /app
USER deskpilot
EXPOSE 8501
CMD ["streamlit", "run", "app.py", "--server.address=0.0.0.0"]
